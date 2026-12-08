from django.core.management.base import BaseCommand, CommandError

from apps.cuentas.models import Usuario


class Command(BaseCommand):
    help = "Quita el bloqueo temporal de una cuenta (changepassword no lo hace)."

    def add_arguments(self, parser):
        parser.add_argument("correo")

    def handle(self, *args, correo, **options):
        if not Usuario.objects.filter(correo__iexact=correo).update(bloqueado_hasta=None, intentos_fallidos=0):
            raise CommandError("No existe esa cuenta.")
        self.stdout.write("Cuenta desbloqueada.")
