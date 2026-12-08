from datetime import timedelta

from django.contrib.auth.hashers import identify_hasher
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.auditoria.models import Auditoria
from apps.cuentas.models import Rol, Usuario
from apps.cuentas.services import emitir_password_temporal

CLAVE = "Clave-de-prueba-2026"


class AccesoTest(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_superuser("admin@ejemplo.com", CLAVE)
        self.inq = Usuario.objects.create_user("inq@ejemplo.com", CLAVE)

    def entrar(self, correo, clave, client=None):
        return (client or self.client).post(reverse("cuentas:entrar"), {"correo": correo, "password": clave})

    def test_pa01_cada_rol_llega_a_su_inicio(self):
        for correo, destino in (("ADMIN@ejemplo.com", "/panel/"), ("inq@ejemplo.com", "/mi/arrendamiento/")):
            c = Client()
            self.entrar(correo, CLAVE, c)
            self.assertRedirects(c.get("/"), destino, fetch_redirect_response=False)

    def test_cp01_mismo_mensaje_si_falla_correo_o_clave(self):
        for correo, clave in (("inq@ejemplo.com", "mala"), ("nadie@ejemplo.com", CLAVE)):
            self.assertContains(self.entrar(correo, clave), "Correo o contraseña incorrectos")
            self.assertNotIn("_auth_user_id", self.client.session)

    def test_bloqueo_al_quinto_intento_y_fin_del_bloqueo(self):
        for _ in range(5):
            self.entrar("inq@ejemplo.com", "mala")
        self.assertContains(self.entrar("inq@ejemplo.com", CLAVE), "Cuenta bloqueada temporalmente")
        Usuario.objects.filter(pk=self.inq.pk).update(bloqueado_hasta=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.entrar("inq@ejemplo.com", CLAVE).status_code, 302)

    def test_cuenta_desactivada_no_entra_y_pierde_su_sesion(self):
        self.client.force_login(self.inq)
        Usuario.objects.filter(pk=self.inq.pk).update(activo=False)
        self.assertEqual(self.client.get("/mi/arrendamiento/").status_code, 302)
        self.assertContains(self.entrar("inq@ejemplo.com", CLAVE), "incorrectos")

    def test_pc03_temporal_invalida_sesion_obliga_cambio_y_expira(self):
        previa = Client()
        previa.force_login(self.inq)
        temporal = emitir_password_temporal(self.inq, self.admin)
        self.assertIn("/acceso/entrar/", previa.get("/mi/arrendamiento/").url)
        self.assertContains(self.entrar("inq@ejemplo.com", CLAVE), "incorrectos")
        self.entrar("inq@ejemplo.com", temporal)
        self.assertRedirects(self.client.get("/mi/arrendamiento/"), "/acceso/cambiar-contrasena/")
        nueva = "Otra-clave-muy-larga-77"
        self.client.post("/acceso/cambiar-contrasena/", {"old_password": temporal, "new_password1": nueva, "new_password2": nueva})
        self.assertEqual(self.client.get("/mi/arrendamiento/").status_code, 200)
        self.assertContains(self.entrar("inq@ejemplo.com", temporal, Client()), "incorrectos")
        registro = Auditoria.objects.get(accion="PASSWORD_TEMPORAL_EMITIDA")
        self.assertNotIn(temporal, f"{registro.datos_anteriores}{registro.datos_nuevos}{registro.motivo}")

    def test_no_se_puede_repetir_la_temporal_como_nueva(self):
        temporal = emitir_password_temporal(self.inq, self.admin)
        self.entrar("inq@ejemplo.com", temporal)
        self.client.post("/acceso/cambiar-contrasena/", {"old_password": temporal, "new_password1": temporal, "new_password2": temporal})
        self.inq.refresh_from_db()
        self.assertTrue(self.inq.debe_cambiar_password)

    def test_pc02_salir_invalida_el_acceso(self):
        self.client.force_login(self.inq)
        self.client.post("/acceso/salir/")
        self.assertIn("/acceso/entrar/", self.client.get("/mi/arrendamiento/").url)

    def test_pc05_post_sin_csrf_es_403(self):
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(self.entrar("inq@ejemplo.com", CLAVE, c).status_code, 403)

    def test_pc07_solo_hash_argon2(self):
        guardado = Usuario.objects.get(pk=self.inq.pk).password
        self.assertNotIn(CLAVE, guardado)
        self.assertEqual(identify_hasher(guardado).algorithm, "argon2")
        self.assertEqual(self.inq.rol, Rol.INQUILINO)
