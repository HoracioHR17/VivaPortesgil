from .models import Auditoria

PROHIBIDOS = ("password", "contrasena", "contraseña")


def _limpiar(datos):
    if datos is None:
        return None
    return {k: v for k, v in datos.items() if not any(p in k.lower() for p in PROHIBIDOS)}


def auditar(usuario, accion, registro, antes=None, despues=None, motivo=""):
    """Debe llamarse dentro de la misma transaccion que la operacion auditada."""
    return Auditoria.objects.create(
        usuario=usuario,
        accion=accion,
        entidad=registro._meta.db_table,
        registro_id=registro.pk,
        datos_anteriores=_limpiar(antes),
        datos_nuevos=_limpiar(despues),
        motivo=motivo,
    )
