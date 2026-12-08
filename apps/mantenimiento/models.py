from django.conf import settings
from django.db import models


class EstadoReporte(models.TextChoices):
    REPORTADO = "reportado", "Reportado"
    EN_REVISION = "en_revision", "En revisión"
    EN_ATENCION = "en_atencion", "En atención"
    RESUELTO = "resuelto", "Resuelto"
    CANCELADO = "cancelado", "Cancelado"


ABIERTOS = [EstadoReporte.REPORTADO, EstadoReporte.EN_REVISION, EstadoReporte.EN_ATENCION]
TRANSICIONES = {
    "reportado": ["en_revision", "cancelado"],
    "en_revision": ["en_atencion", "resuelto", "cancelado"],
    "en_atencion": ["resuelto", "cancelado"],
    "resuelto": [],
    "cancelado": [],
}


class Reporte(models.Model):
    ocupacion = models.ForeignKey("ocupaciones.Ocupacion", on_delete=models.PROTECT, related_name="reportes")
    descripcion = models.TextField("descripción")
    ubicacion = models.CharField("ubicación", max_length=120, blank=True)
    evidencia = models.FileField("fotografía", upload_to="evidencias/", blank=True)
    prioridad = models.CharField(max_length=10, default="media", choices=[("baja", "Baja"), ("media", "Media"), ("alta", "Alta")])
    estado = models.CharField(max_length=15, choices=EstadoReporte.choices, default=EstadoReporte.REPORTADO)
    responsabilidad = models.CharField(max_length=20, default="por_definir",
                                       choices=[("por_definir", "Por definir"), ("desgaste", "Desgaste habitual"), ("mal_uso", "Mal uso")])
    justificacion = models.TextField("justificación de la responsabilidad", blank=True)
    costo_estimado = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    resolucion = models.TextField("resolución o motivo", blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "reporte_mantenimiento"
        ordering = ["-creado"]


class Seguimiento(models.Model):
    reporte = models.ForeignKey(Reporte, on_delete=models.PROTECT, related_name="seguimientos")
    estado_anterior = models.CharField(max_length=15)
    estado_nuevo = models.CharField(max_length=15, choices=EstadoReporte.choices)
    nota = models.TextField(blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "seguimiento_reporte"
        ordering = ["fecha", "id"]
