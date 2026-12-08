from django.urls import path

from . import views

app_name = "inmuebles"
urlpatterns = [
    path("tarifas/", views.tarifas, name="tarifas"),
    path("unidades/", views.UnidadListView.as_view(), name="unidades"),
    path("unidades/nueva/", views.UnidadFormView.as_view(), name="unidad_nueva"),
    path("unidades/<int:pk>/", views.UnidadFormView.as_view(), name="unidad"),
    path("inquilinos/", views.InquilinoListView.as_view(), name="inquilinos"),
    path("inquilinos/nuevo/", views.InquilinoNuevoView.as_view(), name="inquilino_nuevo"),
    path("inquilinos/<int:pk>/", views.InquilinoDetalleView.as_view(), name="inquilino"),
    path("inquilinos/<int:pk>/contrasena-temporal/", views.PasswordTemporalView.as_view(), name="password_temporal"),
    path("inquilinos/<int:pk>/cuenta/", views.EstadoCuentaView.as_view(), name="estado_cuenta_usuario"),
]
