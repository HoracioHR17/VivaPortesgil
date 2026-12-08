from datetime import date
from decimal import Decimal as D
from io import StringIO

from django.core.management import call_command
from django.db import IntegrityError

from apps.auditoria.models import Auditoria
from apps.cobranza import services as cobranza
from apps.cobranza.models import Pago
from apps.cobranza.multas import dias_de_atraso
from apps.comun import ReglaNegocioError
from apps.inmuebles.models import Unidad
from apps.ocupaciones import services as ocupaciones
from apps.ocupaciones.calculos import importe_proporcional
from apps.ocupaciones.models import Ocupacion

from .base import Escenario


class AltasTest(Escenario):
    def test_pa06_pa07_proporcional(self):
        casos = [(4000, date(2026, 11, 16), "2000.00"), (500, date(2026, 11, 16), "250.00"),
                 (3000, date(2026, 12, 10), "2129.03"), (3000, date(2028, 2, 29), "103.45")]
        for mensual, dia, esperado in casos:
            self.assertEqual(importe_proporcional(D(mensual), dia), D(esperado))
        self.assertEqual(importe_proporcional(D(4000), date(2026, 12, 1)), D(4000))

    def test_reserva_genera_cobros_de_ingreso(self):
        oc = self.reservar()
        montos = {o.concepto: o.importe for o in oc.obligaciones.all()}
        self.assertEqual(montos, {"DEPOSITO": D(4000), "RENTA": D(2000), "AGUA": D(250), "LUZ": D(250), "INTERNET": D(250)})
        self.casa.refresh_from_db()
        self.assertEqual(self.casa.estado, "reservada")

    def test_cp03_pc08_no_hay_doble_reserva(self):
        self.reservar()
        with self.assertRaises(ReglaNegocioError):
            self.reservar(inquilino=self.crear_inquilino("dos@ejemplo.com"))
        with self.assertRaises(ReglaNegocioError):
            self.reservar(unidad=Unidad.objects.get(clave="CASA02"))
        with self.assertRaises(IntegrityError):  # tambien lo impide la base de datos
            Ocupacion.objects.create(unidad=self.casa, inquilino=self.crear_inquilino("tres@ejemplo.com"), estado="activa",
                                     fecha_ingreso=self.hoy, inicio_control=self.hoy, renta_acordada=1, servicios_acordados={})

    def test_cp04_pa08_no_activa_sin_deposito(self):
        oc = self.reservar()
        for ob in oc.obligaciones.exclude(concepto="DEPOSITO"):
            self.pagar(ob)
        with self.assertRaisesMessage(ReglaNegocioError, "Depósito"):
            ocupaciones.activar(oc.pk, self.admin)
        self.pagar(self.ob(oc, "DEPOSITO"))
        ocupaciones.activar(oc.pk, self.admin)
        oc.deposito.refresh_from_db()
        self.assertEqual((oc.deposito.confirmado, oc.deposito.saldo_disponible), (True, D(4000)))

    def test_ingreso_el_mes_siguiente_se_puede_pagar_antes(self):
        oc = self.reservar(date(2026, 12, 1))
        self.solicitud(self.ob(oc, "RENTA"))

    def test_activacion_tardia_no_pierde_el_mes(self):
        oc = self.reservar(date(2026, 11, 16))
        for ob in oc.obligaciones.all():
            self.pagar(ob, date(2026, 11, 16))
        self.fijar_hoy(date(2026, 12, 3))
        ocupaciones.activar(oc.pk, self.admin)
        self.assertEqual(oc.obligaciones.filter(periodo=date(2026, 12, 1)).count(), 4)

    def test_incorporar_inquilino_actual_sin_cobros_de_ingreso(self):
        oc = ocupaciones.incorporar_existente(self.inquilino.pk, self.casa.pk, date(2025, 3, 10), date(2026, 11, 1), D(4000), self.admin)
        self.assertEqual(sorted(oc.obligaciones.exclude(concepto="MULTA").values_list("concepto", flat=True)),
                         ["AGUA", "INTERNET", "LUZ", "RENTA"])
        self.assertEqual(oc.deposito.saldo_disponible, D(4000))

    def test_cancelar_libera_unidad(self):
        oc = self.reservar()
        ocupaciones.cancelar(oc.pk, "Desistió", self.admin)
        self.casa.refresh_from_db()
        self.assertEqual(self.casa.estado, "disponible")
        self.assertFalse(oc.obligaciones.exclude(estado="cancelada").exists())
        with self.assertRaises(ReglaNegocioError):
            cobranza.registrar_solicitud(oc.obligaciones.first().pk, D(1), self.hoy, self.admin)


