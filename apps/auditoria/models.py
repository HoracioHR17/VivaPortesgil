from django.conf import settings
from django.db import models


class SoloInsercionError(Exception):
    pass


class AuditoriaQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise SoloInsercionError("La auditoría no se modifica.")

    def delete(self):
        raise SoloInsercionError("La auditoría no se elimina.")


class Auditoria(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    accion = models.CharField(max_length=40)
    entidad = models.CharField(max_length=40)
    registro_id = models.BigIntegerField()
    datos_anteriores = models.JSONField(null=True, blank=True)
    datos_nuevos = models.JSONField(null=True, blank=True)
    motivo = models.TextField(blank=True)
    fecha_hora = models.DateTimeField(auto_now_add=True)

    objects = AuditoriaQuerySet.as_manager()

    class Meta:
        db_table = "auditoria"
        ordering = ["-fecha_hora", "-id"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise SoloInsercionError("La auditoría no se modifica.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise SoloInsercionError("La auditoría no se elimina.")
