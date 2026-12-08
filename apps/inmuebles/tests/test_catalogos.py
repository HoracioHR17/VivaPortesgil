from decimal import Decimal

from django.test import TestCase

from apps.auditoria.models import Auditoria
from apps.cuentas.models import Usuario
from apps.inmuebles.models import Inquilino, TarifaServicio, Unidad

DATOS_INQ = {"nombre_completo": "Persona Ficticia", "telefono": "2290000000", "correo_contacto": "ficticia@ejemplo.com"}


class CatalogosTest(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_superuser("admin@ejemplo.com", "x")
        self.client.force_login(self.admin)

    def unidad(self, **cambios):
        return {"clave": "CASA11", "tipo": "casa", "renta_mensual": "4000.00", "estado": "disponible", **cambios}

    def test_datos_iniciales(self):
        self.assertEqual(Unidad.objects.filter(tipo="casa").count(), 10)
        self.assertEqual(Unidad.objects.filter(tipo="departamento").count(), 15)
        self.assertEqual(sum(t.importe for t in TarifaServicio.objects.all()), Decimal("1500.00"))

    def test_pa03_pa04_alta_y_clave_duplicada(self):
        self.client.post("/unidades/nueva/", self.unidad())
        self.assertTrue(Unidad.objects.filter(clave="CASA11").exists())
        self.assertContains(self.client.post("/unidades/nueva/", self.unidad(clave="casa11")), "Ya existe una unidad")

    def test_no_se_puede_marcar_ocupada_a_mano(self):
        self.client.post("/unidades/nueva/", self.unidad(estado="ocupada"))
        self.assertFalse(Unidad.objects.filter(clave="CASA11").exists())

    def test_filtros(self):
        respuesta = self.client.get("/unidades/?tipo=casa&estado=disponible")
        self.assertEqual(len(respuesta.context["object_list"]), 10)

    def test_pa05_inquilino_pendiente_con_temporal_funcional(self):
        respuesta = self.client.post("/inquilinos/nuevo/", DATOS_INQ)
        inquilino = Inquilino.objects.get()
        self.assertEqual(inquilino.estado, "pendiente")
        self.assertTrue(inquilino.usuario.check_password(respuesta.context["temporal"]))
        self.assertTrue(inquilino.usuario.debe_cambiar_password)
        self.assertTrue(Auditoria.objects.filter(accion="INQUILINO_CREADO").exists())
        repetido = self.client.post("/inquilinos/nuevo/", {**DATOS_INQ, "correo_contacto": "FICTICIA@ejemplo.com"})
        self.assertContains(repetido, "Ya existe una cuenta")

    def test_temporal_exige_verificacion_telefonica(self):
        self.client.post("/inquilinos/nuevo/", DATOS_INQ)
        inquilino = Inquilino.objects.get()
        antes = inquilino.usuario.password
        self.client.post(f"/inquilinos/{inquilino.pk}/contrasena-temporal/")
        inquilino.usuario.refresh_from_db()
        self.assertEqual(inquilino.usuario.password, antes)
