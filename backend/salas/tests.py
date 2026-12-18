from unittest.mock import patch
from django.test import TestCase
from .models import Sala


def crear_sala(**datos):

    valores = {
        "nombre": "Sala de prueba",
        "direccion": "Av. Corrientes 1234",
        "barrio": "Almagro",
        "latitud": -34.6037,
        "longitud": -58.4200,
        "estado": "aprobada",
    }
    valores.update(datos)
    return Sala.objects.create(**valores)


class InstalacionTests(TestCase):
    """Comprueba que el backend levanta y responde después de instalarlo de cero."""

    def test_listado_de_salas_responde(self):
        respuesta = self.client.get("/salas/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("centro", respuesta.json())
        self.assertIn("salas", respuesta.json())

    def test_listado_muestra_solo_salas_aprobadas(self):
        crear_sala(nombre="Aprobada")
        crear_sala(nombre="Pendiente", estado="pendiente")

        nombres = [s["nombre"] for s in self.client.get("/salas/").json()["salas"]]

        self.assertEqual(nombres, ["Aprobada"])

    def test_admin_responde(self):
        respuesta = self.client.get("/admin/login/")

        self.assertEqual(respuesta.status_code, 200)

class ConfiguracionTests(TestCase):
    """Comprueba que CORS solo deja pasar a los orígenes del .env."""

    def test_cors_permite_el_frontend_configurado(self):
        respuesta = self.client.get("/salas/", HTTP_ORIGIN="http://localhost:5173")

        self.assertEqual(
            respuesta.headers.get("Access-Control-Allow-Origin"),
            "http://localhost:5173",
        )

    def test_cors_bloquea_otros_sitios(self):
        respuesta = self.client.get("/salas/", HTTP_ORIGIN="https://sitio-cualquiera.com")

        self.assertNotIn("Access-Control-Allow-Origin", respuesta.headers)



# Sala.save() busca las coordenadas en internet si no las tiene.
# En los tests lo reemplazamos para que no salga a la red.
@patch("salas.models.obtener_datos_direccion", return_value=None)
class ApiPublicaTests(TestCase):
    """La API pública solo muestra salas aprobadas y solo acepta campos públicos."""

    def test_listado_api_muestra_solo_aprobadas(self, _geo):
        crear_sala(nombre="Aprobada")
        crear_sala(nombre="Pendiente", estado="pendiente")
        crear_sala(nombre="Rechazada", estado="rechazada")

        respuesta = self.client.get("/api/salas/")
        nombres = [s["nombre"] for s in respuesta.json()["results"]]

        self.assertEqual(nombres, ["Aprobada"])

    def test_listado_api_no_muestra_datos_internos(self, _geo):
        crear_sala()

        sala = self.client.get("/api/salas/").json()["results"][0]

        for campo in ["estado", "activa", "creador", "creada_en"]:
            self.assertNotIn(campo, sala)

    def test_detalle_de_sala_pendiente_no_existe(self, _geo):
        pendiente = crear_sala(estado="pendiente")

        respuesta = self.client.get(f"/api/salas/{pendiente.id}/")

        self.assertEqual(respuesta.status_code, 404)

    def test_sugerencias_solo_de_barrios_con_salas_aprobadas(self, _geo):
        crear_sala(barrio="Palermo")
        crear_sala(barrio="Paternal", estado="pendiente")

        respuesta = self.client.get("/barrios/", {"q": "pa"})

        self.assertEqual(respuesta.json(), ["Palermo"])

    def test_proponer_sala_ignora_campos_que_no_son_publicos(self, _geo):
        respuesta = self.client.post(
            "/api/salas/",
            {
                "nombre": "Sala Nueva",
                "direccion": "Gorriti 4000",
                "instagram": "salanueva",
                "precio": 2,
                "calificacion": 4,
                # Campos que el público NO puede elegir:
                "estado": "aprobada",
                "activa": False,
                "latitud": 1.0,
                "longitud": 1.0,
                "barrio": "Inventado",
            },
            content_type="application/json",
        )

        self.assertEqual(respuesta.status_code, 201)
        sala = Sala.objects.get(nombre="Sala Nueva")
        self.assertEqual(sala.estado, "pendiente")
        self.assertTrue(sala.activa)
        self.assertIsNone(sala.latitud)
        self.assertIsNone(sala.longitud)
        self.assertNotEqual(sala.barrio, "Inventado")
        self.assertEqual(sala.instagram, "salanueva")

    def test_orden_invalido_no_rompe_la_api(self, _geo):
        crear_sala()

        respuesta = self.client.get("/api/salas/", {"ordering": "campo_que_no_existe"})

        self.assertEqual(respuesta.status_code, 200)