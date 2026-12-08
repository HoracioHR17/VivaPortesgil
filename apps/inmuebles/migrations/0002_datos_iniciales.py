from decimal import Decimal

from django.db import migrations


def cargar(apps, schema_editor):
    Unidad = apps.get_model("inmuebles", "Unidad")
    Tarifa = apps.get_model("inmuebles", "TarifaServicio")
    for prefijo, tipo, cantidad, renta in (("CASA", "casa", 10, "4000.00"), ("DEPTO", "departamento", 15, "3000.00")):
        for n in range(1, cantidad + 1):
            Unidad.objects.get_or_create(clave=f"{prefijo}{n:02d}", defaults={"tipo": tipo, "renta_mensual": Decimal(renta)})
    for concepto in ("AGUA", "LUZ", "INTERNET"):
        Tarifa.objects.get_or_create(concepto=concepto, defaults={"importe": Decimal("500.00")})


class Migration(migrations.Migration):
    dependencies = [("inmuebles", "0001_initial")]
    # Migracion y no fixture: repetir loaddata en un despliegue reiniciaria el estado de las unidades.
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
