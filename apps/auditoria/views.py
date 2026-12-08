from django.views.generic import ListView

from apps.cuentas.permissions import AdminRequeridoMixin

from .models import Auditoria


class AuditoriaListView(AdminRequeridoMixin, ListView):
    template_name = "auditoria/lista.html"
    paginate_by = 25
    queryset = Auditoria.objects.select_related("usuario")
