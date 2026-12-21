"""Tests de cómo se ubica una sala: API de la Ciudad (USIG) y barrio automático."""

from unittest.mock import MagicMock, patch

from django.test import TestCase

from ..models import Sala
from ..utils import consultar_usig, obtener_datos_direccion
from .datos_de_prueba import crear_sala

class DireccionConComaTests(TestCase):
    """La dirección se guarda completa y el barrio no sale de lo que hay después de una coma."""

    @patch(
        "salas.models.obtener_datos_direccion",
        return_value={"lat": -34.6035, "lng": -58.4195, "localidad": "CABA"},
    )
    def test_direccion_con_piso_queda_completa(self, _geo):
        sala = Sala.objects.create(nombre="Sala", direccion="Av. Corrientes 1234, piso 2")

        sala.refresh_from_db()
        self.assertEqual(sala.direccion, "Av. Corrientes 1234, piso 2")
        self.assertEqual(sala.barrio, "Almagro")  

    @patch("salas.models.obtener_datos_direccion", return_value=None)
    def test_sin_geolocalizador_el_barrio_queda_vacio(self, _geo):
        sala = Sala.objects.create(nombre="Sala", direccion="Av. Corrientes 1234, piso 2")

        sala.refresh_from_db()
        self.assertIsNone(sala.barrio)  # mejor vacío que "piso 2"

    @patch(
        "salas.models.obtener_datos_direccion",
        return_value={"lat": -34.6035, "lng": -58.4195, "localidad": "CABA"},
    )
    def test_barrio_cargado_a_mano_se_respeta(self, _geo):
        sala = Sala.objects.create(
            nombre="Sala", direccion="Av. Corrientes 1234", barrio="Balvanera"
        )

        self.assertEqual(sala.barrio, "Balvanera")

    @patch("salas.models.obtener_datos_direccion", return_value=None)
    def test_volver_a_guardar_no_cambia_la_sala(self, _geo):
        sala = crear_sala(direccion="Gorriti 4000, local 3", barrio="Palermo")

        sala.save()
        sala.save()
        sala.refresh_from_db()

        self.assertEqual(sala.direccion, "Gorriti 4000, local 3")
        self.assertEqual(sala.barrio, "Palermo")

USIG_BACACAY = [
    {
        "direccion": "BACACAY 1723, CABA",
        "nombre_localidad": "CABA",
        "coordenadas": {"x": -58.455510, "y": -34.623586, "srid": 4326},
    },
    {
        "direccion": "Bacacay 1723, Malvinas Argentinas",
        "nombre_localidad": "Los Polvorines",
        "coordenadas": {"x": -58.7104486, "y": -34.5007142, "srid": 4326},
    },
]
USIG_OLIVOS = [
    {
        "direccion": "Hilarión de la Quintana 2989, Vicente López",
        "nombre_localidad": "Olivos",
        "coordenadas": {"x": -58.4957051, "y": -34.5110144, "srid": 4326},
    },
]

