"""Tests de los 48 barrios de CABA: búsqueda, punto medio y sugerencias."""

from unittest.mock import patch

from django.test import TestCase

from ..models import Barrio
from .datos_de_prueba import crear_sala

@patch("salas.utils.consultar_usig", side_effect=AssertionError("No debería llamar a USIG"))
class BarriosTests(TestCase):
    """Los 48 barrios de CABA están guardados y se usan sin Nominatim."""

    def test_estan_los_48_barrios(self, _nominatim):
        self.assertEqual(Barrio.objects.count(), 48)

    def test_buscar_sin_tildes_ni_mayusculas(self, _nominatim):
        for texto in ["Núñez", "nuñez", "NUNEZ", "  nunez "]:
            self.assertEqual(Barrio.buscar(texto).nombre, "Núñez")

        self.assertEqual(Barrio.buscar("paternal").nombre, "La Paternal")
        self.assertIsNone(Barrio.buscar("Villa"))  # hay muchas "Villa ..."
        self.assertIsNone(Barrio.buscar("Inventado"))

    def test_en_que_barrio_cae_un_punto(self, _nominatim):
        self.assertEqual(Barrio.en_punto(-34.6037, -58.3816).nombre, "San Nicolás")  # Obelisco
        self.assertEqual(Barrio.en_punto(-34.5885, -58.4305).nombre, "Palermo")  # Palermo Soho
        self.assertEqual(Barrio.en_punto(-34.6394, -58.3628).nombre, "La Boca")  # Caminito
        self.assertIsNone(Barrio.en_punto(-34.55, -58.30))  # en el río

    def test_sugerencias_de_todos_los_barrios(self, _nominatim):
        respuesta = self.client.get("/barrios/", {"q": "nun"})
        self.assertEqual(respuesta.json(), ["Núñez"])

        respuesta = self.client.get("/barrios/", {"q": "villa c"})
        self.assertEqual(respuesta.json(), ["Villa Crespo"])

    def test_salas_por_barrio_sin_salas_usa_el_centro_del_barrio(self, _nominatim):
        respuesta = self.client.get("/salas/", {"barrio": "Belgrano"})
        belgrano = Barrio.objects.get(nombre="Belgrano")

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta.json()["centro"],
            {"lat": belgrano.latitud, "lng": belgrano.longitud},
        )

    def test_salas_por_barrio_encuentra_salas_sin_importar_tildes(self, _nominatim):
        crear_sala(nombre="Sala Núñez", barrio="Nuñez")

        respuesta = self.client.get("/salas/", {"barrio": "Núñez"})
        nombres = [s["nombre"] for s in respuesta.json()["salas"]]

        self.assertEqual(nombres, ["Sala Núñez"])

    def test_punto_medio_sin_nominatim(self, _nominatim):
        respuesta = self.client.post(
            "/punto-medio/",
            {"barrios": ["Palermo", "palermo"]},
            content_type="application/json",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["barrio"], "Palermo")
        self.assertEqual(respuesta.json()["no_encontrados"], [])

    def test_punto_medio_avisa_barrios_que_no_reconoce(self, _nominatim):
        respuesta = self.client.post(
            "/punto-medio/",
            {"barrios": ["Caballito", "Inventado"]},
            content_type="application/json",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["barrio"], "Caballito")
        self.assertEqual(respuesta.json()["no_encontrados"], ["Inventado"])

    def test_punto_medio_sin_ningun_barrio_valido(self, _nominatim):
        respuesta = self.client.post(
            "/punto-medio/",
            {"barrios": ["Inventado"]},
            content_type="application/json",
        )

        self.assertEqual(respuesta.status_code, 400)

