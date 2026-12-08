from django.urls import path

from . import views

app_name = "cobranza"
urlpatterns = [
    path("ocupaciones/<int:pk>/estado-cuenta/", views.cuenta, name="cuenta"),
    path("obligaciones/vencidas/", views.vencidas, name="vencidas"),
    path("obligaciones/<int:obligacion_id>/registrar-pago/", views.registrar_admin, name="registrar_admin"),
    path("solicitudes/", views.solicitudes, name="solicitudes"),
    path("solicitudes/<int:pk>/", views.solicitud, name="solicitud"),
    path("solicitudes/<int:pk>/confirmar/", views.confirmar, name="confirmar"),
    path("solicitudes/<int:pk>/rechazar/", views.rechazar, name="rechazar"),
    path("pagos/<int:pk>/anular/", views.anular, name="anular"),
    path("mi/estado-cuenta/", views.mi_cuenta, name="mi_cuenta"),
    path("mi/estado-cuenta/<int:pk>/", views.mi_cuenta, name="mi_cuenta_de"),
    path("mi/solicitudes/", views.mis_solicitudes, name="mis_solicitudes"),
    path("mi/solicitudes/nueva/<int:obligacion_id>/", views.registrar_mia, name="registrar"),
]
