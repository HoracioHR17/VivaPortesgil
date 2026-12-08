from django import forms
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from apps.cobranza.services import recalcular_multas
from apps.comun import ejecutar
from apps.cuentas.permissions import solo_admin
from apps.ocupaciones.models import Ocupacion

from . import services


@solo_admin
def baja(request, ocupacion_id):
    oc = get_object_or_404(Ocupacion.objects.select_related("unidad", "inquilino"), pk=ocupacion_id)
    if request.method == "POST":
        _accion(request, oc)
        return redirect("bajas:baja", ocupacion_id=oc.pk)
    deposito = getattr(oc, "deposito", None)
    pendientes = oc.obligaciones.filter(estado="pendiente").exclude(concepto="DEPOSITO")
    return render(request, "bajas/baja.html", {
        "oc": oc, "baja": getattr(oc, "baja", None), "deposito": deposito, "pendientes": pendientes,
        "total": sum(o.saldo for o in pendientes), "movimientos": deposito.movimientos.all() if deposito else [],
    })


def _accion(request, oc):
    datos, accion = request.POST, request.POST.get("accion")
    try:
        if accion == "iniciar":
            cita = forms.DateTimeField().clean(datos.get("fecha_cita"))
            ejecutar(request, "Baja iniciada.", services.iniciar, oc.pk, cita, request.user)
        elif accion == "inspeccion":
            ejecutar(request, "Inspección registrada.", services.registrar_inspeccion, oc.pk, datos.get("resultado", ""), request.user)
        elif accion == "dano":
            importe = forms.DecimalField(max_digits=12, decimal_places=2).clean(datos.get("importe"))
            ejecutar(request, "Daño registrado.", services.registrar_dano, oc.pk, importe, datos.get("justificacion", ""), request.user)
        elif accion == "aplicar":
            importe = forms.DecimalField(max_digits=12, decimal_places=2).clean(datos.get("importe"))
            obligacion = forms.IntegerField().clean(datos.get("obligacion"))
            ejecutar(request, "Depósito aplicado.", services.aplicar_deposito, oc.pk, obligacion, importe, datos.get("motivo", ""), request.user)
        elif accion == "completar":
            recalcular_multas(oc.inquilino)  # que el adeudo mostrado este al dia aunque el cierre se rechace
            ejecutar(request, "Baja completada.", services.completar, oc.pk, datos.get("entrega") == "si",
                     datos.get("estado_unidad"), request.user)
    except forms.ValidationError:
        messages.error(request, "Revise los datos capturados.")
