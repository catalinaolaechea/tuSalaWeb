from rest_framework import serializers
from .models import Sala


class SalaSerializer(serializers.ModelSerializer):
    """
    Los visitantes no ven datos internos ni salas que no esten aprobadas
    """

    class Meta:
        model = Sala
        fields = [
            "id",
            "nombre",
            "direccion",
            "barrio",
            "latitud",
            "longitud",
            "instagram",
            "telefono_whatsapp",
            "calificacion",
            "precio",
        ]
        read_only_fields = fields


class SalaPropuestaSerializer(serializers.ModelSerializer):
    """
    Lo que un visitante puede mandar al proponer una sala nueva.
    """

    class Meta:
        model = Sala
        fields = [
            "nombre",
            "direccion",
            "instagram",
            "telefono_whatsapp",
            "precio",
            "calificacion",
        ]