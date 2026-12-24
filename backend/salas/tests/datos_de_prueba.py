"""Funciones para armar datos en los tests (no tiene tests propios)."""

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model

from ..models import Sala


def crear_sala(**datos):

    valores = {
        "nombre": "Sala de prueba",
        "direccion": "Av. Corrientes 1234",
        "barrio": "Almagro",
        "latitud": -34.6037,
        "longitud": -58.4200,
        "estado": "aprobada",
    }
    valores.update(datos)
    return Sala.objects.create(**valores)


def crear_usuario(email="musico@ejemplo.com", verificado=True):
    """Un usuario de la web, como si se hubiera registrado (y confirmado el email)."""
    usuario = get_user_model().objects.create_user(
        username=email.split("@")[0], email=email, password="banda-de-rock-2026"
    )
    EmailAddress.objects.create(user=usuario, email=email, primary=True, verified=verificado)
    return usuario