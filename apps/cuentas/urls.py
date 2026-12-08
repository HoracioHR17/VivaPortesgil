from django.urls import path

from . import views

app_name = "cuentas"
urlpatterns = [
    path("acceso/entrar/", views.EntrarView.as_view(), name="entrar"),
    path("acceso/salir/", views.SalirView.as_view(), name="salir"),
    path("acceso/cambiar-contrasena/", views.CambiarPasswordView.as_view(), name="cambiar_password"),
]
