from django.shortcuts import redirect
from django.urls import reverse
from django.utils.cache import add_never_cache_headers


class CambioObligatorioMiddleware:
    """Fuerza el cambio de contraseña temporal y evita cachear paginas con sesion."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = request.user
        if usuario.is_authenticated and usuario.debe_cambiar_password:
            permitidas = {reverse("cuentas:cambiar_password"), reverse("cuentas:salir")}
            if request.path not in permitidas and not request.path.startswith("/static/"):
                return redirect("cuentas:cambiar_password")
        response = self.get_response(request)
        if usuario.is_authenticated:
            add_never_cache_headers(response)
        return response
