from datetime import date, datetime
from decimal import Decimal as D

from django.utils import timezone

from apps.bajas import services
from apps.cobranza import services as cobranza
from apps.cobranza.tests.base import Escenario
from apps.comun import ReglaNegocioError


class BajaTest(Escenario):
    def iniciar(self):
        oc = self.activa()
        services.iniciar(oc.pk, timezone.make_aware(datetime(2026, 11, 30, 10)), self.admin)
        services.registrar_inspeccion(oc.pk, "Revisada", self.admin)
        return oc

    def test_cp14_pa14_no_aplica_mas_que_el_deposito(self):
        oc = self.iniciar()
        services.registrar_dano(oc.pk, D(5000), "Puerta rota", self.admin)
        with self.assertRaises(ReglaNegocioError):
            services.aplicar_deposito(oc.pk, self.ob(oc, "DANO").pk, D(4500), "", self.admin)

    def test_dos_danos_en_el_mismo_mes(self):
        oc = self.iniciar()
        services.registrar_dano(oc.pk, D(100), "Uno", self.admin)
        services.registrar_dano(oc.pk, D(200), "Dos", self.admin)

    def test_cp16_pa16_baja_con_remanente_libera_unidad(self):
        oc = self.iniciar()
        services.registrar_dano(oc.pk, D(1000), "Pintura", self.admin)
        services.aplicar_deposito(oc.pk, self.ob(oc, "DANO").pk, D(1000), "", self.admin)
        services.completar(oc.pk, True, "disponible", self.admin)
        oc.refresh_from_db()
        self.casa.refresh_from_db()
        self.assertEqual((oc.estado, self.casa.estado, oc.baja.saldo_resultante), ("finalizada", "disponible", D(3000)))
        self.assertEqual(oc.deposito.saldo_disponible, D(0))
        self.reservar(inquilino=self.crear_inquilino("nuevo@ejemplo.com"))  # la unidad se vuelve a rentar

    def test_pa15_deuda_mayor_que_el_deposito_queda_por_cobrar(self):
        oc = self.iniciar()
        services.registrar_dano(oc.pk, D(4500), "Daños", self.admin)
        dano = self.ob(oc, "DANO")
        with self.assertRaises(ReglaNegocioError):  # no se cierra con deposito sin aplicar
            services.completar(oc.pk, True, "mantenimiento", self.admin)
        services.aplicar_deposito(oc.pk, dano.pk, D(4000), "", self.admin)
        services.completar(oc.pk, True, "mantenimiento", self.admin)
        oc.refresh_from_db()
        self.assertEqual(oc.baja.saldo_resultante, D(-500))
        self.pagar(dano)  # el resto se cobra por el flujo normal

    def test_multas_se_detienen_al_salir(self):
        oc = self.activa()
        self.fijar_hoy(date(2026, 12, 3))
        cobranza.generar_obligaciones()
        services.iniciar(oc.pk, timezone.now(), self.admin)
        services.registrar_inspeccion(oc.pk, "Revisada", self.admin)
        self.assertEqual(self.ob(oc, "MULTA").importe, D(100))
        for ob in oc.obligaciones.filter(estado="pendiente").order_by("id"):
            if oc.deposito.saldo_disponible:
                services.aplicar_deposito(oc.pk, ob.pk, min(ob.saldo, oc.deposito.saldo_disponible), "", self.admin)
                oc.deposito.refresh_from_db()
        services.completar(oc.pk, True, "disponible", self.admin)
        self.fijar_hoy(date(2026, 12, 20))
        cobranza.recalcular_multas(self.inquilino)
        self.assertEqual(self.total_multas(), D(100))
