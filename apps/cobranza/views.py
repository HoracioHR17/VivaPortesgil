from django.conf import settings
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps import comun
from apps.comun import ReglaNegocioError, ejecutar
from apps.cuentas.permissions import solo_admin, solo_inquilino
from apps.ocupaciones.models import Ocupacion

from . import services
from .forms import ConfirmarForm, SolicitudForm
from .models import EstadoSolicitud, Obligacion, Pago, SolicitudPago


def _cuenta(request, oc, plantilla):
    obligaciones = list(oc.obligaciones.exclude(estado="cancelada").prefetch_related("solicitudes", "pagos"))
    hoy = comun.hoy()
    for o in obligaciones:
        o.en_revision = any(s.estado == EstadoSolicitud.EN_REVISION for s in o.solicitudes.all())
        o.vencida = o.estado == "pendiente" and o.fecha_vencimiento < hoy
        o.etiqueta = "Pagada" if o.estado == "pagada" else "En revisión" if o.en_revision else "Vencida" if o.vencida else "Pendiente"
        o.pago_vigente = next((p for p in o.pagos.all() if p.estado == "vigente"), None)
    ordinarias = [o for o in obligaciones if o.concepto != "DEPOSITO"]
    multa = services.multa_en_curso(oc)
    contexto = {
        "oc": oc, "obligaciones": obligaciones, "deposito": getattr(oc, "deposito", None), "multa_en_curso": multa,
        "multa_diaria": settings.MULTA_DIARIA,
        "saldo": sum((o.saldo for o in ordinarias), multa),
        "pagos": Pago.objects.filter(obligacion__ocupacion=oc).select_related("obligacion", "solicitud"),
        "reportes": oc.reportes.all(), "baja": getattr(oc, "baja", None),
    }
    return render(request, plantilla, contexto)


@solo_admin
def cuenta(request, pk):
    oc = get_object_or_404(Ocupacion.objects.select_related("unidad", "inquilino"), pk=pk)
    return _cuenta(request, oc, "cobranza/cuenta.html")


def _propias(request):
    return Ocupacion.objects.select_related("unidad", "inquilino").filter(inquilino__usuario=request.user)


@solo_inquilino
def mi_cuenta(request, pk=None):
    if pk:
        oc = get_object_or_404(_propias(request), pk=pk)  # una ajena responde 404 (CP-02)
    else:
        propias = _propias(request).exclude(estado="cancelada")
        oc = propias.exclude(estado="finalizada").first() or propias.first()
        if oc is None:
            return render(request, "cobranza/sin_ocupacion.html")
    return _cuenta(request, oc, "cobranza/mi_cuenta.html")


@solo_inquilino
def mis_solicitudes(request):
    solicitudes = SolicitudPago.objects.filter(obligacion__ocupacion__inquilino__usuario=request.user).select_related("obligacion")
    return render(request, "cobranza/mis_solicitudes.html", {"solicitudes": solicitudes, "correo": settings.CORREO_COMPROBANTES})


def _registrar(request, ob, destino):
    form = SolicitudForm(request.POST or None, initial={"importe": ob.saldo, "fecha_declarada": comun.hoy()})
    if form.is_valid():
        try:
            sol = services.registrar_solicitud(ob.pk, usuario=request.user, **form.cleaned_data)
        except ReglaNegocioError as error:
            form.add_error(None, str(error))
        else:
            if request.user.es_admin:
                return redirect("cobranza:solicitud", pk=sol.pk)
            messages.success(request, f"Solicitud registrada. Referencia: {sol.referencia}. "
                                      f"Envíe su comprobante a {settings.CORREO_COMPROBANTES} con la referencia en el asunto.")
            return redirect(destino)
    return render(request, "cobranza/registrar.html", {"form": form, "ob": ob})


@solo_inquilino
def registrar_mia(request, obligacion_id):
    ob = get_object_or_404(Obligacion, pk=obligacion_id, ocupacion__inquilino__usuario=request.user)
    return _registrar(request, ob, "cobranza:mis_solicitudes")


@solo_admin
def registrar_admin(request, obligacion_id):
    """Para correcciones o pagos que el inquilino no capturo."""
    return _registrar(request, get_object_or_404(Obligacion, pk=obligacion_id), None)


@solo_admin
def solicitudes(request):
    estado = request.GET.get("estado", EstadoSolicitud.EN_REVISION)
    lista = SolicitudPago.objects.select_related("obligacion__ocupacion__unidad", "obligacion__ocupacion__inquilino")
    if estado != "todas":
        lista = lista.filter(estado=estado)
    return render(request, "cobranza/solicitudes.html", {"solicitudes": lista, "estado": estado})


@solo_admin
def solicitud(request, pk):
    sol = get_object_or_404(SolicitudPago.objects.select_related("obligacion__ocupacion__unidad", "obligacion__ocupacion__inquilino"), pk=pk)
    form = ConfirmarForm(initial={"fecha_efectiva": sol.fecha_declarada})
    return render(request, "cobranza/solicitud.html", {"s": sol, "form": form})


@solo_admin
@require_POST
def confirmar(request, pk):
    form = ConfirmarForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Capture la fecha efectiva.")
    else:
        ejecutar(request, "Pago confirmado.", services.confirmar_pago, pk, form.cleaned_data["fecha_efectiva"], request.user)
    return redirect("cobranza:solicitud", pk=pk)


@solo_admin
@require_POST
def rechazar(request, pk):
    ejecutar(request, "Solicitud rechazada.", services.rechazar_solicitud, pk, request.POST.get("motivo", ""), request.user)
    return redirect("cobranza:solicitud", pk=pk)


@solo_admin
@require_POST
def anular(request, pk):
    pago = get_object_or_404(Pago.objects.select_related("obligacion"), pk=pk)
    ejecutar(request, "Pago anulado.", services.anular_pago, pk, request.POST.get("motivo", ""), request.user)
    return redirect("cobranza:cuenta", pk=pago.obligacion.ocupacion_id)


@solo_admin
def vencidas(request):
    lista = Obligacion.objects.filter(estado="pendiente", fecha_vencimiento__lt=comun.hoy()).select_related(
        "ocupacion__unidad", "ocupacion__inquilino")
    return render(request, "cobranza/vencidas.html", {"obligaciones": lista})
