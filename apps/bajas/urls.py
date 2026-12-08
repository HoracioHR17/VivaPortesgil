from django.urls import path

from . import views

app_name = "bajas"
urlpatterns = [path("bajas/<int:ocupacion_id>/", views.baja, name="baja")]
