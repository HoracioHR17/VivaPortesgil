from decimal import Decimal

from django.conf import settings
from django.db import models


class Deposito(models.Model):
    ocupacion = models.OneToOneField("ocupaciones.Ocupacion", on_delete=models.PROTECT, related_name="deposito")
    importe = models.DecimalField(max_digits=12, decimal_places=2)
    confirmado = models.BooleanField(default=False)
    saldo_disponible = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))

    class Meta:
        db_table = "deposito"
        constraints = [models.CheckConstraint(condition=models.Q(saldo_disponible__gte=0), name="deposito_sin_saldo_negativo")]


class MovimientoDeposito(models.Model):
    deposito = models.ForeignKey(Deposito, on_delete=models.PROTECT, related_name="movimientos")
    tipo = models.CharField(max_length=15, choices=[("aplicacion", "Aplicación"), ("devolucion", "Devolución")])
    importe = models.DecimalField(max_digits=12, decimal_places=2)
    obligacion = models.ForeignKey("cobranza.Obligacion", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    motivo = models.TextField()
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "movimiento_deposito"
        ordering = ["fecha", "id"]
        constraints = [models.CheckConstraint(condition=models.Q(importe__gt=0), name="movimiento_importe_positivo")]


class Baja(models.Model):
    ocupacion = models.OneToOneField("ocupaciones.Ocupacion", on_delete=models.PROTECT, related_name="baja")
    fecha_cita = models.DateTimeField()
    resultado_inspeccion = models.TextField(blank=True)
    adeudo_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    danos_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    deposito_aplicado = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    saldo_resultante = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    estado = models.CharField(max_length=15, default="iniciada",
                              choices=[("iniciada", "Iniciada"), ("inspeccionada", "Inspeccionada"), ("completada", "Completada")])
    fecha_cierre = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "baja"
