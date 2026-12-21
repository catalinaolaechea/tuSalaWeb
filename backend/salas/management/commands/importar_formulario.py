"""
Importa las respuestas del formulario de Google "Salas de ensayos Bs. As.".

Uso, desde la carpeta backend:
    python manage.py importar_formulario respuestas.csv

El CSV se baja de Google Sheets: Archivo -> Descargar -> Valores separados por comas.

Cada fila es una opinión sobre una sala:
- Si la sala ya existe (mismo nombre, sin importar mayúsculas ni tildes), se le suma
  la opinión. Si no, se crea la sala pendiente con esa opinión.
- Todo entra pendiente, para revisarlo en el admin.
- Cada respuesta se identifica por su marca temporal: correrlo dos veces no duplica.
"""

import csv
import re
from datetime import datetime

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from salas.models import Sala, Valoracion
from salas.utils import normalizar

# Palabra que identifica cada columna del formulario (en el encabezado, sin tildes)
COLUMNAS = {
    "marca": "marca temporal",
    "nombre": "nombre",
    "contacto": "contacto",
    "ubicacion": "ubicacion",
    "precio": "precio",
    "calificacion": "calificacion",
}


def buscar_columnas(encabezados):
    """{"nombre": 1, "precio": 4, ...} según los títulos del CSV."""
    posiciones = {}
    for clave, palabra in COLUMNAS.items():
        for posicion, titulo in enumerate(encabezados):
            if palabra in normalizar(titulo):
                posiciones[clave] = posicion
                break
        else:
            raise CommandError(
                f'No encontré la columna "{palabra}" en el CSV. '
                f"¿Es el archivo de respuestas del formulario?"
            )
    return posiciones


def separar_contacto(texto):
    """'11 6282 8553' -> teléfono; '@sala @otra' -> instagram 'sala'."""
    texto = texto.strip()
    if not texto:
        return None, None
    digitos = re.sub(r"\D", "", texto)
    if len(digitos) >= 8:
        return None, digitos
    return texto.split()[0].lstrip("@"), None


def convertir_precio(texto):
    """'$$ (precio medio)' -> 2"""
    cantidad = texto.count("$")
    return cantidad if 1 <= cantidad <= 3 else None


def convertir_calificacion(texto):
    try:
        valor = int(texto.strip())
    except ValueError:
        return None
    return valor if 1 <= valor <= 5 else None


def convertir_fecha(texto):
    """'19/03/2025 2:35:29' -> fecha y hora de Buenos Aires (o None)."""
    try:
        fecha = datetime.strptime(texto.strip(), "%d/%m/%Y %H:%M:%S")
    except ValueError:
        return None
    return timezone.make_aware(fecha)  # usa TIME_ZONE de settings.py


class Command(BaseCommand):
    help = "Importa las respuestas del formulario de Google (CSV) como salas y valoraciones pendientes."

    def add_arguments(self, parser):
        parser.add_argument("archivo", help="CSV descargado de Google Sheets")

    def handle(self, *args, **opciones):
        try:
            # utf-8-sig: tolera la marca invisible que algunos programas ponen al inicio
            with open(opciones["archivo"], encoding="utf-8-sig", newline="") as archivo:
                filas = list(csv.reader(archivo))
        except OSError as error:
            raise CommandError(f"No pude abrir el archivo: {error}")

        if not filas:
            raise CommandError("El CSV está vacío.")

        columnas = buscar_columnas(filas[0])
        self.resumen = {"salas nuevas": 0, "opiniones nuevas": 0, "vinculadas": 0, "ya importadas": 0}
        self.salteadas = []

        # Salas que ya existen, por nombre normalizado ("el fino" -> Sala)
        self.salas = {normalizar(s.nombre): s for s in Sala.objects.all()}

        for numero, fila in enumerate(filas[1:], start=2):
            datos = {clave: fila[pos].strip() for clave, pos in columnas.items()}
            # Todo lo de una fila se guarda junto, o nada
            with transaction.atomic():
                self.importar_fila(numero, datos)

        self.mostrar_resumen()

    def importar_fila(self, numero, datos):
        referencia = f"google:{datos['marca']}"
        if Valoracion.objects.filter(referencia_externa=referencia).exists():
            self.resumen["ya importadas"] += 1
            return

        if not datos["nombre"]:
            self.salteadas.append(f"fila {numero}: sin nombre ({datos['ubicacion'] or '-'})")
            return

        precio = convertir_precio(datos["precio"])
        calificacion = convertir_calificacion(datos["calificacion"])

        sala = self.salas.get(normalizar(datos["nombre"]))
        if sala is None:
            if not datos["ubicacion"]:
                self.salteadas.append(f"fila {numero}: '{datos['nombre']}' sin ubicación")
                return
            sala = self.crear_sala(datos)

        if precio is None and calificacion is None:
            return  # la sala se cargó, pero no hay opinión que sumar

        # Si la opinión ya estaba guardada como "carga inicial" (migración 0007),
        # la vinculamos a esta respuesta en lugar de duplicarla.
        inicial = sala.valoraciones.filter(
            origen="carga_inicial",
            referencia_externa__isnull=True,
            precio=precio,
            calificacion=calificacion,
        ).first()

        if inicial:
            inicial.origen = "formulario_google"
            inicial.referencia_externa = referencia
            inicial.save(update_fields=["origen", "referencia_externa"])
            self.resumen["vinculadas"] += 1
            return

        valoracion = Valoracion.objects.create(
            sala=sala,
            precio=precio,
            calificacion=calificacion,
            origen="formulario_google",
            referencia_externa=referencia,
        )
        fecha = convertir_fecha(datos["marca"])
        if fecha:
            # creada_en se completa sola con "ahora": usamos la fecha de la respuesta
            Valoracion.objects.filter(pk=valoracion.pk).update(creada_en=fecha)
        self.resumen["opiniones nuevas"] += 1

    def crear_sala(self, datos):
        instagram, telefono = separar_contacto(datos["contacto"])
        self.stdout.write(f"  Ubicando '{datos['nombre']}'...")
        sala = Sala.objects.create(  # save() la ubica con la API de la Ciudad
            nombre=datos["nombre"],
            direccion=datos["ubicacion"],
            instagram=instagram,
            telefono_whatsapp=telefono,
        )
        self.salas[normalizar(sala.nombre)] = sala
        self.resumen["salas nuevas"] += 1

        if sala.latitud is None:
            self.stdout.write(self.style.WARNING("    no se pudo ubicar: revisala en el admin"))
        return sala

    def mostrar_resumen(self):
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Importación terminada (lo nuevo queda pendiente):"))
        for nombre, cantidad in self.resumen.items():
            self.stdout.write(f"  {nombre}: {cantidad}")

        if self.salteadas:
            self.stdout.write(f"  filas salteadas: {len(self.salteadas)}")
            for motivo in self.salteadas:
                self.stdout.write(f"    - {motivo}")
