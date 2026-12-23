from django.urls import path
from .views import (
    buscar_salas_por_nombre,
    detalle_sala,
    lista_salas,
    opinar_sobre_sala,
    punto_medio,
    salas_por_barrio,
    sugerencias_barrios,
)

urlpatterns = [
    path('api/salas/', lista_salas, name='lista_salas'),
    path('api/salas/<int:id>/', detalle_sala, name='detalle_sala'), 
    path("salas/", salas_por_barrio), 
    path("barrios/", sugerencias_barrios),
    path("punto-medio/", punto_medio),
    path('api/salas/<int:id>/valoraciones/', opinar_sobre_sala, name='opinar_sobre_sala'),
    path('api/salas/buscar/', buscar_salas_por_nombre, name='buscar_salas_por_nombre'),
]