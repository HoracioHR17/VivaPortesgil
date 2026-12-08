from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps import comun
from apps.auditoria.services import auditar
from apps.bajas.models import Deposito
from apps.comun import ReglaNegocioError
from apps.inmuebles.models import Inquilino, Unidad
from apps.ocupaciones.models import EstadoOcupacion, Ocupacion

from .models import MENSUALES, EstadoObligacion, EstadoSolicitud, MultaDiaria, Obligacion, Pago, SolicitudPago
from .multas import dias_de_atraso

FACTURABLES = [EstadoOcupacion.ACTIVA, EstadoOcupacion.EN_BAJA]


def bloquear_ocupacion(ocupacion_id):
    """Orden de bloqueo unico: primero el inquilino. Serializa todo su dinero y evita interbloqueos."""
    inquilino_id = Ocupacion.objects.values_list("inquilino_id", flat=True).get(pk=ocupacion_id)
    Inquilino.objects.select_for_update().get(pk=inquilino_id)
    return Ocupacion.objects.select_related("unidad", "inquilino").get(pk=ocupacion_id)


def _siguiente_mes(d):
    return date(d.year + d.month // 12, d.month % 12 + 1, 1)


def generar_para(oc):
    """RN-07: crea los meses que falten hasta el actual. Idempotente; nunca periodos futuros."""
    if oc.estado not in FACTURABLES:
        return 0
    # El mes de ingreso de un alta nueva ya se cobro proporcional al reservar.
    periodo = oc.inicio_control.replace(day=1) if oc.es_existente else _siguiente_mes(oc.fecha_ingreso)
    conceptos = {"RENTA": oc.renta_acordada, **{c: Decimal(i) for c, i in oc.servicios_acordados.items()}}
    nuevas = 0
    while periodo <= comun.hoy():
        for concepto, importe in conceptos.items():
            _, creada = Obligacion.objects.get_or_create(
                ocupacion=oc, concepto=concepto, periodo=periodo,
                defaults={"importe": importe, "fecha_vencimiento": periodo})
            nuevas += creada
        periodo = _siguiente_mes(periodo)
    return nuevas


@transaction.atomic
def generar_obligaciones():
    total = 0
    for pk in Ocupacion.objects.filter(estado__in=FACTURABLES).values_list("pk", flat=True):
        total += generar_para(bloquear_ocupacion(pk))
    return total


@transaction.atomic
def recalcular_multas(inquilino):
    Inquilino.objects.select_for_update().get(pk=inquilino.pk)
    filas = (Obligacion.objects.filter(ocupacion__inquilino=inquilino, concepto__in=MENSUALES)
             .exclude(estado=EstadoObligacion.CANCELADA)
             .exclude(ocupacion__estado__in=[EstadoOcupacion.CANCELADA, EstadoOcupacion.RESERVADA])
             .values_list("fecha_vencimiento", "estado", "fecha_liquidacion", "ocupacion_id", "ocupacion__fecha_salida"))
    por_ocupacion = {}
    for vence, estado, liquidada, oc_id, salida in filas:
        pagada = liquidada if estado == EstadoObligacion.PAGADA else None
        por_ocupacion.setdefault(oc_id, []).append((vence, pagada, salida))
    esperados = {}
    for oc_id, datos in por_ocupacion.items():
        for dia in dias_de_atraso(datos, comun.hoy()):
            esperados.setdefault(dia, oc_id)

    # Un cargo de multas sin pagar se rehace; uno ya pagado se conserva.
    for cargo in Obligacion.objects.filter(ocupacion__inquilino=inquilino, concepto="MULTA", estado=EstadoObligacion.PENDIENTE):
        sobran = any(m.fecha not in esperados for m in cargo.dias_multa.all())
        if sobran and not cargo.cubierto_deposito and not cargo.solicitudes.filter(estado=EstadoSolicitud.EN_REVISION):
            cargo.dias_multa.update(cargo=None)
            cargo.estado = EstadoObligacion.CANCELADA
            cargo.save(update_fields=["estado"])

    actuales = dict(MultaDiaria.objects.filter(inquilino=inquilino, vigente=True).values_list("fecha", "cargo_id"))
    MultaDiaria.objects.filter(inquilino=inquilino, vigente=True, cargo__isnull=True,
                               fecha__in=set(actuales) - set(esperados)).update(vigente=False)
    MultaDiaria.objects.bulk_create([
        MultaDiaria(inquilino=inquilino, ocupacion_id=oc_id, fecha=dia, importe=settings.MULTA_DIARIA)
        for dia, oc_id in esperados.items() if dia not in actuales])
    _facturar_multas(inquilino)


def _facturar_multas(inquilino):
    """D-06: cuando ya no hay atraso, los dias acumulados se vuelven un cargo pagable con referencia."""
    for oc_id in set(MultaDiaria.objects.filter(inquilino=inquilino, vigente=True, cargo__isnull=True)
                     .values_list("ocupacion_id", flat=True)):
        oc = Ocupacion.objects.get(pk=oc_id)
        corriendo = oc.obligaciones.filter(concepto__in=MENSUALES, estado=EstadoObligacion.PENDIENTE,
                                           fecha_vencimiento__lt=comun.hoy())
        if corriendo.exists() and oc.estado == EstadoOcupacion.ACTIVA:
            continue
        dias = MultaDiaria.objects.filter(ocupacion=oc, vigente=True, cargo__isnull=True)
        total = dias.aggregate(t=Sum("importe"))["t"]
        if total is None:
            continue
        # Se acumula en el cargo abierto si todavia nadie lo esta pagando.
        cargo = (oc.obligaciones.filter(concepto="MULTA", estado=EstadoObligacion.PENDIENTE, cubierto_deposito=0)
                 .exclude(solicitudes__estado=EstadoSolicitud.EN_REVISION).first())
        if cargo:
            cargo.importe += total
        else:
            cargo = Obligacion(ocupacion=oc, concepto="MULTA", importe=total, periodo=comun.hoy().replace(day=1),
                               fecha_vencimiento=comun.hoy())
        cargo.save()
        dias.update(cargo=cargo)
        cargo.descripcion = f"{cargo.dias_multa.count()} día(s) de atraso"
        cargo.save(update_fields=["descripcion"])


def multa_en_curso(ocupacion):
    return ocupacion.multas.filter(vigente=True, cargo__isnull=True).aggregate(t=Sum("importe"))["t"] or Decimal("0.00")


@transaction.atomic
def registrar_solicitud(obligacion_id, importe, fecha_declarada, usuario, observaciones=""):
    base = Obligacion.objects.get(pk=obligacion_id)
    oc = bloquear_ocupacion(base.ocupacion_id)
    Unidad.objects.select_for_update().get(pk=oc.unidad_id)  # serializa consecutivos
    ob = Obligacion.objects.select_for_update().get(pk=obligacion_id)
    if not usuario.es_admin and oc.inquilino.usuario_id != usuario.pk:
        raise ReglaNegocioError("La obligación no pertenece a su arrendamiento.")
    if ob.estado == EstadoObligacion.PAGADA:
        raise ReglaNegocioError("La obligación ya está liquidada.")
    if ob.estado == EstadoObligacion.CANCELADA:
        raise ReglaNegocioError("La obligación está cancelada.")
    hoy = comun.hoy()
    # El periodo de ingreso puede pagarse antes de que empiece (RN-08).
    if ob.periodo > hoy.replace(day=1) and ob.periodo != oc.fecha_ingreso.replace(day=1):
        raise ReglaNegocioError("No se permiten pagos de periodos futuros.")
    if importe != ob.saldo:
        raise ReglaNegocioError("El importe debe cubrir el concepto completo.")
    if fecha_declarada > hoy:
        raise ReglaNegocioError("La fecha de pago no puede ser futura.")
    if ob.solicitudes.filter(estado=EstadoSolicitud.EN_REVISION).exists():
        raise ReglaNegocioError("Ya hay una solicitud en revisión para este concepto.")
    prefijo = f"{hoy:%Y%m%d}-{oc.unidad.clave}-{ob.concepto}-"
    numero = SolicitudPago.objects.filter(referencia__startswith=prefijo).count() + 1
    return SolicitudPago.objects.create(
        referencia=f"{prefijo}{numero:03d}", obligacion=ob, periodo=ob.periodo, importe_declarado=importe,
        fecha_declarada=fecha_declarada, observaciones=observaciones, registrada_por=usuario)


def _bloquear_solicitud(solicitud_id):
    base = SolicitudPago.objects.select_related("obligacion").get(pk=solicitud_id)
    oc = bloquear_ocupacion(base.obligacion.ocupacion_id)
    ob = Obligacion.objects.select_for_update().get(pk=base.obligacion_id)
    sol = SolicitudPago.objects.select_for_update().get(pk=solicitud_id)
    if sol.estado != EstadoSolicitud.EN_REVISION:
        raise ReglaNegocioError("La solicitud ya fue procesada.")
    return oc, ob, sol


@transaction.atomic
def confirmar_pago(solicitud_id, fecha_efectiva, admin):
    oc, ob, sol = _bloquear_solicitud(solicitud_id)
    if ob.estado != EstadoObligacion.PENDIENTE:
        raise ReglaNegocioError("La obligación ya está liquidada o cancelada.")
    if fecha_efectiva > comun.hoy():
        raise ReglaNegocioError("La fecha efectiva no puede ser futura.")
    if sol.importe_declarado != ob.saldo:
        raise ReglaNegocioError("El saldo cambió desde que se registró la solicitud: rechácela.")
    ahora = timezone.now()
    Pago.objects.create(solicitud=sol, obligacion=ob, importe=ob.saldo, fecha_efectiva=fecha_efectiva,
                        confirmado_por=admin, fecha_confirmacion=ahora)
    sol.estado, sol.fecha_validacion, sol.validado_por = EstadoSolicitud.APROBADA, ahora, admin
    sol.save()
    ob.estado, ob.fecha_liquidacion = EstadoObligacion.PAGADA, fecha_efectiva
    ob.save()
    if ob.concepto == "DEPOSITO":
        Deposito.objects.filter(ocupacion=oc).update(confirmado=True, saldo_disponible=ob.importe)
    auditar(admin, "PAGO_CONFIRMADO", ob, {"estado": "pendiente"},
            {"estado": "pagada", "fecha_efectiva": str(fecha_efectiva), "referencia": sol.referencia})
    recalcular_multas(oc.inquilino)


@transaction.atomic
def rechazar_solicitud(solicitud_id, motivo, admin):
    oc, ob, sol = _bloquear_solicitud(solicitud_id)
    if not motivo.strip():
        raise ReglaNegocioError("El rechazo exige un motivo.")
    sol.estado, sol.motivo_rechazo = EstadoSolicitud.RECHAZADA, motivo.strip()
    sol.fecha_validacion, sol.validado_por = timezone.now(), admin
    sol.save()
    auditar(admin, "SOLICITUD_RECHAZADA", sol, {"estado": "en_revision"}, {"estado": "rechazada"}, motivo.strip())


@transaction.atomic
def anular_pago(pago_id, motivo, admin):
    """RN-16: el pago original se conserva. Corregir = anular y registrar de nuevo."""
    base = Pago.objects.select_related("obligacion").get(pk=pago_id)
    oc = bloquear_ocupacion(base.obligacion.ocupacion_id)
    ob = Obligacion.objects.select_for_update().get(pk=base.obligacion_id)
    pago = Pago.objects.select_for_update().get(pk=pago_id)
    if pago.estado != "vigente":
        raise ReglaNegocioError("El pago ya estaba anulado.")
    if not motivo.strip():
        raise ReglaNegocioError("La anulación exige un motivo.")
    if ob.concepto == "DEPOSITO":
        deposito = Deposito.objects.select_for_update().get(ocupacion=oc)
        if deposito.movimientos.exists():
            raise ReglaNegocioError("El depósito ya tiene movimientos: no puede anularse.")
        deposito.confirmado, deposito.saldo_disponible = False, Decimal("0")
        deposito.save()
    antes = {"estado": "pagada", "fecha_efectiva": str(pago.fecha_efectiva), "importe": str(pago.importe)}
    pago.estado, pago.motivo_anulacion = "anulado", motivo.strip()
    pago.save(update_fields=["estado", "motivo_anulacion"])
    SolicitudPago.objects.filter(pk=pago.solicitud_id).update(estado=EstadoSolicitud.ANULADA)
    ob.estado, ob.fecha_liquidacion = EstadoObligacion.PENDIENTE, None
    ob.save()
    auditar(admin, "PAGO_ANULADO", ob, antes, {"estado": "pendiente"}, motivo.strip())
    recalcular_multas(oc.inquilino)
