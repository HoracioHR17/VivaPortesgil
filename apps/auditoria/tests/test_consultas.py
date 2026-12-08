from datetime import timedelta

from django.utils import timezone

from apps.cobranza.tests.base import Escenario
from apps.inmuebles.models import Unidad


class ConsultasTest(Escenario):
    def setUp(self):
        super().setUp()
        self.oc = self.activa()  # reserva + 5 pagos confirmados + activación = 7 movimientos
        self.otro = self.crear_inquilino("otro@ejemplo.com")
        self.depto = Unidad.objects.get(clave="DEPTO01")
        self.reservar(unidad=self.depto, inquilino=self.otro)  # 1 movimiento
        self.client.force_login(self.admin)

    def movimientos(self, **filtros):
        return list(self.client.get("/auditoria/", filtros).context["object_list"])

    def test_rf21_filtra_por_inquilino_unidad_y_fechas(self):
        self.assertEqual(len(self.movimientos()), 8)
        propios = self.movimientos(inquilino=self.inquilino.pk)
        self.assertEqual(len(propios), 7)
        self.assertEqual({m.accion for m in propios}, {"UNIDAD_RESERVADA", "PAGO_CONFIRMADO", "OCUPACION_ACTIVADA"})
        self.assertEqual([m.accion for m in self.movimientos(unidad=self.depto.pk)], ["UNIDAD_RESERVADA"])
        self.assertEqual(len(self.movimientos(unidad=self.casa.pk, inquilino=self.otro.pk)), 0)
        hoy = timezone.localdate()
        self.assertEqual(len(self.movimientos(desde=hoy, hasta=hoy)), 8)
        self.assertEqual(len(self.movimientos(desde=hoy + timedelta(days=1))), 0)
        self.assertEqual(len(self.movimientos(hasta=hoy - timedelta(days=1))), 0)

    def test_la_unidad_muestra_su_historial_de_ocupaciones(self):
        respuesta = self.client.get(f"/unidades/{self.casa.pk}/")
        self.assertContains(respuesta, "Historial de ocupaciones")
        self.assertContains(respuesta, self.inquilino.nombre_completo)
        self.assertNotContains(respuesta, self.otro.nombre_completo)

    def test_rnf02_operaciones_delicadas_piden_confirmacion(self):
        sol = self.solicitud(self.oc.obligaciones.create(concepto="DANO", importe=10, periodo=self.hoy.replace(day=1),
                                                         fecha_vencimiento=self.hoy))
        for url, veces in ((f"/solicitudes/{sol.pk}/", 2), (f"/ocupaciones/{self.oc.pk}/estado-cuenta/", 5), (f"/bajas/{self.oc.pk}/", 1)):
            self.assertContains(self.client.get(url), "data-confirmar=", count=veces, msg_prefix=url)
