from django.db import models


class EstadoOcupacion(models.TextChoices):
    RESERVADA = "reservada", "Reservada"
    ACTIVA = "activa", "Activa"
    EN_BAJA = "en_baja", "En proceso de baja"
    FINALIZADA = "finalizada", "Finalizada"
    CANCELADA = "cancelada", "Cancelada"


VIGENTES = [EstadoOcupacion.RESERVADA, EstadoOcupacion.ACTIVA, EstadoOcupacion.EN_BAJA]


class Ocupacion(models.Model):
    unidad = models.ForeignKey("inmuebles.Unidad", on_delete=models.PROTECT, related_name="ocupaciones")
    inquilino = models.ForeignKey("inmuebles.Inquilino", on_delete=models.PROTECT, related_name="ocupaciones")
    fecha_ingreso = models.DateField()
    fecha_salida = models.DateField(null=True, blank=True)
    estado = models.CharField(max_length=20, choices=EstadoOcupacion.choices)
    renta_acordada = models.DecimalField(max_digits=12, decimal_places=2)
    servicios_acordados = models.JSONField()
    inicio_control = models.DateField()
    es_existente = models.BooleanField(default=False)
    motivo_cancelacion = models.TextField(blank=True)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ocupacion"
        ordering = ["-creada"]
        constraints = [
            models.UniqueConstraint(fields=["unidad"], condition=models.Q(estado__in=VIGENTES), name="una_ocupacion_vigente_por_unidad"),
            models.UniqueConstraint(fields=["inquilino"], condition=models.Q(estado__in=VIGENTES), name="una_ocupacion_vigente_por_inquilino"),
            models.CheckConstraint(condition=models.Q(estado__in=EstadoOcupacion.values), name="ocupacion_estado_valido"),
        ]

    def __str__(self):
        return f"{self.unidad.clave} · {self.inquilino.nombre_completo}"
