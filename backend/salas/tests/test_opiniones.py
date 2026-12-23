"""Tests de opinar sobre una sala que ya existe y de buscar salas por nombre."""

from django.test import TestCase

from ..models import Valoracion
from .datos_de_prueba import crear_sala


class OpinarSobreSalaTests(TestCase):
    """POST /api/salas/<id>/valoraciones/"""

    def setUp(self):
        self.sala = crear_sala(nombre="Rocket")

    def opinar(self, sala_id=None, **datos):
        return self.client.post(
            f"/api/salas/{sala_id or self.sala.id}/valoraciones/",
            datos,
            content_type="application/json",
        )

    def test_crea_una_opinion_pendiente(self):
        respuesta = self.opinar(calificacion=4, precio=2)

        self.assertEqual(respuesta.status_code, 201)
        valoracion = self.sala.valoraciones.get()
        self.assertEqual((valoracion.calificacion, valoracion.precio), (4, 2))
        self.assertEqual(valoracion.estado, "pendiente")
        self.assertEqual(valoracion.origen, "formulario_web")

    def test_cuenta_en_el_promedio_recien_al_aprobarla(self):
        self.opinar(calificacion=4)

        antes = self.client.get(f"/api/salas/{self.sala.id}/").json()["resumen"]
        Valoracion.objects.update(estado="aprobada")
        despues = self.client.get(f"/api/salas/{self.sala.id}/").json()["resumen"]

        self.assertEqual(antes["cantidad"], 0)
        self.assertEqual((despues["cantidad"], despues["promedio"]), (1, 4.0))

    def test_alcanza_con_solo_estrellas_o_solo_precio(self):
        self.assertEqual(self.opinar(calificacion=5).status_code, 201)
        self.assertEqual(self.opinar(precio=1).status_code, 201)

    def test_sin_estrellas_ni_precio_se_rechaza(self):
        respuesta = self.opinar()

        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(Valoracion.objects.exists())

    def test_valores_fuera_de_rango_se_rechazan(self):
        self.assertEqual(self.opinar(calificacion=9).status_code, 400)
        self.assertEqual(self.opinar(precio=4).status_code, 400)

    def test_no_se_puede_opinar_sobre_una_sala_pendiente(self):
        pendiente = crear_sala(nombre="Sin revisar", estado="pendiente")

        respuesta = self.opinar(sala_id=pendiente.id, calificacion=5)

        self.assertEqual(respuesta.status_code, 404)

    def test_no_se_puede_elegir_el_estado(self):
        self.opinar(calificacion=5, estado="aprobada", origen="admin")

        valoracion = Valoracion.objects.get()
        self.assertEqual(valoracion.estado, "pendiente")
        self.assertEqual(valoracion.origen, "formulario_web")


class BuscarSalasPorNombreTests(TestCase):
    """GET /api/salas/buscar/?q=... (para el "¿Es alguna de estas?" del formulario)"""

    def buscar(self, q):
        return self.client.get("/api/salas/buscar/", {"q": q}).json()

    def test_encuentra_por_parte_del_nombre_sin_tildes_ni_mayusculas(self):
        crear_sala(nombre="El Sótano")

        resultado = self.buscar("SOTANO")

        self.assertEqual([s["nombre"] for s in resultado], ["El Sótano"])
        self.assertEqual(set(resultado[0]), {"id", "nombre", "direccion", "barrio"})

    def test_no_muestra_salas_pendientes(self):
        crear_sala(nombre="Rocket pendiente", estado="pendiente")

        self.assertEqual(self.buscar("rocket"), [])

    def test_con_menos_de_tres_letras_no_busca(self):
        crear_sala(nombre="El Fino")

        self.assertEqual(self.buscar("el"), [])

    def test_devuelve_como_mucho_cinco(self):
        for numero in range(7):
            crear_sala(nombre=f"Sala {numero}")

        self.assertEqual(len(self.buscar("sala")), 5)


class NombreDeLaSalaTests(TestCase):
    def test_la_sala_se_muestra_con_su_nombre(self):
        # En el admin, la lista de Valoraciones muestra la sala así
        self.assertEqual(str(crear_sala(nombre="Rocket")), "Rocket")