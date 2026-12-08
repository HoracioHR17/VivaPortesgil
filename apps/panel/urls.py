from django.urls import path

from . import views

app_name = "panel"
urlpatterns = [
    path("", views.InicioView.as_view(), name="inicio"),
    path("panel/", views.PanelView.as_view(), name="panel"),
    path("mi/arrendamiento/", views.MiArrendamientoView.as_view(), name="mi_arrendamiento"),
]
