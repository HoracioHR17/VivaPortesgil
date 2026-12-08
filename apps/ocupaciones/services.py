from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.auditoria.services import auditar
from apps.bajas.models import Deposito
from apps.cobranza import services as cobranza
from apps.cobranza.models import EstadoObligacion, EstadoSolicitud, Obligacion, Pago, SolicitudPago
from apps.comun import ReglaNegocioError
from apps.inmuebles.models import EstadoInquilino, EstadoUnidad, Inquilino, TarifaServicio, Unidad

from .calculos import desglose_ingreso
from .models import VIGENTES, EstadoOcupacion, Ocupacion


def tarifas_vigentes():
    return {t.concepto: t.importe for t in TarifaServicio.objects.all()}


def _bloquear_para_alta(inquilino_id, unidad_id):
    inquilino = Inquilino.objects.select_for_update().get(pk=inquilino_id)
    unidad = Unidad.objects.select_for_update().get(pk=unidad_id)
    if unidad.estado != EstadoUnidad.DISPONIBLE:
        raise ReglaNegocioError("La unidad no está disponible.")
    if Ocupacion.objects.filter(inquilino=inquilino, estado__in=VIGENTES).exists():
        raise ReglaNegocioError("El inquilino ya tiene una ocupación vigente.")
    return inquilino, unidad


def _crear(inquilino, unidad, **campos):
    servicios = tarifas_vigentes()
    return Ocupacion.objects.create(
        inquilino=inquilino, unidad=unidad, renta_acordada=unidad.renta_mensual,
        servicios_acordados={c: str(i) for c, i in servicios.items()}, **campos,
    )


@transaction.atomic
def reservar(inquilino_id, unidad_id, fecha_ingreso, admin):
    inquilino, unidad = _bloquear_para_alta(inquilino_id, unidad_id)
    oc = _crear(inquilino, unidad, estado=EstadoOcupacion.RESERVADA, fecha_ingreso=fecha_ingreso, inicio_control=fecha_ingreso)
    servicios = {c: Decimal(i) for c, i in oc.servicios_acordados.items()}
    for concepto, importe in desglose_ingreso(oc.renta_acordada, servicios, fecha_ingreso):
        Obligacion.objects.create(
            ocupacion=oc, concepto=concepto, periodo=fecha_ingreso.replace(day=1), importe=importe,
            fecha_vencimiento=fecha_ingreso, es_proporcional=concepto != "DEPOSITO" and fecha_ingreso.day > 1,
        )
    Deposito.objects.create(ocupacion=oc, importe=oc.renta_acordada)
    unidad.estado = EstadoUnidad.RESERVADA
    unidad.save(update_fields=["estado"])
    inquilino.estado = EstadoInquilino.PENDIENTE
    inquilino.save(update_fields=["estado"])
    auditar(admin, "UNIDAD_RESERVADA", oc, despues={"unidad": unidad.clave, "fecha_ingreso": str(fecha_ingreso)})
    return oc


@transaction.atomic
def incorporar_existente(inquilino_id, unidad_id, fecha_ingreso, inicio_control, deposito_entregado, admin):
    """RN-13 / D-04: arrendamiento anterior al sistema. Sin cobros de ingreso ni deudas previas."""
    if inicio_control.day != 1:
        raise ReglaNegocioError("El inicio del control debe ser el día 1 de un mes.")
    if fecha_ingreso > inicio_control:
        raise ReglaNegocioError("Es un ingreso posterior al inicio del control: use una reserva normal.")
    inquilino, unidad = _bloquear_para_alta(inquilino_id, unidad_id)
    oc = _crear(inquilino, unidad, estado=EstadoOcupacion.ACTIVA, es_existente=True,
                fecha_ingreso=fecha_ingreso, inicio_control=inicio_control)
    Deposito.objects.create(ocupacion=oc, importe=deposito_entregado, saldo_disponible=deposito_entregado, confirmado=True)
    unidad.estado = EstadoUnidad.OCUPADA
    unidad.save(update_fields=["estado"])
    inquilino.estado = EstadoInquilino.ACTIVO
    inquilino.save(update_fields=["estado"])
    auditar(admin, "ARRENDAMIENTO_INCORPORADO", oc,
            despues={"unidad": unidad.clave, "inicio_control": str(inicio_control), "deposito": str(deposito_entregado)})
    cobranza.generar_para(oc)
    cobranza.recalcular_multas(inquilino)
    return oc


@transaction.atomic
def activar(ocupacion_id, admin):
    oc = cobranza.bloquear_ocupacion(ocupacion_id)
    if oc.estado != EstadoOcupacion.RESERVADA:
        raise ReglaNegocioError("Solo se activa una ocupación reservada.")
    faltan = oc.obligaciones.filter(estado=EstadoObligacion.PENDIENTE).exclude(concepto__in=["MULTA", "DANO"])
    faltan = faltan.filter(periodo=oc.fecha_ingreso.replace(day=1))
    if faltan:
        raise ReglaNegocioError("Falta confirmar: " + ", ".join(sorted(o.get_concepto_display() for o in faltan)) + ".")
    oc.estado = EstadoOcupacion.ACTIVA
    oc.save(update_fields=["estado"])
    Unidad.objects.filter(pk=oc.unidad_id).update(estado=EstadoUnidad.OCUPADA)
    Inquilino.objects.filter(pk=oc.inquilino_id).update(estado=EstadoInquilino.ACTIVO)
    auditar(admin, "OCUPACION_ACTIVADA", oc, {"estado": "reservada"}, {"estado": "activa"})
    cobranza.generar_para(oc)  # meses transcurridos mientras estaba reservada
    cobranza.recalcular_multas(oc.inquilino)


@transaction.atomic
def cancelar(ocupacion_id, motivo, admin):
    oc = cobranza.bloquear_ocupacion(ocupacion_id)
    if oc.estado != EstadoOcupacion.RESERVADA:
        raise ReglaNegocioError("Solo se cancela un alta reservada.")
    if not motivo.strip():
        raise ReglaNegocioError("Indique el motivo de la cancelación.")
    if Pago.objects.filter(obligacion__ocupacion=oc, estado="vigente").exists():
        raise ReglaNegocioError("Hay pagos confirmados: anúlelos (indicando la devolución) antes de cancelar.")
    SolicitudPago.objects.filter(obligacion__ocupacion=oc, estado=EstadoSolicitud.EN_REVISION).update(
        estado=EstadoSolicitud.RECHAZADA, motivo_rechazo=f"Alta cancelada: {motivo}",
        fecha_validacion=timezone.now(), validado_por=admin)
    oc.obligaciones.update(estado=EstadoObligacion.CANCELADA)
    oc.estado, oc.motivo_cancelacion = EstadoOcupacion.CANCELADA, motivo
    oc.save(update_fields=["estado", "motivo_cancelacion"])
    Unidad.objects.filter(pk=oc.unidad_id).update(estado=EstadoUnidad.DISPONIBLE)
    auditar(admin, "ALTA_CANCELADA", oc, {"estado": "reservada"}, {"estado": "cancelada"}, motivo)
    cobranza.recalcular_multas(oc.inquilino)
