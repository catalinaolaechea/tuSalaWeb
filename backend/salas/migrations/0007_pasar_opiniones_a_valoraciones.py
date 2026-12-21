"""Pasa el precio y las estrellas guardados en cada sala a su primera Valoracion."""

from django.db import migrations


def pasar_opiniones_a_valoraciones(apps, schema_editor):
    Sala = apps.get_model("salas", "Sala")
    Valoracion = apps.get_model("salas", "Valoracion")

    # Solo las salas que tienen precio o estrellas
    con_opinion = Sala.objects.exclude(precio__isnull=True, calificacion__isnull=True)

    for sala in con_opinion:
        valoracion = Valoracion.objects.create(
            sala=sala,
            precio=sala.precio,
            calificacion=sala.calificacion,
            estado=sala.estado,  # si la sala estaba aprobada, su opinión también
            origen="carga_inicial",
        )
        # creada_en se completa sola con la fecha de hoy (auto_now_add):
        # la cambiamos por la fecha en que se cargó la sala.
        Valoracion.objects.filter(pk=valoracion.pk).update(creada_en=sala.creada_en)


def borrar_valoraciones_de_carga_inicial(apps, schema_editor):
    apps.get_model("salas", "Valoracion").objects.filter(origen="carga_inicial").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("salas", "0006_valoracion"),
    ]

    operations = [
        migrations.RunPython(
            pasar_opiniones_a_valoraciones, borrar_valoraciones_de_carga_inicial
        ),
    ]
