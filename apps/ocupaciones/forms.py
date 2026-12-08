from datetime import timedelta

from django import forms

from apps import comun
from apps.inmuebles.models import EstadoUnidad, Unidad


class Fecha(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class ReservaForm(forms.Form):
    unidad = forms.ModelChoiceField(label="Unidad disponible", queryset=Unidad.objects.filter(estado=EstadoUnidad.DISPONIBLE))
    fecha_ingreso = forms.DateField(label="Fecha de ingreso", widget=Fecha)

    def clean_fecha_ingreso(self):
        fecha = self.cleaned_data["fecha_ingreso"]
        if fecha < comun.hoy() - timedelta(days=31) or fecha > comun.hoy() + timedelta(days=62):
            raise forms.ValidationError("Fecha fuera de rango. Para inquilinos actuales use «Incorporar arrendamiento existente».")
        return fecha


class ExistenteForm(forms.Form):
    unidad = forms.ModelChoiceField(label="Unidad que ocupa", queryset=Unidad.objects.filter(estado=EstadoUnidad.DISPONIBLE))
    fecha_ingreso = forms.DateField(label="Fecha en que ingresó", widget=Fecha)
    inicio_control = forms.DateField(label="Inicio del control en el sistema (día 1)", widget=Fecha)
    deposito_entregado = forms.DecimalField(label="Depósito ya entregado (MXN)", min_value=0, max_digits=12, decimal_places=2)
