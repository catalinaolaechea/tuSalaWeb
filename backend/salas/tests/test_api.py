"""Tests de la API pública: qué salas se muestran y qué datos se aceptan."""

from unittest.mock import patch

from django.test import TestCase

from ..models import Sala
from .datos_de_prueba import crear_sala, crear_usuario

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

    def test_sugerencias_no_muestran_barrios_inventados_de_salas_pendientes(self, _geo):
        crear_sala(barrio="Barrio Inventado", estado="pendiente")

        respuesta = self.client.get("/barrios/", {"q": "inventado"})

        self.assertEqual(respuesta.json(), [])

    def test_proponer_sala_ignora_campos_que_no_son_publicos(self, _geo):
        self.client.force_login(crear_usuario())
        otro = crear_usuario("otro@ejemplo.com")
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
                "creador": otro.id,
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
        self.assertNotEqual(sala.creador, otro)
    
    def test_orden_invalido_no_rompe_la_api(self, _geo):
        crear_sala()

        respuesta = self.client.get("/api/salas/", {"ordering": "campo_que_no_existe"})

        self.assertEqual(respuesta.status_code, 200)


