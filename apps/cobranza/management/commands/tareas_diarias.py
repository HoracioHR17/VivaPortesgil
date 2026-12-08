from django.core.management.base import BaseCommand

from apps.cobranza.services import generar_obligaciones, recalcular_multas
from apps.inmuebles.models import Inquilino


class Command(BaseCommand):
    help = "Genera las obligaciones faltantes y actualiza las multas. Idempotente; programar a diario."

    def handle(self, *args, **options):
        nuevas = generar_obligaciones()
        inquilinos = Inquilino.objects.filter(ocupaciones__isnull=False).distinct()
        for inquilino in inquilinos:
            recalcular_multas(inquilino)
        self.stdout.write(f"{nuevas} obligaciones nuevas; multas revisadas para {len(inquilinos)} inquilinos.")
