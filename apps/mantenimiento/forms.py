import uuid

from django import forms

from .models import TRANSICIONES, EstadoReporte, Reporte

MAXIMO = 5 * 1024 * 1024
FIRMAS = {b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png"}


class ReporteForm(forms.ModelForm):
    evidencia = forms.FileField(label="Fotografía (JPG o PNG, máximo 5 MB)", required=False)

    class Meta:
        model = Reporte
        fields = ["descripcion", "ubicacion", "prioridad", "evidencia"]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 4})}

    def clean_evidencia(self):
        archivo = self.cleaned_data.get("evidencia")
        if not archivo:
            return archivo
        if archivo.size > MAXIMO:
            raise forms.ValidationError("La imagen supera 5 MB.")
        inicio = archivo.read(8)
        archivo.seek(0)
        extension = next((e for firma, e in FIRMAS.items() if inicio.startswith(firma)), None)
        if not extension:
            raise forms.ValidationError("Solo se aceptan imágenes JPG o PNG.")
        archivo.name = f"{uuid.uuid4().hex}.{extension}"
        return archivo


class SeguimientoForm(forms.Form):
    estado = forms.ChoiceField(label="Nuevo estado")
    responsabilidad = forms.ChoiceField(choices=Reporte._meta.get_field("responsabilidad").choices)
    justificacion = forms.CharField(label="Justificación de la responsabilidad", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    costo_estimado = forms.DecimalField(label="Costo estimado", required=False, min_value=0, max_digits=12, decimal_places=2)
    nota = forms.CharField(label="Acciones, solución o motivo de cancelación", required=False, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, reporte, *args, **kwargs):
        kwargs.setdefault("initial", {"responsabilidad": reporte.responsabilidad, "justificacion": reporte.justificacion,
                                      "costo_estimado": reporte.costo_estimado})
        super().__init__(*args, **kwargs)
        self.fields["estado"].choices = [(e, EstadoReporte(e).label) for e in TRANSICIONES[reporte.estado]]
