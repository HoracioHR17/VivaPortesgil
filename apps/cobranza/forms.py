from django import forms

from apps.ocupaciones.forms import Fecha


class SolicitudForm(forms.Form):
    importe = forms.DecimalField(label="Importe pagado (MXN)", max_digits=12, decimal_places=2)
    fecha_declarada = forms.DateField(label="Fecha en que pagó", widget=Fecha)
    observaciones = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))


class ConfirmarForm(forms.Form):
    fecha_efectiva = forms.DateField(label="Fecha efectiva según el comprobante", widget=Fecha)