class PagosTest(Escenario):
    def test_cp05_pa10_generacion_sin_duplicados(self):
        oc = self.activa()
        self.fijar_hoy(date(2026, 12, 1))
        call_command("tareas_diarias", stdout=StringIO())
        call_command("tareas_diarias", stdout=StringIO())
        self.assertEqual(oc.obligaciones.filter(periodo=date(2026, 12, 1)).count(), 4)
        self.assertFalse(oc.obligaciones.filter(periodo__gt=date(2026, 12, 1)).exists())

    def test_cp06_pa09_no_hay_pagos_parciales(self):
        renta = self.ob(self.reservar(), "RENTA")
        with self.assertRaises(ReglaNegocioError):
            cobranza.registrar_solicitud(renta.pk, D(1000), self.hoy, self.admin)

    def test_cp07_cp08_solicitud_no_liquida_y_rechazo_conserva_motivo(self):
        renta = self.ob(self.reservar(), "RENTA")
        sol = self.solicitud(renta)
        renta.refresh_from_db()
        self.assertEqual((renta.estado, sol.referencia), ("pendiente", "20261116-CASA01-RENTA-001"))
        with self.assertRaises(ReglaNegocioError):
            self.solicitud(renta)
        with self.assertRaises(ReglaNegocioError):
            cobranza.rechazar_solicitud(sol.pk, " ", self.admin)
        cobranza.rechazar_solicitud(sol.pk, "No aparece el abono", self.admin)
        sol.refresh_from_db()
        self.assertEqual((sol.estado, sol.motivo_rechazo), ("rechazada", "No aparece el abono"))
        self.assertTrue(self.solicitud(renta).referencia.endswith("-002"))

    def test_cp09_una_sola_confirmacion(self):
        sol = self.pagar(self.ob(self.reservar(), "RENTA"))
        with self.assertRaises(ReglaNegocioError):
            cobranza.confirmar_pago(sol.pk, self.hoy, self.admin)
        self.assertEqual(Pago.objects.count(), 1)

    def test_fecha_efectiva_no_puede_ser_futura(self):
        sol = self.solicitud(self.ob(self.reservar(), "RENTA"))
        with self.assertRaises(ReglaNegocioError):
            cobranza.confirmar_pago(sol.pk, date(2026, 11, 20), self.admin)

    def test_cp10_anular_conserva_original_y_permite_corregir(self):
        renta = self.ob(self.reservar(), "RENTA")
        sol = self.pagar(renta)
        cobranza.anular_pago(sol.pago.pk, "Fecha equivocada", self.admin)
        renta.refresh_from_db()
        self.assertEqual(renta.estado, "pendiente")
        self.assertEqual(Pago.objects.get().estado, "anulado")
        self.assertTrue(Auditoria.objects.filter(accion="PAGO_ANULADO", motivo="Fecha equivocada").exists())
        self.pagar(renta)
        self.assertEqual(Pago.objects.count(), 2)


class MultasTest(Escenario):
    def test_pa11_a_pa13_dias_unicos(self):
        uno, tres, cuatro, seis = (date(2026, 12, d) for d in (1, 3, 4, 6))
        self.assertEqual(len(dias_de_atraso([(uno, tres, None)], seis)), 2)
        self.assertEqual(len(dias_de_atraso([(uno, tres, None)] * 4, seis)), 2)
        self.assertEqual(len(dias_de_atraso([(uno, cuatro, None), (uno, seis, None)], seis)), 5)
        self.assertEqual(len(dias_de_atraso([(uno, uno, None)], seis)), 0)

    def test_multa_se_acumula_se_cobra_y_se_recalcula(self):
        oc = self.activa()
        self.fijar_hoy(date(2026, 12, 3))
        cobranza.generar_obligaciones()
        cobranza.recalcular_multas(self.inquilino)
        self.assertEqual((self.total_multas(), cobranza.multa_en_curso(oc)), (D(100), D(100)))
        pagos = [self.pagar(self.ob(oc, c, date(2026, 12, 1))) for c in ("RENTA", "AGUA", "LUZ", "INTERNET")]
        cargo = self.ob(oc, "MULTA")
        self.assertEqual((cargo.importe, cobranza.multa_en_curso(oc)), (D(100), D(0)))
        # Corregir las fechas a "pagado a tiempo" elimina la multa.
        for sol in pagos:
            cobranza.anular_pago(sol.pago.pk, "Fecha real: día 1", self.admin)
            self.pagar(sol.obligacion, date(2026, 12, 1))
        self.assertEqual(self.total_multas(), D(0))
        self.assertFalse(oc.obligaciones.filter(concepto="MULTA", estado="pendiente").exists())

    def test_el_cargo_de_multa_se_paga_con_referencia(self):
        oc = self.activa()
        self.fijar_hoy(date(2026, 12, 3))
        cobranza.generar_obligaciones()
        for c in ("RENTA", "AGUA", "LUZ", "INTERNET"):
            self.pagar(self.ob(oc, c, date(2026, 12, 1)))
        sol = self.pagar(self.ob(oc, "MULTA"))
        self.assertIn("-MULTA-001", sol.referencia)
        self.assertEqual((self.total_multas(), cobranza.multa_en_curso(oc)), (D(100), D(0)))
