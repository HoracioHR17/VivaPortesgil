from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.cobranza import services as cobranza
from apps.comun import hoy
from apps.cuentas.models import Rol, Usuario
from apps.inmuebles.models import Inquilino, Unidad
from apps.mantenimiento.models import Reporte
from apps.ocupaciones import services as ocupaciones

CLAVE = "Demo-local-2026!"


class Command(BaseCommand):
    help = "Datos FICTICIOS para demostracion. Solo con DJANGO_DEBUG=True y sin inquilinos previos."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or Inquilino.objects.exists():
            raise CommandError("Solo en una instalacion de prueba vacia (DEBUG=True).")
        admin = Usuario.objects.create_user("admin@ejemplo.com", CLAVE, rol=Rol.ADMINISTRADOR, debe_cambiar_password=False)

        def inquilino(correo, nombre):
            usuario = Usuario.objects.create_user(correo, CLAVE, debe_cambiar_password=False)
            return Inquilino.objects.create(usuario=usuario, nombre_completo=nombre, telefono="2290000000", correo_contacto=correo)

        inicio = hoy().replace(day=1)
        ana = inquilino("ana@ejemplo.com", "Ana Ficticia")
        oc = ocupaciones.incorporar_existente(ana.pk, Unidad.objects.get(clave="CASA01").pk,
                                              inicio - timedelta(days=200), inicio, Decimal("4000"), admin)
        renta = oc.obligaciones.get(concepto="RENTA")
        cobranza.registrar_solicitud(renta.pk, renta.saldo, hoy(), ana.usuario)
        Reporte.objects.create(ocupacion=oc, descripcion="Fuga en el lavabo", ubicacion="Baño", prioridad="alta")
        beto = inquilino("beto@ejemplo.com", "Beto Ficticio")
        ocupaciones.reservar(beto.pk, Unidad.objects.get(clave="DEPTO01").pk, hoy() + timedelta(days=3), admin)
        self.stdout.write(f"Listo. admin@ejemplo.com, ana@ejemplo.com, beto@ejemplo.com · contraseña {CLAVE}")
