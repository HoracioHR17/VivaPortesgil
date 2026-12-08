from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase

from apps.cobranza import services as cobranza
from apps.cobranza.models import Obligacion
from apps.cuentas.models import Rol, Usuario
from apps.inmuebles.models import Inquilino, Unidad
from apps.ocupaciones import services as ocupaciones


class Escenario(TestCase):
    """Todas las pruebas fijan 'hoy' para no depender del calendario."""

    def setUp(self):
        self.fijar_hoy(date(2026, 11, 16))
        self.admin = Usuario.objects.create_user("admin@ejemplo.com", "x", rol=Rol.ADMINISTRADOR)
        self.inquilino = self.crear_inquilino("inq@ejemplo.com")
        self.casa = Unidad.objects.get(clave="CASA01")

    def fijar_hoy(self, dia):
        parche = patch("apps.comun.hoy", return_value=dia)
        parche.start()
        self.addCleanup(parche.stop)
        self.hoy = dia

    def crear_inquilino(self, correo):
        return Inquilino.objects.create(usuario=Usuario.objects.create_user(correo, "x"),
                                        nombre_completo=correo, telefono="1", correo_contacto=correo)

    def reservar(self, ingreso=date(2026, 11, 16), unidad=None, inquilino=None):
        return ocupaciones.reservar((inquilino or self.inquilino).pk, (unidad or self.casa).pk, ingreso, self.admin)

    def solicitud(self, ob):
        ob.refresh_from_db()
        return cobranza.registrar_solicitud(ob.pk, ob.saldo, self.hoy, self.admin)

    def pagar(self, ob, fecha=None):
        sol = self.solicitud(ob)
        cobranza.confirmar_pago(sol.pk, fecha or self.hoy, self.admin)
        return sol

    def activa(self, ingreso=date(2026, 11, 16)):
        oc = self.reservar(ingreso)
        for ob in oc.obligaciones.all():
            self.pagar(ob, min(ingreso, self.hoy))
        ocupaciones.activar(oc.pk, self.admin)
        oc.refresh_from_db()
        return oc

    def ob(self, oc, concepto, periodo=None):
        filtro = {"periodo": periodo} if periodo else {}
        return Obligacion.objects.filter(ocupacion=oc, concepto=concepto, **filtro).exclude(estado="cancelada").latest("periodo", "id")

    def total_multas(self):
        return sum(m.importe for m in self.inquilino.multas.filter(vigente=True)) or Decimal(0)
