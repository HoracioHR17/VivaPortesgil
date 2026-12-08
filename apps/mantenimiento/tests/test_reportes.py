from apps.cobranza.tests.base import Escenario
from apps.inmuebles.models import Unidad
from apps.mantenimiento.models import Reporte


class ReportesTest(Escenario):
    def test_pa13_el_reporte_nace_reportado_y_ligado_a_su_ocupacion(self):
        oc = self.activa()
        ajena = self.reservar(unidad=Unidad.objects.get(clave="DEPTO01"), inquilino=self.crear_inquilino("otro@ejemplo.com"))
        self.client.force_login(self.inquilino.usuario)
        # La ocupación nunca viene del cliente: un identificador ajeno se ignora (RN-14).
        self.client.post("/mi/mantenimiento/nuevo/", {"descripcion": "Fuga en el lavabo", "prioridad": "media", "ocupacion": ajena.pk})
        reporte = Reporte.objects.get()
        self.assertEqual((reporte.estado, reporte.ocupacion_id, reporte.responsabilidad), ("reportado", oc.pk, "por_definir"))
        self.assertFalse(oc.obligaciones.filter(concepto="DANO").exists())  # no genera cargos

    def test_sin_ocupacion_activa_no_se_puede_reportar(self):
        self.reservar()
        self.client.force_login(self.inquilino.usuario)
        self.client.post("/mi/mantenimiento/nuevo/", {"descripcion": "Fuga", "prioridad": "media"})
        self.assertFalse(Reporte.objects.exists())

    def test_rf17_seguimiento_conserva_fecha_y_responsable(self):
        reporte = Reporte.objects.create(ocupacion=self.activa(), descripcion="Fuga")
        datos = {"estado": "en_revision", "responsabilidad": "mal_uso", "justificacion": "Golpe en la llave", "costo_estimado": "350", "nota": ""}
        self.client.force_login(self.inquilino.usuario)
        self.assertEqual(self.client.post(f"/mantenimiento/{reporte.pk}/", datos).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(f"/mantenimiento/{reporte.pk}/", datos)
        self.client.post(f"/mantenimiento/{reporte.pk}/", {**datos, "estado": "cancelado"})  # sin motivo: se rechaza
        reporte.refresh_from_db()
        self.assertEqual((reporte.estado, reporte.responsabilidad, reporte.costo_estimado), ("en_revision", "mal_uso", 350))
        seguimiento = reporte.seguimientos.get()
        self.assertEqual((seguimiento.usuario, seguimiento.estado_anterior, seguimiento.estado_nuevo), (self.admin, "reportado", "en_revision"))
        self.assertIsNotNone(seguimiento.fecha)
