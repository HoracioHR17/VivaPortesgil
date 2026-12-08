from django.urls import path

from . import views

app_name = "ocupaciones"
urlpatterns = [
    path("ocupaciones/", views.lista, name="lista"),
    path("ocupaciones/nueva/<int:inquilino_id>/", views.nueva, name="nueva"),
    path("ocupaciones/existente/<int:inquilino_id>/", views.existente, name="existente"),
    path("ocupaciones/<int:pk>/activar/", views.activar, name="activar"),
    path("ocupaciones/<int:pk>/cancelar/", views.cancelar, name="cancelar"),
]
