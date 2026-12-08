from django import forms

from apps.cuentas.models import Usuario

from .models import ESTADOS_MANUALES, EstadoUnidad, Inquilino, Unidad


class UnidadForm(forms.ModelForm):
    class Meta:
        model = Unidad
        fields = ["clave", "tipo", "renta_mensual", "estado", "descripcion", "observaciones"]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 2}), "observaciones": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        actual = self.instance.estado if self.instance.pk else None
        permitidos = ESTADOS_MANUALES if actual in (None, *ESTADOS_MANUALES) else [actual]
        self.fields["estado"].choices = [(e, EstadoUnidad(e).label) for e in permitidos]

    def clean_clave(self):
        clave = self.cleaned_data["clave"].strip().upper()
        if Unidad.objects.filter(clave=clave).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe una unidad con esa clave.")
        if not clave.isalnum():
            raise forms.ValidationError("Use solo letras y números, sin espacios ni guiones.")
        return clave

    def clean_renta_mensual(self):
        renta = self.cleaned_data["renta_mensual"]
        if renta <= 0:
            raise forms.ValidationError("La renta debe ser mayor que cero.")
        return renta


class InquilinoForm(forms.ModelForm):
    class Meta:
        model = Inquilino
        fields = ["nombre_completo", "telefono", "correo_contacto"]


class NuevoInquilinoForm(InquilinoForm):
    def clean_correo_contacto(self):
        correo = self.cleaned_data["correo_contacto"].strip().lower()
        if Usuario.objects.filter(correo__iexact=correo).exists():
            raise forms.ValidationError("Ya existe una cuenta con ese correo.")
        return correo
