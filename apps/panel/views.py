from datetime import timedelta

from django.db.models import Count
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.cobranza.models import Obligacion, SolicitudPago
from apps.comun import hoy
from apps.cuentas.permissions import AdminRequeridoMixin, InquilinoRequeridoMixin
from apps.inmuebles.models import EstadoUnidad, Unidad
from apps.mantenimiento.models import ABIERTOS, Reporte
from apps.ocupaciones.models import Ocupacion


class InicioView(View):
    def get(self, request):
        if not request.user.is_authenticated:
            return redirect("cuentas:entrar")
        return redirect("panel:panel" if request.user.es_admin else "panel:mi_arrendamiento")


class PanelView(AdminRequeridoMixin, View):
    def get(self, request):
        conteos = dict(Unidad.objects.values_list("estado").annotate(n=Count("id")))
        indicadores = [(e.value, e.label, conteos.get(e.value, 0)) for e in EstadoUnidad]
        vencidas = Obligacion.objects.filter(estado="pendiente", fecha_vencimiento__lt=hoy())
        alertas = [
            ("Obligaciones vencidas", vencidas.count(), reverse("cobranza:vencidas")),
            ("Solicitudes en revisión", SolicitudPago.objects.filter(estado="en_revision").count(), reverse("cobranza:solicitudes")),
            ("Reportes abiertos", Reporte.objects.filter(estado__in=ABIERTOS).count(), reverse("mantenimiento:lista") + "?abiertos=1"),
        ]
        reservas = Ocupacion.objects.filter(estado="reservada", creada__lt=timezone.now() - timedelta(days=7)).select_related("unidad", "inquilino")
        por_revisar = SolicitudPago.objects.filter(estado="en_revision").select_related(
            "obligacion__ocupacion__unidad", "obligacion__ocupacion__inquilino")[:5]
        return render(request, "panel/panel.html", {"indicadores": indicadores, "alertas": alertas, "reservas": reservas,
                                                    "por_revisar": por_revisar})


class MiArrendamientoView(InquilinoRequeridoMixin, View):
    def get(self, request):
        # Siempre desde request.user: no se acepta ningun identificador del cliente.
        inquilino = getattr(request.user, "inquilino", None)
        ocupaciones = inquilino.ocupaciones.select_related("unidad") if inquilino else []
        return render(request, "panel/mi_arrendamiento.html", {"inquilino": inquilino, "ocupaciones": ocupaciones})
