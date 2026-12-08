from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

from .models import Rol


class RolRequeridoMixin(LoginRequiredMixin):
    rol = None

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.rol != self.rol:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class AdminRequeridoMixin(RolRequeridoMixin):
    rol = Rol.ADMINISTRADOR


class InquilinoRequeridoMixin(RolRequeridoMixin):
    rol = Rol.INQUILINO


def _por_rol(rol):
    def decorador(vista):
        @wraps(vista)
        @login_required
        def envoltura(request, *args, **kwargs):
            if request.user.rol != rol:
                raise PermissionDenied
            return vista(request, *args, **kwargs)

        return envoltura

    return decorador


solo_admin = _por_rol(Rol.ADMINISTRADOR)
solo_inquilino = _por_rol(Rol.INQUILINO)
