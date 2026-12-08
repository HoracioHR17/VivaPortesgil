from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps import comun
from apps.auditoria.services import auditar
from apps.cobranza import services as cobranza
from apps.cobranza.models import EstadoSolicitud, Obligacion, SolicitudPago
from apps.comun import ReglaNegocioError
from apps.inmuebles.models import EstadoInquilino, EstadoUnidad, Inquilino, Unidad
from apps.ocupaciones.models import EstadoOcupacion

from .models import Baja, Deposito, MovimientoDeposito

CERO = Decimal("0.00")


def _en_baja(ocupacion_id):
    oc = cobranza.bloquear_ocupacion(ocupacion_id)
    if oc.estado != EstadoOcupacion.EN_BAJA:
        raise ReglaNegocioError("La ocupación no está en proceso de baja.")
    return oc


@transaction.atomic
def iniciar(ocupacion_id, fecha_cita, admin):
    oc = cobranza.bloquear_ocupacion(ocupacion_id)
    if oc.estado != EstadoOcupacion.ACTIVA:
        raise ReglaNegocioError("Solo se inicia la baja de una ocupación activa.")
    Baja.objects.create(ocupacion=oc, fecha_cita=fecha_cita)
    oc.estado = EstadoOcupacion.EN_BAJA
    oc.save(update_fields=["estado"])
    auditar(admin, "BAJA_INICIADA", oc, {"estado": "activa"}, {"estado": "en_baja", "cita": str(fecha_cita)})
    cobranza.recalcular_multas(oc.inquilino)  # los dias acumulados quedan como adeudo aplicable


@transaction.atomic
def registrar_inspeccion(ocupacion_id, resultado, admin):
    oc = _en_baja(ocupacion_id)
    if not resultado.strip():
        raise ReglaNegocioError("Describa el estado en que se entrega la unidad.")
    Baja.objects.filter(ocupacion=oc).update(resultado_inspeccion=resultado.strip(), estado="inspeccionada")
    auditar(admin, "INSPECCION_REGISTRADA", oc, despues={"resultado": resultado.strip()})


@transaction.atomic
def registrar_dano(ocupacion_id, importe, justificacion, admin):
    oc = cobranza.bloquear_ocupacion(ocupacion_id)
    if oc.estado not in (EstadoOcupacion.ACTIVA, EstadoOcupacion.EN_BAJA):
        raise ReglaNegocioError("La ocupación no admite cargos.")
    if importe <= 0 or not justificacion.strip():
        raise ReglaNegocioError("Un cargo por daño exige importe y justificación.")
    ob = Obligacion.objects.create(ocupacion=oc, concepto="DANO", periodo=comun.hoy().replace(day=1), importe=importe,
                                   fecha_vencimiento=comun.hoy(), descripcion=justificacion.strip())
    auditar(admin, "DANO_REGISTRADO", ob, despues={"importe": str(importe)}, motivo=justificacion.strip())


@transaction.atomic
def aplicar_deposito(ocupacion_id, obligacion_id, importe, motivo, admin):
    oc = _en_baja(ocupacion_id)
    deposito = Deposito.objects.select_for_update().get(ocupacion=oc)
    ob = Obligacion.objects.select_for_update().filter(pk=obligacion_id, ocupacion=oc, estado="pendiente").exclude(concepto="DEPOSITO").first()
    if ob is None:
        raise ReglaNegocioError("Seleccione un adeudo o daño pendiente de esta ocupación.")
    if importe <= 0:
        raise ReglaNegocioError("El importe debe ser mayor que cero.")
    if importe > deposito.saldo_disponible:
        raise ReglaNegocioError("El importe excede el saldo del depósito.")
    if importe > ob.saldo:
        raise ReglaNegocioError("El importe excede el saldo del adeudo.")
    if ob.solicitudes.filter(estado=EstadoSolicitud.EN_REVISION).exists():
        raise ReglaNegocioError("Ese adeudo tiene una solicitud en revisión: confírmela o rechácela primero.")
    ob.cubierto_deposito += importe
    if ob.cubierto_deposito == ob.importe:
        ob.estado, ob.fecha_liquidacion = "pagada", comun.hoy()
    ob.save()
    deposito.saldo_disponible -= importe
    deposito.save(update_fields=["saldo_disponible"])
    MovimientoDeposito.objects.create(deposito=deposito, tipo="aplicacion", importe=importe, obligacion=ob,
                                      motivo=motivo.strip() or ob.get_concepto_display(), registrado_por=admin)
    auditar(admin, "DEPOSITO_APLICADO", ob, despues={"importe": str(importe)}, motivo=motivo.strip() or ob.get_concepto_display())
    cobranza.recalcular_multas(oc.inquilino)


@transaction.atomic
def completar(ocupacion_id, entrega_confirmada, estado_unidad, admin):
    oc = _en_baja(ocupacion_id)
    baja = Baja.objects.select_for_update().get(ocupacion=oc)
    if baja.estado != "inspeccionada":
        raise ReglaNegocioError("Registre primero la inspección de la unidad.")
    if not entrega_confirmada:
        raise ReglaNegocioError("Confirme la entrega de la unidad.")
    if estado_unidad not in (EstadoUnidad.DISPONIBLE, EstadoUnidad.MANTENIMIENTO):
        raise ReglaNegocioError("Estado de unidad no válido.")
    if SolicitudPago.objects.filter(obligacion__ocupacion=oc, estado=EstadoSolicitud.EN_REVISION).exists():
        raise ReglaNegocioError("Hay solicitudes de pago en revisión.")
    oc.fecha_salida = comun.hoy()
    oc.save(update_fields=["fecha_salida"])
    cobranza.recalcular_multas(oc.inquilino)
    deposito = Deposito.objects.select_for_update().get(ocupacion=oc)
    pendientes = [o for o in oc.obligaciones.filter(estado="pendiente").exclude(concepto="DEPOSITO")]
    adeudo = sum((o.saldo for o in pendientes), CERO)
    if adeudo and deposito.saldo_disponible:
        raise ReglaNegocioError("Queda saldo en el depósito y hay adeudos: aplíquelo antes de cerrar.")
    por_devolver = deposito.saldo_disponible
    if por_devolver:
        MovimientoDeposito.objects.create(deposito=deposito, tipo="devolucion", importe=por_devolver,
                                          motivo="Remanente al cierre de la baja", registrado_por=admin)
        deposito.saldo_disponible = CERO
        deposito.save(update_fields=["saldo_disponible"])
    aplicado = deposito.movimientos.filter(tipo="aplicacion").aggregate(t=Sum("importe"))["t"] or CERO
    baja.danos_total = oc.obligaciones.filter(concepto="DANO").aggregate(t=Sum("importe"))["t"] or CERO
    baja.adeudo_total, baja.deposito_aplicado = adeudo, aplicado
    baja.saldo_resultante = por_devolver - adeudo  # positivo: a devolver; negativo: por cubrir
    baja.estado, baja.fecha_cierre = "completada", comun.hoy()
    baja.save()
    oc.estado = EstadoOcupacion.FINALIZADA
    oc.save(update_fields=["estado"])
    Unidad.objects.filter(pk=oc.unidad_id).update(estado=estado_unidad)
    Inquilino.objects.filter(pk=oc.inquilino_id).update(estado=EstadoInquilino.BAJA)
    auditar(admin, "BAJA_COMPLETADA", oc, {"estado": "en_baja"},
            {"estado": "finalizada", "saldo_resultante": str(baja.saldo_resultante)})
