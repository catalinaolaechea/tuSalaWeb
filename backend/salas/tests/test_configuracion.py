"""Tests de instalación y configuración (CORS, variables de entorno)."""

from django.test import TestCase
from .datos_de_prueba import crear_sala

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


