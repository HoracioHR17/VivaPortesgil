from django.urls import include, path

urlpatterns = [
    path("", include("apps.panel.urls")),
    path("", include("apps.cuentas.urls")),
    path("", include("apps.inmuebles.urls")),
    path("", include("apps.auditoria.urls")),
    path("", include("apps.ocupaciones.urls")),
    path("", include("apps.cobranza.urls")),
    path("", include("apps.bajas.urls")),
    path("", include("apps.mantenimiento.urls")),
]
