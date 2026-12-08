from decimal import Decimal

from django.conf import settings
from django.db import models

MENSUALES = ["RENTA", "AGUA", "LUZ", "INTERNET"]


class Concepto(models.TextChoices):
    RENTA = "RENTA", "Renta"
    AGUA = "AGUA", "Agua"
    LUZ = "LUZ", "Luz"
    INTERNET = "INTERNET", "Internet"
    DEPOSITO = "DEPOSITO", "Depósito de garantía"
    DANO = "DANO", "Daño"
    MULTA = "MULTA", "Multas por atraso"


class EstadoObligacion(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    PAGADA = "pagada", "Pagada"
    CANCELADA = "cancelada", "Cancelada"


class EstadoSolicitud(models.TextChoices):
    EN_REVISION = "en_revision", "En revisión"
    APROBADA = "aprobada", "Aprobada"
    RECHAZADA = "rechazada", "Rechazada"
    ANULADA = "anulada", "Anulada"


class Obligacion(models.Model):
    ocupacion = models.ForeignKey("ocupaciones.Ocupacion", on_delete=models.PROTECT, related_name="obligaciones")
    concepto = models.CharField(max_length=15, choices=Concepto.choices)
    periodo = models.DateField()
    importe = models.DecimalField(max_digits=12, decimal_places=2)
    cubierto_deposito = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    fecha_vencimiento = models.DateField()
    es_proporcional = models.BooleanField(default=False)
    estado = models.CharField(max_length=15, choices=EstadoObligacion.choices, default=EstadoObligacion.PENDIENTE)
    fecha_liquidacion = models.DateField(null=True, blank=True)
    descripcion = models.TextField(blank=True)

    class Meta:
        db_table = "obligacion"
        ordering = ["periodo", "fecha_vencimiento", "id"]
        constraints = [
            # Solo renta, servicios y deposito: puede haber varios danos o cargos de multa en un mes.
            models.UniqueConstraint(fields=["ocupacion", "concepto", "periodo"], condition=models.Q(concepto__in=MENSUALES + ["DEPOSITO"]),
                                    name="obligacion_unica_por_periodo"),
            models.CheckConstraint(condition=models.Q(importe__gt=0), name="obligacion_importe_positivo"),
            models.CheckConstraint(condition=models.Q(cubierto_deposito__gte=0, cubierto_deposito__lte=models.F("importe")),
                                   name="obligacion_cubierto_valido"),
            models.CheckConstraint(condition=models.Q(concepto__in=Concepto.values), name="obligacion_concepto_valido"),
        ]

    @property
    def saldo(self):
        return Decimal("0.00") if self.estado != EstadoObligacion.PENDIENTE else self.importe - self.cubierto_deposito


class SolicitudPago(models.Model):
    referencia = models.CharField(max_length=40, unique=True)
    obligacion = models.ForeignKey(Obligacion, on_delete=models.PROTECT, related_name="solicitudes")
    periodo = models.DateField()
    importe_declarado = models.DecimalField(max_digits=12, decimal_places=2)
    fecha_declarada = models.DateField()
    fecha_registro = models.DateTimeField(auto_now_add=True)
    registrada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    estado = models.CharField(max_length=15, choices=EstadoSolicitud.choices, default=EstadoSolicitud.EN_REVISION)
    motivo_rechazo = models.TextField(blank=True)
    observaciones = models.TextField(blank=True)
    fecha_validacion = models.DateTimeField(null=True, blank=True)
    validado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "solicitud_pago"
        ordering = ["-fecha_registro", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["obligacion"], condition=models.Q(estado="en_revision"), name="una_solicitud_en_revision"),
        ]


class Pago(models.Model):
    solicitud = models.OneToOneField(SolicitudPago, on_delete=models.PROTECT, related_name="pago")
    obligacion = models.ForeignKey(Obligacion, on_delete=models.PROTECT, related_name="pagos")
    importe = models.DecimalField(max_digits=12, decimal_places=2)
    fecha_efectiva = models.DateField()
    estado = models.CharField(max_length=10, default="vigente", choices=[("vigente", "Vigente"), ("anulado", "Anulado")])
    confirmado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha_confirmacion = models.DateTimeField()
    motivo_anulacion = models.TextField(blank=True)

    class Meta:
        db_table = "pago"
        ordering = ["-fecha_confirmacion"]
        constraints = [models.UniqueConstraint(fields=["obligacion"], condition=models.Q(estado="vigente"), name="un_pago_vigente")]


class MultaDiaria(models.Model):
    inquilino = models.ForeignKey("inmuebles.Inquilino", on_delete=models.PROTECT, related_name="multas")
    ocupacion = models.ForeignKey("ocupaciones.Ocupacion", on_delete=models.PROTECT, related_name="multas")
    fecha = models.DateField()
    importe = models.DecimalField(max_digits=12, decimal_places=2)
    vigente = models.BooleanField(default=True)
    cargo = models.ForeignKey(Obligacion, null=True, blank=True, on_delete=models.PROTECT, related_name="dias_multa")

    class Meta:
        db_table = "multa_diaria"
        ordering = ["fecha"]
        constraints = [models.UniqueConstraint(fields=["inquilino", "fecha"], condition=models.Q(vigente=True), name="una_multa_por_dia")]
