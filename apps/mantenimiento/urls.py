from django.urls import path

from . import views

app_name = "mantenimiento"
urlpatterns = [
    path("mantenimiento/", views.lista, name="lista"),
    path("mantenimiento/<int:pk>/", views.detalle, name="detalle"),
    path("mantenimiento/<int:pk>/evidencia/", views.evidencia, name="evidencia"),
    path("mi/mantenimiento/", views.mios, name="mios"),
    path("mi/mantenimiento/nuevo/", views.nuevo, name="nuevo"),
]
