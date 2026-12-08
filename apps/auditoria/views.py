from django import forms
from django.db.models import Q
from django.views.generic import ListView

from apps.cobranza.models import Obligacion, SolicitudPago
from apps.cuentas.permissions import AdminRequeridoMixin
from apps.inmuebles.models import Inquilino, Unidad
from apps.mantenimiento.models import Reporte
from apps.ocupaciones.forms import Fecha

from .models import Auditoria


class FiltroForm(forms.Form):
    inquilino = forms.ModelChoiceField(Inquilino.objects.all(), required=False, empty_label="Todos los inquilinos")
    unidad = forms.ModelChoiceField(Unidad.objects.all(), required=False, empty_label="Todas las unidades")
    desde = forms.DateField(required=False, widget=Fecha)
    hasta = forms.DateField(required=False, widget=Fecha)


def _de_ocupaciones(ocupaciones):
    """La auditoría guarda (entidad, registro_id): se reúnen los registros que cuelgan de esas ocupaciones."""
    ids = list(ocupaciones.values_list("pk", flat=True))
    return (Q(entidad="ocupacion", registro_id__in=ids)
            | Q(entidad="obligacion", registro_id__in=Obligacion.objects.filter(ocupacion__in=ids).values("pk"))
            | Q(entidad="solicitud_pago", registro_id__in=SolicitudPago.objects.filter(obligacion__ocupacion__in=ids).values("pk"))
            | Q(entidad="reporte_mantenimiento", registro_id__in=Reporte.objects.filter(ocupacion__in=ids).values("pk")))


class AuditoriaListView(AdminRequeridoMixin, ListView):
    """RF-21: consulta por inquilino, unidad y fechas. Solo lectura (RNF-15)."""

    template_name = "auditoria/lista.html"
    paginate_by = 25

    def get_queryset(self):
        self.form = FiltroForm(self.request.GET or None)
        movimientos = Auditoria.objects.select_related("usuario")
        if not self.form.is_valid():
            return movimientos
        d = self.form.cleaned_data
        if inquilino := d["inquilino"]:
            movimientos = movimientos.filter(_de_ocupaciones(inquilino.ocupaciones) | Q(entidad="inquilino", registro_id=inquilino.pk)
                                             | Q(entidad="usuario", registro_id=inquilino.usuario_id))
        if unidad := d["unidad"]:
            movimientos = movimientos.filter(_de_ocupaciones(unidad.ocupaciones) | Q(entidad="unidad", registro_id=unidad.pk))
        if d["desde"]:
            movimientos = movimientos.filter(fecha_hora__date__gte=d["desde"])
        if d["hasta"]:
            movimientos = movimientos.filter(fecha_hora__date__lte=d["hasta"])
        return movimientos

    def get_context_data(self, **kwargs):
        return super().get_context_data(form=self.form, **kwargs)
