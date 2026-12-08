import threading
from datetime import date

from django.db import connection
from django.test import TransactionTestCase

from apps.cobranza import services as cobranza
from apps.cobranza.models import Pago
from apps.comun import ReglaNegocioError, hoy
from apps.cuentas.models import Rol, Usuario
from apps.inmuebles.models import Inquilino, TarifaServicio, Unidad
from apps.ocupaciones import services as ocupaciones


class ConcurrenciaTest(TransactionTestCase):
    """CP-09 / PC-09 / PC-10 con conexiones reales en paralelo."""

    def setUp(self):
        for concepto in ("AGUA", "LUZ", "INTERNET"):
            TarifaServicio.objects.get_or_create(concepto=concepto, defaults={"importe": 500})
        self.admin = Usuario.objects.create_user("admin@ejemplo.com", "x", rol=Rol.ADMINISTRADOR)
        usuario = Usuario.objects.create_user("i@ejemplo.com", "x")
        inquilino = Inquilino.objects.create(usuario=usuario, nombre_completo="I", telefono="1", correo_contacto="i@ejemplo.com")
        unidad = Unidad.objects.create(clave="PRUEBA1", tipo="casa", renta_mensual=4000)
        self.oc = ocupaciones.reservar(inquilino.pk, unidad.pk, hoy(), self.admin)

    def en_paralelo(self, funcion):
        resultados, barrera = [], threading.Barrier(2)

        def correr():
            try:
                barrera.wait()
                funcion()
                resultados.append("ok")
            except ReglaNegocioError:
                resultados.append("rechazada")
            finally:
                connection.close()

        hilos = [threading.Thread(target=correr) for _ in range(2)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        return sorted(resultados)

    def test_dos_solicitudes_y_dos_confirmaciones(self):
        renta = self.oc.obligaciones.get(concepto="RENTA")
        registrar = lambda: cobranza.registrar_solicitud(renta.pk, renta.saldo, hoy(), self.admin)
        self.assertEqual(self.en_paralelo(registrar), ["ok", "rechazada"])
        sol = renta.solicitudes.get()
        self.assertEqual(self.en_paralelo(lambda: cobranza.confirmar_pago(sol.pk, hoy(), self.admin)), ["ok", "rechazada"])
        self.assertEqual(Pago.objects.count(), 1)
