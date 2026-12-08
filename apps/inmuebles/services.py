from django.db import transaction

from apps.auditoria.services import auditar
from apps.cuentas.models import Usuario
from apps.cuentas.services import generar_password_temporal


def _foto(obj, campos):
    return {c: str(getattr(obj, c)) for c in campos}


@transaction.atomic
def guardar_unidad(form, admin):
    nueva = form.instance.pk is None
    antes = None
    if not nueva:
        original = type(form.instance).objects.select_for_update().get(pk=form.instance.pk)
        antes = _foto(original, form.Meta.fields)
    unidad = form.save()
    auditar(admin, "UNIDAD_CREADA" if nueva else "UNIDAD_MODIFICADA", unidad, antes, _foto(unidad, form.Meta.fields))
    return unidad


@transaction.atomic
def crear_inquilino(form, admin):
    temporal = generar_password_temporal()
    correo = form.cleaned_data["correo_contacto"]
    usuario = Usuario.objects.create_user(correo, temporal, debe_cambiar_password=True)
    inquilino = form.save(commit=False)
    inquilino.usuario = usuario
    inquilino.save()
    auditar(admin, "INQUILINO_CREADO", inquilino, despues=_foto(inquilino, form.Meta.fields))
    return inquilino, temporal


@transaction.atomic
def actualizar_inquilino(form, admin):
    original = type(form.instance).objects.select_for_update().get(pk=form.instance.pk)
    antes = _foto(original, form.Meta.fields)
    inquilino = form.save()
    auditar(admin, "INQUILINO_MODIFICADO", inquilino, antes, _foto(inquilino, form.Meta.fields))
    return inquilino
