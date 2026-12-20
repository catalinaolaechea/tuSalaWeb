"""Carga los 48 barrios oficiales de CABA desde salas/datos/barrios_caba.json."""

import json
from pathlib import Path

from django.db import migrations

from salas.utils import normalizar

ARCHIVO = Path(__file__).resolve().parent.parent / "datos" / "barrios_caba.json"


def cargar_barrios(apps, schema_editor):
    # En una migración se usa la versión "histórica" del modelo, que no tiene
    # nuestro save() propio: por eso completamos nombre_normalizado a mano.
    Barrio = apps.get_model("salas", "Barrio")
    datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))

    for b in datos["barrios"]:
        Barrio.objects.update_or_create(
            nombre=b["nombre"],
            defaults={
                "nombre_normalizado": normalizar(b["nombre"]),
                "latitud": b["latitud"],
                "longitud": b["longitud"],
                "limite": b["limite"],
            },
        )


def borrar_barrios(apps, schema_editor):
    apps.get_model("salas", "Barrio").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("salas", "0004_barrio"),
    ]

    operations = [
        migrations.RunPython(cargar_barrios, borrar_barrios),
    ]
