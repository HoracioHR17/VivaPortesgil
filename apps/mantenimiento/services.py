from django.db import transaction

from apps.auditoria.services import auditar
from apps.comun import ReglaNegocioError
from apps.ocupaciones.models import EstadoOcupacion, Ocupacion

from .models import TRANSICIONES, Reporte, Seguimiento


def ocupacion_para_reportar(usuario):
    return Ocupacion.objects.filter(inquilino__usuario=usuario,
                                    estado__in=[EstadoOcupacion.ACTIVA, EstadoOcupacion.EN_BAJA]).first()


@transaction.atomic
def actualizar(reporte_id, admin, estado, responsabilidad, justificacion, costo_estimado, nota):
    reporte = Reporte.objects.select_for_update().get(pk=reporte_id)
    if estado not in TRANSICIONES[reporte.estado]:
        raise ReglaNegocioError("Cambio de estado no permitido.")
    if estado in ("resuelto", "cancelado") and not nota.strip():
        raise ReglaNegocioError("Describa la solución o el motivo de la cancelación.")
    anterior = reporte.estado
    reporte.estado, reporte.responsabilidad = estado, responsabilidad
    reporte.justificacion, reporte.costo_estimado = justificacion, costo_estimado
    if estado in ("resuelto", "cancelado"):
        reporte.resolucion = nota.strip()
    reporte.save()
    Seguimiento.objects.create(reporte=reporte, estado_anterior=anterior, estado_nuevo=estado, nota=nota.strip(), usuario=admin)
    auditar(admin, "REPORTE_ACTUALIZADO", reporte, {"estado": anterior}, {"estado": estado}, nota.strip())
