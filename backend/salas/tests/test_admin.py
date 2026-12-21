"""Tests del panel de administración."""

from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from ..models import Sala, Valoracion
from .datos_de_prueba import crear_sala

@patch("salas.models.obtener_datos_direccion", return_value=None)
class AdminTests(TestCase):
    """Aprobar una sala sin barrio muestra un mensaje en vez de un error 500."""

    def setUp(self):
        self.admin = User.objects.create_superuser("admin", "admin@test.com", "clave")
        self.client.force_login(self.admin)

    def datos_formulario(self, **cambios):
        datos = {
            "nombre": "Sala Admin",
            "direccion": "Gorriti 4000",
            "barrio": "",
            "latitud": "-34.58",
            "longitud": "-58.43",
            "estado": "aprobada",
            "activa": "on",
            "valoraciones-TOTAL_FORMS": "0",
            "valoraciones-INITIAL_FORMS": "0",
        }
        datos.update(cambios)
        return datos

    def test_aprobar_sin_barrio_muestra_mensaje(self, _geo):
        respuesta = self.client.post("/admin/salas/sala/add/", self.datos_formulario())

        self.assertEqual(respuesta.status_code, 200)  # vuelve al formulario
        self.assertContains(respuesta, "Completá el barrio antes de aprobar la sala")
        self.assertFalse(Sala.objects.exists())

    def test_aprobar_con_barrio_guarda(self, _geo):
        respuesta = self.client.post(
            "/admin/salas/sala/add/", self.datos_formulario(barrio="Palermo")
        )

        self.assertEqual(respuesta.status_code, 302)  # redirige a la lista
        self.assertEqual(Sala.objects.get().estado, "aprobada")

    def test_pendiente_sin_barrio_se_puede_guardar(self, _geo):
        respuesta = self.client.post(
            "/admin/salas/sala/add/", self.datos_formulario(estado="pendiente")
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(Sala.objects.exists())

@patch("salas.models.obtener_datos_direccion", return_value=None)
class AdminListaTests(TestCase):
    """La lista del admin sirve para revisar y aprobar salas rápido."""

    def setUp(self):
        self.admin = User.objects.create_superuser("admin", "admin@test.com", "clave")
        self.client.force_login(self.admin)

    def aplicar_accion(self, accion, salas):
        return self.client.post(
            "/admin/salas/sala/",
            {"action": accion, "_selected_action": [s.id for s in salas]},
            follow=True,
        )

    def test_lista_muestra_columnas_y_filtros(self, _geo):
        crear_sala(nombre="Sala Lista", barrio="Palermo")

        respuesta = self.client.get("/admin/salas/sala/")

        self.assertContains(respuesta, "Sala Lista")
        self.assertContains(respuesta, "Palermo")
        self.assertContains(respuesta, "column-estado")
        self.assertContains(respuesta, "column-ubicada")
        self.assertContains(respuesta, "?estado__exact=pendiente")

    def test_pendientes_aparecen_primero(self, _geo):
        crear_sala(nombre="A Aprobada", estado="aprobada")
        crear_sala(nombre="Z Pendiente", estado="pendiente")

        respuesta = self.client.get("/admin/salas/sala/")
        nombres = [s.nombre for s in respuesta.context["cl"].result_list]

        self.assertEqual(nombres[0], "Z Pendiente")

    def test_buscar_por_nombre_o_direccion(self, _geo):
        crear_sala(nombre="Rocket", direccion="Bacacay 1723")
        crear_sala(nombre="Gallo", direccion="Gallo 136")

        respuesta = self.client.get("/admin/salas/sala/", {"q": "bacacay"})
        nombres = [s.nombre for s in respuesta.context["cl"].result_list]

        self.assertEqual(nombres, ["Rocket"])

    def test_aprobar_varias_juntas(self, _geo):
        salas = [
            crear_sala(nombre="Uno", estado="pendiente"),
            crear_sala(nombre="Dos", estado="pendiente"),
        ]

        self.aplicar_accion("aprobar_salas", salas)

        self.assertEqual(Sala.objects.filter(estado="aprobada").count(), 2)

    def test_aprobar_no_aprueba_las_que_no_tienen_barrio(self, _geo):
        con_barrio = crear_sala(nombre="Con barrio", estado="pendiente")
        sin_barrio = crear_sala(nombre="Sin barrio", barrio="", latitud=None, longitud=None, estado="pendiente")

        respuesta = self.aplicar_accion("aprobar_salas", [con_barrio, sin_barrio])

        con_barrio.refresh_from_db()
        sin_barrio.refresh_from_db()
        self.assertEqual(con_barrio.estado, "aprobada")
        self.assertEqual(sin_barrio.estado, "pendiente")
        self.assertContains(respuesta, "Sin barrio")  # avisa cuál quedó afuera

    def test_rechazar_varias_juntas(self, _geo):
        salas = [crear_sala(nombre="Uno"), crear_sala(nombre="Dos")]

        self.aplicar_accion("rechazar_salas", salas)

        self.assertEqual(Sala.objects.filter(estado="rechazada").count(), 2)

@patch("salas.models.obtener_datos_direccion", return_value=None)
class AdminValoracionesTests(TestCase):
    """En el admin se ven y se revisan las valoraciones de cada sala."""

    def setUp(self):
        self.client.force_login(
            User.objects.create_superuser("admin", "admin@test.com", "clave")
        )

    def test_lista_de_salas_muestra_promedio_de_aprobadas(self, _geo):
        sala = crear_sala(nombre="Promedio")
        Valoracion.objects.create(sala=sala, calificacion=4, estado="aprobada")
        Valoracion.objects.create(sala=sala, calificacion=5, estado="aprobada")
        Valoracion.objects.create(sala=sala, calificacion=1, estado="pendiente")

        respuesta = self.client.get("/admin/salas/sala/")
        fila = respuesta.context["cl"].result_list[0]

        self.assertEqual(fila.promedio, 4.5)
        self.assertEqual(fila.cantidad_opiniones, 2)
        self.assertEqual(fila.opiniones_por_revisar, 1)

    def test_ficha_de_sala_muestra_sus_valoraciones(self, _geo):
        sala = crear_sala()
        Valoracion.objects.create(sala=sala, calificacion=4)

        respuesta = self.client.get(f"/admin/salas/sala/{sala.id}/change/")

        self.assertContains(respuesta, "valoraciones-0-calificacion")

    def test_aprobar_sala_aprueba_tambien_sus_valoraciones_pendientes(self, _geo):
        sala = crear_sala(estado="pendiente")
        Valoracion.objects.create(sala=sala, calificacion=4, origen="formulario_web")

        self.client.post(
            "/admin/salas/sala/",
            {"action": "aprobar_salas", "_selected_action": [sala.id]},
        )

        self.assertEqual(sala.valoraciones.get().estado, "aprobada")

    def test_aprobar_valoraciones_desde_su_lista(self, _geo):
        sala = crear_sala()
        valoraciones = [
            Valoracion.objects.create(sala=sala, calificacion=4),
            Valoracion.objects.create(sala=sala, calificacion=2),
        ]

        self.client.post(
            "/admin/salas/valoracion/",
            {"action": "aprobar_valoraciones", "_selected_action": [v.id for v in valoraciones]},
        )

        self.assertEqual(Valoracion.objects.filter(estado="aprobada").count(), 2)

