from rest_framework import serializers
from .models import Sala, Valoracion


class SalaSerializer(serializers.ModelSerializer):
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
        ]
        read_only_fields = fields
    
    def to_representation(self, sala):
        datos = super().to_representation(sala)
        datos["resumen"] = sala.resumen_valoraciones()
        return datos

class SalaPropuestaSerializer(serializers.ModelSerializer):
    
    precio = serializers.ChoiceField(
        choices=Sala.OPCIONES_PRECIO, required=False, allow_null=True, write_only=True
    )
    calificacion = serializers.ChoiceField(
        choices=Sala.OPCIONES_CALIFICACION, required=False, allow_null=True, write_only=True
    )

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

    def create(self, datos):
        precio = datos.pop("precio", None)
        calificacion = datos.pop("calificacion", None)

        sala = Sala.objects.create(**datos)

        if precio is not None or calificacion is not None:
            Valoracion.objects.create(
                sala=sala,
                precio=precio,
                calificacion=calificacion,
                origen="formulario_web",
                usuario=sala.creador,
            )

        return sala



class ValoracionPropuestaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Valoracion
        fields = ["precio", "calificacion"]

    def validate(self, datos):
        if datos.get("precio") is None and datos.get("calificacion") is None:
            raise serializers.ValidationError("Completá al menos el precio o la calificación.")
        return datos