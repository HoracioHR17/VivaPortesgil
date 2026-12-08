from decimal import Decimal

from django import forms
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import ListView

from apps.auditoria.services import auditar
from apps.cuentas.permissions import AdminRequeridoMixin, solo_admin
from apps.cuentas.services import cambiar_estado_cuenta, emitir_password_temporal

from . import services
from .forms import InquilinoForm, NuevoInquilinoForm, UnidadForm
from .models import EstadoUnidad, Inquilino, TarifaServicio, TipoUnidad, Unidad


class UnidadListView(AdminRequeridoMixin, ListView):
    template_name = "inmuebles/unidades.html"

    def get_queryset(self):
        unidades = Unidad.objects.all()
        for campo in ("tipo", "estado"):
            if valor := self.request.GET.get(campo):
                unidades = unidades.filter(**{campo: valor})
        return unidades

    def get_context_data(self, **kwargs):
        return super().get_context_data(tipos=TipoUnidad.choices, estados=EstadoUnidad.choices, **kwargs)


class UnidadFormView(AdminRequeridoMixin, View):
    def _form(self, pk, data=None):
        unidad = get_object_or_404(Unidad, pk=pk) if pk else None
        return UnidadForm(data, instance=unidad)

    def get(self, request, pk=None):
        return self._render(request, self._form(pk), pk)

    def post(self, request, pk=None):
        form = self._form(pk, request.POST)
        if form.is_valid():
            try:
                services.guardar_unidad(form, request.user)
            except IntegrityError:
                form.add_error("clave", "Ya existe una unidad con esa clave.")
            else:
                messages.success(request, "Unidad guardada.")
                return redirect("inmuebles:unidades")
        return self._render(request, form, pk)

    def _render(self, request, form, pk):
        # El historial de ocupaciones se conserva y se consulta desde la unidad (RN-18).
        ocupaciones = form.instance.ocupaciones.select_related("inquilino") if pk else None
        return render(request, "inmuebles/unidad.html", {"form": form, "unidad": form.instance if pk else None,
                                                          "ocupaciones": ocupaciones})


class InquilinoListView(AdminRequeridoMixin, ListView):
    template_name = "inmuebles/inquilinos.html"
    queryset = Inquilino.objects.select_related("usuario")


class InquilinoNuevoView(AdminRequeridoMixin, View):
    def get(self, request):
        return self._render(request, NuevoInquilinoForm())

    def post(self, request):
        form = NuevoInquilinoForm(request.POST)
        if form.is_valid():
            try:
                inquilino, temporal = services.crear_inquilino(form, request.user)
            except IntegrityError:
                form.add_error("correo_contacto", "Ya existe una cuenta con ese correo.")
            else:
                # Se muestra una sola vez; no se guarda en sesion ni en la URL.
                return render(request, "inmuebles/temporal.html", {"inquilino": inquilino, "temporal": temporal})
        return self._render(request, form)

    def _render(self, request, form):
        return render(request, "formulario.html", {"form": form, "titulo": "Nuevo inquilino", "volver": "inmuebles:inquilinos"})


class InquilinoDetalleView(AdminRequeridoMixin, View):
    def get(self, request, pk):
        inquilino = get_object_or_404(Inquilino.objects.select_related("usuario"), pk=pk)
        return self._render(request, inquilino, InquilinoForm(instance=inquilino))

    def post(self, request, pk):
        inquilino = get_object_or_404(Inquilino.objects.select_related("usuario"), pk=pk)
        form = InquilinoForm(request.POST, instance=inquilino)
        if form.is_valid():
            services.actualizar_inquilino(form, request.user)
            messages.success(request, "Datos actualizados.")
            return redirect("inmuebles:inquilino", pk=pk)
        return self._render(request, inquilino, form)

    def _render(self, request, inquilino, form):
        return render(request, "inmuebles/inquilino.html", {"inquilino": inquilino, "form": form})


class PasswordTemporalView(AdminRequeridoMixin, View):
    def post(self, request, pk):
        inquilino = get_object_or_404(Inquilino.objects.select_related("usuario"), pk=pk)
        if request.POST.get("identidad_verificada") != "si":
            messages.error(request, "Confirme que verificó la identidad por teléfono.")
            return redirect("inmuebles:inquilino", pk=pk)
        temporal = emitir_password_temporal(inquilino.usuario, request.user)
        return render(request, "inmuebles/temporal.html", {"inquilino": inquilino, "temporal": temporal})


class EstadoCuentaView(AdminRequeridoMixin, View):
    def post(self, request, pk):
        inquilino = get_object_or_404(Inquilino.objects.select_related("usuario"), pk=pk)
        activar = request.POST.get("activo") == "si"
        cambiar_estado_cuenta(inquilino.usuario, activar, request.user)
        messages.success(request, "Cuenta activada." if activar else "Cuenta desactivada.")
        return redirect("inmuebles:inquilino", pk=pk)


@solo_admin
def tarifas(request):
    """Los cambios aplican a ocupaciones nuevas; las vigentes conservan lo acordado."""
    actuales = list(TarifaServicio.objects.order_by("concepto"))
    if request.method == "POST":
        campo = forms.DecimalField(min_value=Decimal("0.01"), max_digits=12, decimal_places=2)
        try:
            nuevos = {t.pk: campo.clean(request.POST.get(t.concepto)) for t in actuales}
        except forms.ValidationError:
            messages.error(request, "Capture importes mayores que cero.")
        else:
            with transaction.atomic():
                for t in actuales:
                    if t.importe != nuevos[t.pk]:
                        antes, t.importe = str(t.importe), nuevos[t.pk]
                        t.save(update_fields=["importe"])
                        auditar(request.user, "TARIFA_MODIFICADA", t, {"importe": antes}, {"importe": str(t.importe)})
            messages.success(request, "Tarifas actualizadas.")
        return redirect("inmuebles:tarifas")
    return render(request, "inmuebles/tarifas.html", {"tarifas": actuales})
