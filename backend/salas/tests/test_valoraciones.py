"""Tests del modelo Valoracion, su migración y el formulario web."""

from types import SimpleNamespace
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase

from ..models import Sala, Valoracion
from ..utils import resumir_valoraciones
from .datos_de_prueba import crear_sala, crear_usuario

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

@patch("salas.models.obtener_datos_direccion", return_value=None)
class ProponerSalaConValoracionTests(TestCase):
    """El formulario de la web guarda el precio y las estrellas como una Valoracion."""

    def setUp(self):
        self.usuario = crear_usuario()
        self.client.force_login(self.usuario)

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

    def test_la_sala_y_su_opinion_quedan_a_nombre_de_quien_la_propone(self, _geo):
        self.proponer(precio=2, calificacion=4)

        sala = Sala.objects.get(nombre="Sala Nueva")
        self.assertEqual(sala.creador, self.usuario)
        self.assertEqual(sala.valoraciones.get().usuario, self.usuario)

    def test_sin_login_no_se_puede_proponer(self, _geo):
        self.client.logout()

        respuesta = self.proponer(precio=2)

        self.assertIn(respuesta.status_code, (401, 403))
        self.assertFalse(Sala.objects.exists())

    def test_sin_email_verificado_no_se_puede_proponer(self, _geo):
        self.client.force_login(crear_usuario("nueva@ejemplo.com", verificado=False))

        respuesta = self.proponer(precio=2)

        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Sala.objects.exists())

    def test_sin_login_se_puede_ver_el_listado(self, _geo):
        crear_sala(nombre="Rocket")
        self.client.logout()

        respuesta = self.client.get("/api/salas/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["count"], 1)

    def test_sin_precio_ni_estrellas_no_crea_valoracion(self, _geo):
        self.proponer(precio=None, calificacion=None)

        self.assertFalse(Valoracion.objects.exists())

    def test_estrellas_fuera_de_rango_se_rechazan(self, _geo):
        respuesta = self.proponer(calificacion=9)

        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(Sala.objects.exists())



def opiniones(*pares):
    """opiniones((4, 2), (5, None)) -> valoraciones de mentira: (estrellas, precio)."""
    return [SimpleNamespace(calificacion=c, precio=p) for c, p in pares]


class ResumirValoracionesTests(TestCase):
    """El resumen que muestra la web, calculado con las opiniones aprobadas."""

    def test_promedio_y_cantidad(self):
        resumen = resumir_valoraciones(opiniones((4, 2), (5, 2), (4, 3)))

        self.assertEqual(resumen["promedio"], 4.3)  # 13 / 3, con un decimal
        self.assertEqual(resumen["cantidad"], 3)
        self.assertFalse(resumen["pocas_opiniones"])

    def test_precio_de_la_mayoria(self):
        resumen = resumir_valoraciones(opiniones((4, 2), (5, 2), (3, 3)))

        self.assertEqual(resumen["precio_mayoritario"], 2)

    def test_empate_de_precio_gana_el_mas_barato(self):
        resumen = resumir_valoraciones(opiniones((4, 1), (5, 3)))

        self.assertEqual(resumen["precio_mayoritario"], 1)

    def test_opiniones_sin_estrellas_o_sin_precio(self):
        resumen = resumir_valoraciones(opiniones((None, 2), (5, None)))

        self.assertEqual(resumen["promedio"], 5.0)
        self.assertEqual(resumen["precio_mayoritario"], 2)
        self.assertEqual(resumen["cantidad"], 2)

    def test_sin_opiniones(self):
        resumen = resumir_valoraciones([])

        self.assertEqual(
            resumen,
            {"promedio": None, "cantidad": 0, "precio_mayoritario": None, "pocas_opiniones": True},
        )

    def test_menos_de_tres_son_pocas(self):
        self.assertTrue(resumir_valoraciones(opiniones((5, 1), (5, 1)))["pocas_opiniones"])


class ResumenEnLaApiTests(TestCase):
    """La API devuelve el resumen de cada sala, contando solo las opiniones aprobadas."""

    def setUp(self):
        self.sala = crear_sala(nombre="Rocket")
        for estrellas, precio, estado in [(4, 2, "aprobada"), (5, 2, "aprobada"), (1, 3, "pendiente")]:
            Valoracion.objects.create(
                sala=self.sala, calificacion=estrellas, precio=precio, estado=estado
            )

    def test_detalle_tiene_el_resumen(self):
        datos = self.client.get(f"/api/salas/{self.sala.id}/").json()

        self.assertEqual(
            datos["resumen"],
            {"promedio": 4.5, "cantidad": 2, "precio_mayoritario": 2, "pocas_opiniones": True},
        )

    def test_ya_no_devuelve_los_campos_viejos(self):
        # Desde el #23 el frontend usa solo el resumen
        datos = self.client.get(f"/api/salas/{self.sala.id}/").json()

        self.assertNotIn("calificacion", datos)
        self.assertNotIn("precio", datos) 

    def test_listas_de_salas_tienen_el_resumen(self):
        por_barrio = self.client.get("/salas/", {"barrio": "Almagro"}).json()["salas"][0]
        listado = self.client.get("/api/salas/").json()["results"][0]

        self.assertEqual(por_barrio["resumen"]["cantidad"], 2)
        self.assertEqual(listado["resumen"]["cantidad"], 2)

    def test_las_opiniones_se_cargan_sin_una_consulta_por_sala(self):
        for numero in range(5):
            otra = crear_sala(nombre=f"Sala {numero}")
            Valoracion.objects.create(sala=otra, calificacion=3, estado="aprobada")

        # 1 del barrio + 1 de salas + 1 de todas sus opiniones (no 1 por cada sala)
        with self.assertNumQueries(3):
            self.client.get("/salas/", {"barrio": "Almagro"})

    def test_ordenar_por_promedio(self):
        crear_sala(nombre="Sin opiniones")
        mejor = crear_sala(nombre="Mejor")
        Valoracion.objects.create(sala=mejor, calificacion=5, estado="aprobada")

        resultados = self.client.get("/api/salas/", {"ordering": "-promedio"}).json()["results"]

        # Las que no tienen opiniones van al final
        self.assertEqual([s["nombre"] for s in resultados], ["Mejor", "Rocket", "Sin opiniones"])

    def test_filtrar_por_estrellas_minimas_y_precio(self):
        barata = crear_sala(nombre="Barata")
        Valoracion.objects.create(sala=barata, calificacion=3, precio=1, estado="aprobada")

        con_cuatro = self.client.get("/api/salas/", {"calificacion": 4}).json()["results"]
        baratas = self.client.get("/api/salas/", {"precio": 1}).json()["results"]

        self.assertEqual([s["nombre"] for s in con_cuatro], ["Rocket"])
        self.assertEqual([s["nombre"] for s in baratas], ["Barata"])
