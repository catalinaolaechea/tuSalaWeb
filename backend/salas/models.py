from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .utils import (
    normalizar,
    obtener_datos_direccion,
    punto_en_multipoligono,
    resumir_valoraciones,
)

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

    def __str__(self):
        # Cómo se ve la sala en el admin y en la consola: "Rocket"
        return self.nombre

    def resumen_valoraciones(self):
        aprobadas = getattr(self, "valoraciones_aprobadas", None)
        if aprobadas is None:
            aprobadas = list(self.valoraciones.filter(estado="aprobada"))
        return resumir_valoraciones(aprobadas)    

    def clean(self):
        
        super().clean()

        if self.estado == "aprobada" and not (self.barrio or "").strip():
            raise ValidationError(
                {"barrio": "Completá el barrio antes de aprobar la sala."}
            )
    
    def save(self, *args, **kwargs):
        localidad = None
        if self.direccion and (self.latitud is None or self.longitud is None):
            datos = obtener_datos_direccion(self.direccion)
            if datos:
                self.latitud = datos["lat"]
                self.longitud = datos["lng"]
                localidad = datos["localidad"]

        sin_barrio = not (self.barrio or "").strip()
        if sin_barrio and self.latitud is not None and self.longitud is not None:
            oficial = Barrio.en_punto(self.latitud, self.longitud)
            if oficial:
                self.barrio = oficial.nombre
            elif localidad and normalizar(localidad) != "caba":
                self.barrio = localidad

        super().save(*args, **kwargs)

class Valoracion(models.Model):

    ORIGEN_OPCIONES = [
        ("carga_inicial", "Carga inicial"),  
        ("formulario_web", "Formulario web"),
        ("formulario_google", "Formulario de Google"),
        ("admin", "Admin"),
    ]

    sala = models.ForeignKey(
        Sala,
        on_delete=models.CASCADE,  
        related_name="valoraciones",  
    )

    precio = models.IntegerField(choices=Sala.OPCIONES_PRECIO, null=True, blank=True)
    calificacion = models.IntegerField(
        choices=Sala.OPCIONES_CALIFICACION, null=True, blank=True
    )

    estado = models.CharField(
        max_length=20, choices=Sala.ESTADO_OPCIONES, default="pendiente"
    )
    origen = models.CharField(max_length=30, choices=ORIGEN_OPCIONES, default="admin")

    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    referencia_externa = models.CharField(max_length=100, unique=True, null=True, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada_en"]
        verbose_name = "valoración"
        verbose_name_plural = "valoraciones"
        constraints = [
            models.UniqueConstraint(
                fields=["sala", "usuario"],
                condition=models.Q(usuario__isnull=False),
                name="una_valoracion_por_usuario_y_sala",
            ),
        ]

    def clean(self):
        super().clean()
        if self.precio is None and self.calificacion is None:
            raise ValidationError("Completá al menos el precio o la calificación.")

    def __str__(self):
        estrellas = f"{self.calificacion}★" if self.calificacion else "sin estrellas"
        precio = "$" * self.precio if self.precio else "sin precio"
        return f"{self.sala} · {estrellas} · {precio}"

class Barrio(models.Model):
    """Los 48 barrios oficiales de CABA, con su centro y su contorno.

    Se cargan solos con la migración 0005 (datos en salas/datos/barrios_caba.json),
    así buscar un barrio o calcular el punto medio no depende de Nominatim.
    """

    nombre = models.CharField(max_length=60, unique=True)
    # "Núñez" -> "nunez": para comparar sin mayúsculas ni tildes
    nombre_normalizado = models.CharField(max_length=60, unique=True, editable=False)

    # Centro del barrio
    latitud = models.FloatField()
    longitud = models.FloatField()

    # Contorno en formato GeoJSON MultiPolygon: [[[[lng, lat], ...]]]
    limite = models.JSONField()

    class Meta:
        ordering = ["nombre"]

    def save(self, *args, **kwargs):
        self.nombre_normalizado = normalizar(self.nombre)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre

    def contiene(self, lat, lng):
        return punto_en_multipoligono(lng, lat, self.limite)

    @classmethod
    def buscar(cls, texto):
        """'nuñez', 'NÚÑEZ' o 'paternal' -> el Barrio que corresponde (o None)."""
        clave = normalizar(texto)
        if not clave:
            return None

        exacto = cls.objects.filter(nombre_normalizado=clave).first()
        if exacto:
            return exacto

        # "paternal" -> "La Paternal", solo si hay un único barrio que coincide
        parecidos = list(cls.objects.filter(nombre_normalizado__contains=clave)[:2])
        return parecidos[0] if len(parecidos) == 1 else None

    @classmethod
    def en_punto(cls, lat, lng):
        """El barrio donde cae el punto, o None si está fuera de CABA."""
        for barrio in cls.objects.all():
            if barrio.contiene(lat, lng):
                return barrio
        return None

    @classmethod
    def mas_cercano(cls, lat, lng):
        """El barrio con el centro más cercano (para puntos fuera de CABA, ej. en el río)."""
        return min(
            cls.objects.all(),
            key=lambda b: (b.latitud - lat) ** 2 + (b.longitud - lng) ** 2,
            default=None,
        )