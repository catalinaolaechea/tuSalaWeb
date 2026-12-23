"""Tests de las salas cercanas: qué mostrar cuando un barrio no tiene salas."""

from unittest.mock import patch

from django.test import TestCase

from ..utils import distancia_km
from .datos_de_prueba import crear_sala


class DistanciaTests(TestCase):
    def test_un_grado_de_latitud_son_unos_111_km(self):
        self.assertAlmostEqual(distancia_km(-34.6, -58.4, -34.7, -58.4), 11.1, places=1)

    def test_obelisco_a_casa_rosada(self):
        # Unas 10 cuadras: poco más de 1 km
        distancia = distancia_km(-34.6037, -58.3816, -34.6081, -58.3703)
        self.assertTrue(1.0 < distancia < 1.2, distancia)

    def test_mismo_punto(self):
        self.assertEqual(distancia_km(-34.6, -58.4, -34.6, -58.4), 0)


class SalasCercanasTests(TestCase):
    """GET /salas/?barrio=... devuelve "cercanas" cuando el barrio no tiene salas."""

    def setUp(self):
        # Núñez no tiene salas. Alrededor: una en Belgrano, una en Saavedra, una en La Boca.
        crear_sala(nombre="En Belgrano", barrio="Belgrano", latitud=-34.5548, longitud=-58.4502)
        crear_sala(nombre="En Saavedra", barrio="Saavedra", latitud=-34.5531, longitud=-58.4887)
        crear_sala(nombre="En La Boca", barrio="La Boca", latitud=-34.6311, longitud=-58.3568)

    def buscar(self, barrio):
        return self.client.get("/salas/", {"barrio": barrio}).json()

    def test_barrio_sin_salas_devuelve_las_mas_cercanas_ordenadas(self):
        datos = self.buscar("Núñez")

        self.assertEqual(datos["salas"], [])
        nombres = [s["nombre"] for s in datos["cercanas"]]
        self.assertEqual(nombres, ["En Belgrano", "En Saavedra", "En La Boca"])

    def test_cada_cercana_trae_su_distancia_y_su_resumen(self):
        belgrano = self.buscar("Núñez")["cercanas"][0]

        self.assertTrue(1 < belgrano["distancia_km"] < 2.5, belgrano["distancia_km"])
        self.assertIn("resumen", belgrano)
        self.assertEqual(belgrano["barrio"], "Belgrano")

    def test_como_mucho_cinco(self):
        for numero in range(6):
            crear_sala(nombre=f"Extra {numero}", barrio="Belgrano", latitud=-34.555, longitud=-58.45)

        self.assertEqual(len(self.buscar("Núñez")["cercanas"]), 5)

    # Una sala sin ubicación trata de ubicarse al guardarse: no salimos a internet
    @patch("salas.models.obtener_datos_direccion", return_value=None)
    def test_no_incluye_pendientes_ni_salas_sin_ubicacion(self, _geo):
        crear_sala(nombre="Pendiente", estado="pendiente", latitud=-34.544, longitud=-58.463)
        crear_sala(nombre="Sin ubicación", latitud=None, longitud=None, barrio="Coghlan")

        nombres = [s["nombre"] for s in self.buscar("Núñez")["cercanas"]]

        self.assertNotIn("Pendiente", nombres)
        self.assertNotIn("Sin ubicación", nombres)

    def test_barrio_con_salas_no_trae_cercanas(self):
        datos = self.buscar("Belgrano")

        self.assertEqual([s["nombre"] for s in datos["salas"]], ["En Belgrano"])
        self.assertEqual(datos["cercanas"], [])

    def test_barrio_que_no_existe_no_trae_cercanas(self):
        # Sin un barrio reconocido no hay un centro real desde donde medir
        self.assertEqual(self.buscar("Barrio Inventado")["cercanas"], [])

    def test_sin_barrio_no_trae_cercanas(self):
        self.assertEqual(self.client.get("/salas/").json()["cercanas"], [])