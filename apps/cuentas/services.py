import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone

from apps.auditoria.services import auditar

from .models import Usuario

ALFABETO_TEMPORAL = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"


class CuentaBloqueada(Exception):
    pass


def generar_password_temporal():
    return "".join(secrets.choice(ALFABETO_TEMPORAL) for _ in range(12))


@transaction.atomic
def autenticar(correo, password):
    """Devuelve el usuario o None. Lanza CuentaBloqueada. No revela cual dato fallo."""
    usuario = Usuario.objects.select_for_update().filter(correo__iexact=correo.strip()).first()
    if usuario is None:
        make_password(password)  # iguala el tiempo de respuesta
        return None

    ahora = timezone.now()
    if usuario.bloqueado_hasta and usuario.bloqueado_hasta > ahora:
        raise CuentaBloqueada

    if usuario.check_password(password) and usuario.activo:
        usuario.intentos_fallidos = 0
        usuario.bloqueado_hasta = None
        usuario.save(update_fields=["intentos_fallidos", "bloqueado_hasta"])
        return usuario

    usuario.intentos_fallidos += 1
    if usuario.intentos_fallidos >= settings.LOGIN_MAX_INTENTOS:
        usuario.bloqueado_hasta = ahora + timedelta(minutes=settings.LOGIN_MINUTOS_BLOQUEO)
        usuario.intentos_fallidos = 0
    usuario.save(update_fields=["intentos_fallidos", "bloqueado_hasta"])
    return None


@transaction.atomic
def emitir_password_temporal(usuario, admin):
    temporal = generar_password_temporal()
    usuario.set_password(temporal)  # cambiar el hash invalida las sesiones abiertas
    usuario.debe_cambiar_password = True
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    usuario.save()
    auditar(admin, "PASSWORD_TEMPORAL_EMITIDA", usuario)
    return temporal


@transaction.atomic
def cambiar_estado_cuenta(usuario, activo, admin):
    antes = {"activo": usuario.activo}
    usuario.activo = activo
    usuario.save(update_fields=["activo"])
    auditar(admin, "CUENTA_ACTIVADA" if activo else "CUENTA_DESACTIVADA", usuario, antes, {"activo": activo})
