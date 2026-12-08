from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from apps.comun import ejecutar
from apps.cuentas.permissions import solo_admin, solo_inquilino

from . import services
from .forms import ReporteForm, SeguimientoForm
from .models import ABIERTOS, Reporte


@solo_admin
def lista(request):
    reportes = Reporte.objects.select_related("ocupacion__unidad", "ocupacion__inquilino")
    if request.GET.get("abiertos"):
        reportes = reportes.filter(estado__in=ABIERTOS)
    return render(request, "mantenimiento/lista.html", {"reportes": reportes})


@solo_admin
def detalle(request, pk):
    reporte = get_object_or_404(Reporte.objects.select_related("ocupacion__unidad", "ocupacion__inquilino"), pk=pk)
    form = SeguimientoForm(reporte, request.POST or None)
    if form.is_valid() and ejecutar(request, "Reporte actualizado.", services.actualizar, pk, request.user, **form.cleaned_data):
        return redirect("mantenimiento:detalle", pk=pk)
    return render(request, "mantenimiento/detalle.html", {"r": reporte, "form": form})


@solo_inquilino
def mios(request):
    reportes = Reporte.objects.filter(ocupacion__inquilino__usuario=request.user).prefetch_related("seguimientos")
    return render(request, "mantenimiento/mios.html", {"reportes": reportes, "puede": services.ocupacion_para_reportar(request.user)})


@solo_inquilino
def nuevo(request):
    ocupacion = services.ocupacion_para_reportar(request.user)
    if not ocupacion:
        messages.error(request, "No tiene una ocupación activa para reportar.")
        return redirect("mantenimiento:mios")
    form = ReporteForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        reporte = form.save(commit=False)
        reporte.ocupacion = ocupacion  # nunca viene del cliente
        reporte.save()
        messages.success(request, "Reporte enviado.")
        return redirect("mantenimiento:mios")
    return render(request, "mantenimiento/nuevo.html", {"form": form})


@login_required
def evidencia(request, pk):
    reportes = Reporte.objects.all()
    if not request.user.es_admin:
        reportes = reportes.filter(ocupacion__inquilino__usuario=request.user)
    reporte = get_object_or_404(reportes, pk=pk)
    if not reporte.evidencia:
        raise Http404
    return FileResponse(reporte.evidencia.open("rb"))
