from django.test import TestCase

from apps.cuentas.models import Usuario
from apps.inmuebles.models import Inquilino, Unidad


class PermisosTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user("inq@ejemplo.com", "x")
        self.otro = Inquilino.objects.create(
            usuario=Usuario.objects.create_user("otro@ejemplo.com", "x"),
            nombre_completo="Otro Ficticio", telefono="1", correo_contacto="otro@ejemplo.com",
        )
        pk = self.otro.pk
        self.lecturas = ["/panel/", "/unidades/", "/unidades/nueva/", "/inquilinos/", f"/inquilinos/{pk}/", "/auditoria/"]
        self.escrituras = ["/unidades/nueva/", "/inquilinos/nuevo/", f"/inquilinos/{pk}/",
                           f"/inquilinos/{pk}/contrasena-temporal/", f"/inquilinos/{pk}/cuenta/"]

    def test_sin_sesion_redirige_a_acceso(self):
        for url in self.lecturas + ["/mi/arrendamiento/"]:
            self.assertIn("/acceso/entrar/", self.client.get(url).url, url)

    def test_pa17_pc04_inquilino_no_ve_ni_modifica(self):
        self.client.force_login(self.usuario)
        for url in self.lecturas:
            self.assertEqual(self.client.get(url).status_code, 403, url)
        clave_antes, unidades = self.otro.usuario.password, Unidad.objects.count()
        for url in self.escrituras:
            respuesta = self.client.post(url, {"identidad_verificada": "si", "activo": "no", "nombre_completo": "X"})
            self.assertEqual(respuesta.status_code, 403, url)
        self.otro.refresh_from_db()
        self.otro.usuario.refresh_from_db()
        self.assertEqual((self.otro.nombre_completo, self.otro.usuario.password, self.otro.usuario.activo),
                         ("Otro Ficticio", clave_antes, True))
        self.assertEqual(Unidad.objects.count(), unidades)
