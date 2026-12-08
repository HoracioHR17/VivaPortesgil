from django.conf import settings
from django.db import models


class TipoUnidad(models.TextChoices):
    CASA = "casa", "Casa"
    DEPARTAMENTO = "departamento", "Departamento"


class EstadoUnidad(models.TextChoices):
    DISPONIBLE = "disponible", "Disponible"
    RESERVADA = "reservada", "Reservada"
    OCUPADA = "ocupada", "Ocupada"
    MANTENIMIENTO = "mantenimiento", "En mantenimiento"
    INACTIVA = "inactiva", "Inactiva"


# Reservada y Ocupada solo las asigna el flujo de ocupaciones (Incremento 2).
ESTADOS_MANUALES = [EstadoUnidad.DISPONIBLE, EstadoUnidad.MANTENIMIENTO, EstadoUnidad.INACTIVA]


class EstadoInquilino(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    ACTIVO = "activo", "Activo"
    BAJA = "baja", "Baja"


class Unidad(models.Model):
    clave = models.CharField(max_length=10, unique=True)
    tipo = models.CharField(max_length=15, choices=TipoUnidad.choices)
    descripcion = models.TextField("descripción", blank=True)
    renta_mensual = models.DecimalField(max_digits=12, decimal_places=2)
    estado = models.CharField(max_length=20, choices=EstadoUnidad.choices, default=EstadoUnidad.DISPONIBLE)
    observaciones = models.TextField(blank=True)

    class Meta:
        db_table = "unidad"
        ordering = ["clave"]
        constraints = [
            models.CheckConstraint(condition=models.Q(renta_mensual__gt=0), name="unidad_renta_positiva"),
            models.CheckConstraint(condition=models.Q(tipo__in=TipoUnidad.values), name="unidad_tipo_valido"),
            models.CheckConstraint(condition=models.Q(estado__in=EstadoUnidad.values), name="unidad_estado_valido"),
        ]

    def __str__(self):
        return self.clave


class Inquilino(models.Model):
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="inquilino")
    nombre_completo = models.CharField(max_length=150)
    telefono = models.CharField("teléfono", max_length=20)
    correo_contacto = models.EmailField("correo de contacto")
    estado = models.CharField(max_length=20, choices=EstadoInquilino.choices, default=EstadoInquilino.PENDIENTE)
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inquilino"
        ordering = ["nombre_completo"]
        constraints = [
            models.CheckConstraint(condition=models.Q(estado__in=EstadoInquilino.values), name="inquilino_estado_valido")
        ]

    def __str__(self):
        return self.nombre_completo


class TarifaServicio(models.Model):
    """Tarifa vigente. Cada ocupacion y obligacion copiara su importe (RN-03)."""

    concepto = models.CharField(max_length=15, unique=True)
    importe = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "tarifa_servicio"
        ordering = ["concepto"]
        constraints = [
            models.CheckConstraint(condition=models.Q(concepto__in=["AGUA", "LUZ", "INTERNET"]), name="tarifa_concepto_valido"),
            models.CheckConstraint(condition=models.Q(importe__gt=0), name="tarifa_importe_positivo"),
        ]
