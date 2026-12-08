from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.views import View

from .forms import EntrarForm
from .services import CuentaBloqueada, autenticar


class EntrarView(View):
    def get(self, request):
        if request.user.is_authenticated:
            return redirect("panel:inicio")
        return render(request, "cuentas/entrar.html", {"form": EntrarForm()})

    def post(self, request):
        form = EntrarForm(request.POST)
        if form.is_valid():
            try:
                usuario = autenticar(**form.cleaned_data)
            except CuentaBloqueada:
                form.add_error(None, "Cuenta bloqueada temporalmente.")
            else:
                if usuario:
                    login(request, usuario)
                    return redirect("panel:inicio")
                form.add_error(None, "Correo o contraseña incorrectos.")
        return render(request, "cuentas/entrar.html", {"form": form})


class SalirView(View):
    def post(self, request):
        logout(request)
        return redirect("cuentas:entrar")


class CambiarPasswordView(LoginRequiredMixin, View):
    def get(self, request):
        return self._render(request, PasswordChangeForm(request.user))

    def post(self, request):
        form = PasswordChangeForm(request.user, request.POST)
        if not form.is_valid():
            return self._render(request, form)
        if form.cleaned_data["new_password1"] == form.cleaned_data["old_password"]:
            form.add_error("new_password1", "La nueva contraseña debe ser distinta de la actual.")
            return self._render(request, form)
        usuario = form.save()
        usuario.debe_cambiar_password = False
        usuario.save(update_fields=["debe_cambiar_password"])
        update_session_auth_hash(request, usuario)
        messages.success(request, "Contraseña actualizada.")
        return redirect("panel:inicio")

    def _render(self, request, form):
        return render(request, "cuentas/cambiar_password.html", {"form": form})
