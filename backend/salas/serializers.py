from rest_framework import serializers
from .models import Sala, Valoracion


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
        ]
        read_only_fields = fields
    
    def to_representation(self, sala):
        datos = super().to_representation(sala)
        datos["resumen"] = sala.resumen_valoraciones()
        return datos

class SalaPropuestaSerializer(serializers.ModelSerializer):
    """Lo que un visitante puede mandar al proponer una sala nueva.

    Cualquier otro campo que llegue (estado, activa, coordenadas, barrio...)
    se ignora. Esos los completa el geolocalizador o el admin al revisarla.

    El precio y las estrellas son la opinión de quien la propone: no se guardan
    en la sala, sino como su primera Valoracion (pendiente, igual que la sala).
    """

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
            )

        return sala



class ValoracionPropuestaSerializer(serializers.ModelSerializer):
    """La opinión de un visitante sobre una sala que ya existe.

    Solo acepta precio y estrellas: la sala, el estado (pendiente) y el origen
    los pone la vista.
    """

    class Meta:
        model = Valoracion
        fields = ["precio", "calificacion"]

    def validate(self, datos):
        if datos.get("precio") is None and datos.get("calificacion") is None:
            raise serializers.ValidationError("Completá al menos el precio o la calificación.")
        return datos