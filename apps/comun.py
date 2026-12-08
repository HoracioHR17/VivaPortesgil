from django.contrib import messages
from django.db import IntegrityError
from django.utils import timezone


class ReglaNegocioError(Exception):
    pass


def hoy():
    """Fecha en la zona horaria de operacion, nunca la del servidor."""
    return timezone.localdate()


def ejecutar(request, exito, funcion, *args, **kwargs):
    """Corre un servicio y traduce sus errores a mensajes. Devuelve True si se aplico."""
    try:
        funcion(*args, **kwargs)
    except ReglaNegocioError as error:
        messages.error(request, str(error))
        return False
    except IntegrityError:
        messages.error(request, "La operación choca con otro registro. Actualice la página e intente de nuevo.")
        return False
    messages.success(request, exito)
    return True
