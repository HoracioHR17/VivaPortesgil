from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from apps.inmuebles.models import TarifaServicio
from apps.mantenimiento.models import Reporte
from apps.mantenimiento.services import actualizar
from apps.comun import ReglaNegocioError

from .base import Escenario


class AccesoWebTest(Escenario):
    def test_cp02_inquilino_no_accede_a_lo_ajeno(self):
        ajeno = self.crear_inquilino("ajeno@ejemplo.com")
        oc = self.reservar(inquilino=ajeno)
        ob = oc.obligaciones.first()
        sol = self.solicitud(ob)
        reporte = Reporte.objects.create(ocupacion=oc, descripcion="x")
        self.client.force_login(self.inquilino.usuario)
        for url in (f"/mi/estado-cuenta/{oc.pk}/", f"/mi/solicitudes/nueva/{ob.pk}/", f"/mantenimiento/{reporte.pk}/evidencia/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        for url in (f"/ocupaciones/{oc.pk}/estado-cuenta/", f"/solicitudes/{sol.pk}/", f"/bajas/{oc.pk}/",
                    f"/ocupaciones/nueva/{ajeno.pk}/", f"/mantenimiento/{reporte.pk}/"):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        for url in (f"/solicitudes/{sol.pk}/confirmar/", f"/ocupaciones/{oc.pk}/activar/", f"/bajas/{oc.pk}/"):
            self.assertEqual(self.client.post(url).status_code, 403, url)

    def test_todas_las_pantallas_responden(self):
        oc = self.activa()
        self.fijar_hoy(self.hoy.replace(month=12, day=3))
        sol = self.solicitud(oc.obligaciones.create(concepto="DANO", importe=10, periodo=self.hoy.replace(day=1), fecha_vencimiento=self.hoy))
        reporte = Reporte.objects.create(ocupacion=oc, descripcion="Fuga")
        libre = self.crear_inquilino("libre@ejemplo.com")
        self.client.force_login(self.admin)
        for url in ("/panel/", "/ocupaciones/", f"/ocupaciones/nueva/{libre.pk}/", f"/ocupaciones/existente/{libre.pk}/",
                    f"/ocupaciones/{oc.pk}/estado-cuenta/", "/obligaciones/vencidas/", "/solicitudes/", f"/solicitudes/{sol.pk}/",
                    f"/bajas/{oc.pk}/", "/mantenimiento/", f"/mantenimiento/{reporte.pk}/", f"/inquilinos/{self.inquilino.pk}/", "/auditoria/",
                    "/unidades/", "/unidades/nueva/", f"/unidades/{self.casa.pk}/", "/tarifas/", "/inquilinos/", "/inquilinos/nuevo/",
                    "/acceso/cambiar-contrasena/", f"/obligaciones/{sol.obligacion_id}/registrar-pago/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.client.force_login(self.inquilino.usuario)
        pendiente = oc.obligaciones.create(concepto="DANO", importe=5, periodo=self.hoy.replace(day=1), fecha_vencimiento=self.hoy)
        for url in ("/mi/arrendamiento/", "/mi/estado-cuenta/", f"/mi/estado-cuenta/{oc.pk}/", "/mi/solicitudes/",
                    f"/mi/solicitudes/nueva/{pendiente.pk}/", "/mi/mantenimiento/", "/mi/mantenimiento/nuevo/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    @override_settings(MEDIA_ROOT="/tmp/vp-media-pruebas")
    def test_cp12_reporte_con_fotografia_validada(self):
        oc = self.activa()
        self.client.force_login(self.inquilino.usuario)
        falso = SimpleUploadedFile("foto.png", b"<script>alert(1)</script>", content_type="image/png")
        self.client.post("/mi/mantenimiento/nuevo/", {"descripcion": "Fuga", "prioridad": "alta", "evidencia": falso})
        self.assertFalse(Reporte.objects.exists())
        foto = SimpleUploadedFile("foto.png", b"\x89PNG\r\n\x1a\n0000", content_type="image/png")
        self.client.post("/mi/mantenimiento/nuevo/", {"descripcion": "Fuga", "prioridad": "alta", "evidencia": foto})
        reporte = Reporte.objects.get(ocupacion=oc)
        self.assertEqual(self.client.get(f"/mantenimiento/{reporte.pk}/evidencia/").status_code, 200)
        with self.assertRaises(ReglaNegocioError):
            actualizar(reporte.pk, self.admin, "resuelto", "desgaste", "", None, "ok")
        actualizar(reporte.pk, self.admin, "en_revision", "desgaste", "", None, "")
        with self.assertRaises(ReglaNegocioError):
            actualizar(reporte.pk, self.admin, "cancelado", "desgaste", "", None, "")
        self.assertEqual(reporte.seguimientos.count(), 1)

    def test_tarifas_no_cambian_lo_acordado(self):
        oc = self.reservar()
        self.client.force_login(self.admin)
        self.client.post("/tarifas/", {"AGUA": "600", "LUZ": "500", "INTERNET": "500"})
        oc.refresh_from_db()
        self.assertEqual(oc.servicios_acordados["AGUA"], "500.00")
        self.assertEqual(TarifaServicio.objects.get(concepto="AGUA").importe, 600)