class UbicarDireccionTests(TestCase):
    """La API de direcciones de la Ciudad (USIG) ubica las salas."""

    @patch("salas.utils.consultar_usig", return_value=USIG_BACACAY)
    def test_usa_el_primer_resultado_con_coordenadas(self, usig):
        datos = obtener_datos_direccion("Bacacay 1723")

        self.assertEqual(datos, {"lat": -34.623586, "lng": -58.455510, "localidad": "CABA"})
        usig.assert_called_once_with("Bacacay 1723")

    @patch("salas.utils.consultar_usig", return_value=USIG_BACACAY)
    def test_con_barrio_de_caba_busca_solo_calle_y_altura(self, usig):
        # "Bacacay 1723, Flores" falla en USIG (espera un partido después de la coma)
        # y tarda: no vale la pena preguntarla.
        for direccion in ["Bacacay 1723, Flores", "Bacacay 1723, CABA, Flores"]:
            usig.reset_mock()

            datos = obtener_datos_direccion(direccion)

            self.assertEqual(datos["lat"], -34.623586)
            usig.assert_called_once_with("Bacacay 1723")

    @patch("salas.utils.consultar_usig", side_effect=[[], USIG_OLIVOS])
    def test_fuera_de_caba_prueba_completa_y_despues_calle_y_altura(self, usig):
        datos = obtener_datos_direccion("Hilarion de la Quintana 2989, Olivos")

        self.assertEqual(datos["localidad"], "Olivos")
        self.assertEqual(
            [llamada.args[0] for llamada in usig.call_args_list],
            ["Hilarion de la Quintana 2989, Olivos", "Hilarion de la Quintana 2989"],
        )

    @patch("salas.utils.consultar_usig", return_value=[{"coordenadas": {"x": "-58.455510", "y": "-34.623586"}}],
    )
    def test_coordenadas_como_texto(self, _usig):
        datos = obtener_datos_direccion("Bacacay 1723")

        self.assertEqual((datos["lat"], datos["lng"]), (-34.623586, -58.455510))

    @patch("salas.utils.consultar_usig", return_value=[])
    def test_direccion_que_no_existe_devuelve_none(self, _usig):
        self.assertIsNone(obtener_datos_direccion("Manuala Pedraza 6000"))

    @patch(
        "salas.utils.consultar_usig",
        return_value=[{"direccion": "BACACAY, CABA", "coordenadas": None}],
    )
    def test_resultado_sin_coordenadas_devuelve_none(self, _usig):
        self.assertIsNone(obtener_datos_direccion("Bacacay"))

    @patch("salas.utils.urlopen", side_effect=OSError("sin internet"))
    def test_si_la_api_no_responde_no_rompe(self, _urlopen):
        self.assertEqual(consultar_usig("Bacacay 1723"), [])

    
    @patch("salas.utils.urlopen")
    def test_entiende_respuestas_en_latin1(self, urlopen):
        # USIG manda "Hilarión" en Latin-1: la "ó" no es UTF-8 válido
        cuerpo = '{"direccionesNormalizadas": [{"direccion": "Hilarión de la Quintana 2989"}]}'
        respuesta = MagicMock()
        respuesta.read.return_value = cuerpo.encode("latin-1")
        respuesta.headers.get_content_charset.return_value = None
        urlopen.return_value.__enter__.return_value = respuesta

        resultados = consultar_usig("Hilarion de la Quintana 2989")

        self.assertEqual(resultados[0]["direccion"], "Hilarión de la Quintana 2989")

    @patch("salas.utils.urlopen")
    def test_respuesta_que_no_es_json_no_rompe(self, urlopen):
        respuesta = MagicMock()
        respuesta.read.return_value = b"<html>Error</html>"
        respuesta.headers.get_content_charset.return_value = "utf-8"
        urlopen.return_value.__enter__.return_value = respuesta

        self.assertEqual(consultar_usig("Bacacay 1723"), [])

class BarrioAutomaticoTests(TestCase):
    """Al guardar una sala ubicada sin barrio, se completa con el barrio oficial."""

    @patch("salas.utils.consultar_usig", return_value=USIG_BACACAY)
    def test_sala_nueva_queda_ubicada_y_con_barrio_oficial(self, _usig):
        sala = Sala.objects.create(nombre="Rocket", direccion="Bacacay 1723, Flores")

        self.assertEqual((sala.latitud, sala.longitud), (-34.623586, -58.455510))
        self.assertEqual(sala.barrio, "Flores")

    @patch("salas.utils.consultar_usig", return_value=USIG_OLIVOS)
    def test_fuera_de_caba_usa_la_localidad(self, _usig):
        sala = Sala.objects.create(
            nombre="La zotea", direccion="Hilarión de la Quintana 2989, Olivos"
        )

        self.assertEqual(sala.barrio, "Olivos")

    @patch("salas.utils.consultar_usig", side_effect=AssertionError("ya está ubicada"))
    def test_sala_ubicada_sin_barrio_lo_completa_sin_llamar_a_la_api(self, _usig):
        # Como "san pedro": tenía coordenadas pero no barrio
        sala = crear_sala(barrio="", latitud=-34.6037, longitud=-58.3816)

        self.assertEqual(sala.barrio, "San Nicolás")

    @patch("salas.utils.consultar_usig", return_value=USIG_BACACAY)
    def test_barrio_cargado_a_mano_no_se_pisa(self, _usig):
        sala = Sala.objects.create(nombre="Sala", direccion="Bacacay 1723", barrio="Floresta")

        self.assertEqual(sala.barrio, "Floresta")
