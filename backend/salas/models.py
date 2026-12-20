from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .utils import (obtener_datos_direccion , construir_direccion ,separar_direccion_de_barrio)

class Sala(models.Model):

    OPCIONES_CALIFICACION = [
        (1, "Muy malo"),
        (2, "Malo"),
        (3, "Regular"),
        (4, "Bueno"),
        (5, "Excelente"),
    ]

    OPCIONES_PRECIO = [
        (1, "$"),
        (2, "$$"),
        (3, "$$$"),
    ]

    ESTADO_OPCIONES = [
        ("pendiente", "Pendiente"),
        ("aprobada", "Aprobada"),
        ("rechazada", "Rechazada"),
    ]

    #(usuario puede cargar solo esto)
    nombre = models.CharField(max_length=150)
    direccion = models.CharField(max_length=200)

    # DATOS QUE EL ADMIN PUEDE COMPLETAR
    barrio = models.CharField(max_length=100, null=True, blank=True)
    latitud = models.FloatField(null=True, blank=True)
    longitud = models.FloatField(null=True, blank=True)

    instagram = models.CharField(max_length=100, null=True, blank=True)
    telefono_whatsapp = models.CharField(max_length=20, null=True, blank=True)

    calificacion = models.IntegerField(
        choices=OPCIONES_CALIFICACION, 
        null=True, 
        blank=True
    )

    precio = models.IntegerField(
        choices=OPCIONES_PRECIO, 
        null=True, 
        blank=True
    )

    estado = models.CharField(
        max_length=20,
        choices=ESTADO_OPCIONES,
        default="pendiente",
        
    )
 
    # cada sala es creada por un ADMINISTRADOR
    creador = models.ForeignKey(
        User,
        on_delete=models.SET_NULL, 
        null=True,
        blank=True
    )

    activa = models.BooleanField(default=True) 
    creada_en = models.DateTimeField(auto_now_add=True)

    def clean(self):
        
        super().clean()

        if self.estado == "aprobada" and not (self.barrio or "").strip():
            raise ValidationError(
                {"barrio": "Completá el barrio antes de aprobar la sala."}
            )

    def save(self, *args, **kwargs):

        direccion_sin_barrio, barrio = separar_direccion_de_barrio(self.direccion)

        self.direccion = direccion_sin_barrio

        if barrio and not self.barrio:
            self.barrio = barrio

        direccion_para_geocoder = construir_direccion(self.direccion, self.barrio)

        if self.direccion and (self.latitud is None or self.longitud is None):

            datos = obtener_datos_direccion(direccion_para_geocoder)

            if datos:
                self.latitud = datos["lat"]
                self.longitud = datos["lng"]

                if not self.barrio and datos["barrio"]:
                    self.barrio = datos["barrio"]

        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre