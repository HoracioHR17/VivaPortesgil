from decimal import Decimal

from django.contrib import messages
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps import comun
from apps.cobranza.models import Concepto
from apps.comun import ReglaNegocioError, ejecutar
from apps.cuentas.permissions import solo_admin
from apps.inmuebles.models import Inquilino

from . import services
from .calculos import desglose_ingreso
from .forms import ExistenteForm, ReservaForm
from .models import Ocupacion


@solo_admin
def lista(request):
    ocupaciones = Ocupacion.objects.select_related("unidad", "inquilino")
    if estado := request.GET.get("estado"):
        ocupaciones = ocupaciones.filter(estado=estado)
    return render(request, "ocupaciones/lista.html", {"ocupaciones": ocupaciones})


def _alta(request, inquilino, form, titulo, accion, desglose=None):
    if form.is_valid() and request.method == "POST" and request.POST.get("paso") == "guardar":
        try:
            oc = accion(form.cleaned_data)
        except ReglaNegocioError as error:
            form.add_error(None, str(error))
        except IntegrityError:
            form.add_error(None, "La unidad no está disponible.")
        else:
            messages.success(request, "Ocupación registrada.")
            return redirect("cobranza:cuenta", pk=oc.pk)
    return render(request, "ocupaciones/alta.html", {"inquilino": inquilino, "form": form, "titulo": titulo, "desglose": desglose})


@solo_admin
def nueva(request, inquilino_id):
    inquilino = get_object_or_404(Inquilino, pk=inquilino_id)
    form = ReservaForm(request.POST or None)
    desglose = None
    if form.is_valid():
        d = form.cleaned_data
        filas = desglose_ingreso(d["unidad"].renta_mensual, services.tarifas_vigentes(), d["fecha_ingreso"])
        desglose = {"filas": [(Concepto(c).label, i) for c, i in filas], "total": sum((i for _, i in filas), Decimal(0))}
    return _alta(request, inquilino, form, "Nueva ocupación",
                 lambda d: services.reservar(inquilino.pk, d["unidad"].pk, d["fecha_ingreso"], request.user), desglose or {"filas": []})


@solo_admin
def existente(request, inquilino_id):
    inquilino = get_object_or_404(Inquilino, pk=inquilino_id)
    form = ExistenteForm(request.POST or None, initial={"inicio_control": comun.hoy().replace(day=1)})
    return _alta(request, inquilino, form, "Incorporar arrendamiento existente", lambda d: services.incorporar_existente(
        inquilino.pk, d["unidad"].pk, d["fecha_ingreso"], d["inicio_control"], d["deposito_entregado"], request.user))


@solo_admin
@require_POST
def activar(request, pk):
    ejecutar(request, "Ocupación activada.", services.activar, pk, request.user)
    return redirect("cobranza:cuenta", pk=pk)


@solo_admin
@require_POST
def cancelar(request, pk):
    ejecutar(request, "Alta cancelada; la unidad quedó disponible.", services.cancelar, pk, request.POST.get("motivo", ""), request.user)
    return redirect("cobranza:cuenta", pk=pk)
