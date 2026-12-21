"""Tests del modelo Valoracion, su migración y el formulario web."""

import importlib
from unittest.mock import patch

from django.apps import apps
from django.core.exceptions import ValidationError
from django.test import TestCase

from ..models import Sala, Valoracion
from .datos_de_prueba import crear_sala

class ValoracionModeloTests(TestCase):
    """Cada opinión sobre una sala es una Valoracion aparte."""

    def test_una_sala_puede_tener_muchas_valoraciones(self):
        sala = crear_sala()
        Valoracion.objects.create(sala=sala, precio=2, calificacion=4)
        Valoracion.objects.create(sala=sala, precio=3, calificacion=5)

        self.assertEqual(sala.valoraciones.count(), 2)

    def test_arranca_pendiente(self):
        valoracion = Valoracion.objects.create(sala=crear_sala(), calificacion=4)

        self.assertEqual(valoracion.estado, "pendiente")

    def test_necesita_precio_o_calificacion(self):
        vacia = Valoracion(sala=crear_sala())

        with self.assertRaises(ValidationError):
            vacia.full_clean()

    def test_calificacion_fuera_de_rango_no_vale(self):
        with self.assertRaises(ValidationError):
            Valoracion(sala=crear_sala(), calificacion=7).full_clean()


class MigracionValoracionesTests(TestCase):
    """La migración 0007 pasa el precio y las estrellas de cada sala a su primera Valoracion."""

    def correr_migracion(self):
        migracion = importlib.import_module("salas.migrations.0007_pasar_opiniones_a_valoraciones")
        migracion.pasar_opiniones_a_valoraciones(apps, None)

    def test_crea_una_valoracion_por_sala_con_opinion(self):
        con_opinion = crear_sala(nombre="Con opinión", precio=2, calificacion=4)
        crear_sala(nombre="Sin opinión")

        self.correr_migracion()

        self.assertEqual(Valoracion.objects.count(), 1)
        valoracion = Valoracion.objects.get()
        self.assertEqual(valoracion.sala, con_opinion)
        self.assertEqual((valoracion.precio, valoracion.calificacion), (2, 4))
        self.assertEqual(valoracion.origen, "carga_inicial")
        self.assertEqual(valoracion.creada_en, con_opinion.creada_en)

    def test_la_valoracion_copia_el_estado_de_la_sala(self):
        crear_sala(nombre="Aprobada", calificacion=5)
        crear_sala(nombre="Pendiente", calificacion=3, estado="pendiente")

        self.correr_migracion()

        estados = {v.sala.nombre: v.estado for v in Valoracion.objects.all()}
        self.assertEqual(estados, {"Aprobada": "aprobada", "Pendiente": "pendiente"})


@patch("salas.models.obtener_datos_direccion", return_value=None)
class ProponerSalaConValoracionTests(TestCase):
    """El formulario de la web guarda el precio y las estrellas como una Valoracion."""

    def proponer(self, **datos):
        return self.client.post(
            "/api/salas/",
            {"nombre": "Sala Nueva", "direccion": "Gorriti 4000", **datos},
            content_type="application/json",
        )

    def test_crea_sala_y_valoracion_pendientes(self, _geo):
        respuesta = self.proponer(precio=2, calificacion=4)

        self.assertEqual(respuesta.status_code, 201)
        sala = Sala.objects.get(nombre="Sala Nueva")
        valoracion = sala.valoraciones.get()
        self.assertEqual((valoracion.precio, valoracion.calificacion), (2, 4))
        self.assertEqual(valoracion.estado, "pendiente")
        self.assertEqual(valoracion.origen, "formulario_web")
        # La opinión ya no se guarda dentro de la sala
        self.assertIsNone(sala.precio)
        self.assertIsNone(sala.calificacion)

    def test_sin_precio_ni_estrellas_no_crea_valoracion(self, _geo):
        self.proponer(precio=None, calificacion=None)

        self.assertFalse(Valoracion.objects.exists())

    def test_estrellas_fuera_de_rango_se_rechazan(self, _geo):
        respuesta = self.proponer(calificacion=9)

        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(Sala.objects.exists())

