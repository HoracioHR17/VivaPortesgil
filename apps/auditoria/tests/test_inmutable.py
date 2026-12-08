from django.db import DatabaseError, connection, transaction
from django.test import TestCase

from apps.auditoria.models import Auditoria, SoloInsercionError
from apps.auditoria.services import auditar
from apps.cuentas.models import Usuario


class AuditoriaTest(TestCase):
    def setUp(self):
        admin = Usuario.objects.create_superuser("admin@ejemplo.com", "x")
        self.registro = auditar(admin, "PRUEBA", admin, despues={"password": "secreto", "activo": True})

    def test_no_guarda_contrasenas(self):
        self.assertEqual(self.registro.datos_nuevos, {"activo": True})

    def test_orm_no_permite_editar_ni_borrar(self):
        for operacion in (self.registro.save, self.registro.delete,
                          lambda: Auditoria.objects.update(accion="X"), Auditoria.objects.all().delete):
            with self.assertRaises(SoloInsercionError):
                operacion()

    def test_pc12_sql_directo_tampoco(self):
        for sql in ("UPDATE auditoria SET accion = 'X'", "DELETE FROM auditoria"):
            with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(sql)
