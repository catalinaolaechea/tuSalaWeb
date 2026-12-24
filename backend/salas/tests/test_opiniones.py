"""Tests de opinar sobre una sala que ya existe y de buscar salas por nombre."""

from django.db import IntegrityError
from django.test import Client, TestCase

from ..models import Valoracion
from .datos_de_prueba import crear_sala, crear_usuario

class OpinarSobreSalaTests(TestCase):
    """POST /api/salas/<id>/valoraciones/"""

    def setUp(self):
        self.sala = crear_sala(nombre="Rocket")
        self.usuario = crear_usuario()
        self.client.force_login(self.usuario)

    def opinar(self, sala_id=None, **datos):
        return self.client.post(
            f"/api/salas/{sala_id or self.sala.id}/valoraciones/",
            datos,
            content_type="application/json",
        )

    def resumen(self):
        return self.client.get(f"/api/salas/{self.sala.id}/").json()["resumen"]

    def test_crea_una_opinion_publicada_a_nombre_del_usuario(self):
        respuesta = self.opinar(calificacion=4, precio=2)

        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.json()["mensaje"], "¡Listo! Tu opinión ya está publicada.")
        valoracion = self.sala.valoraciones.get()
        self.assertEqual((valoracion.calificacion, valoracion.precio), (4, 2))
        self.assertEqual(valoracion.estado, "aprobada")
        self.assertEqual(valoracion.origen, "formulario_web")
        self.assertEqual(valoracion.usuario, self.usuario)

    def test_cuenta_en_el_promedio_enseguida(self):
        self.opinar(calificacion=4)

        resumen = self.resumen()
        self.assertEqual((resumen["cantidad"], resumen["promedio"]), (1, 4.0))

    def test_opinar_de_nuevo_edita_la_opinion(self):
        self.opinar(calificacion=2, precio=3)

        respuesta = self.opinar(calificacion=5, precio=1)

        self.assertEqual(respuesta.status_code, 200)
        valoracion = self.sala.valoraciones.get()
        self.assertEqual((valoracion.calificacion, valoracion.precio), (5, 1))
        self.assertEqual(self.resumen()["promedio"], 5.0)

    def test_cada_usuario_tiene_su_propia_opinion(self):
        self.opinar(calificacion=2)
        self.client.force_login(crear_usuario("otra@ejemplo.com"))
        self.opinar(calificacion=4)

        resumen = self.resumen()
        self.assertEqual((resumen["cantidad"], resumen["promedio"]), (2, 3.0))

    def test_la_base_no_deja_dos_opiniones_del_mismo_usuario(self):
        Valoracion.objects.create(sala=self.sala, usuario=self.usuario, calificacion=3)

        with self.assertRaises(IntegrityError):
            Valoracion.objects.create(sala=self.sala, usuario=self.usuario, calificacion=4)

    def test_las_opiniones_viejas_sin_usuario_siguen_contando(self):
        Valoracion.objects.create(
            sala=self.sala, calificacion=2, estado="aprobada", origen="formulario_google"
        )
        Valoracion.objects.create(
            sala=self.sala, calificacion=3, estado="aprobada", origen="formulario_google"
        )

        self.opinar(calificacion=4)

        resumen = self.resumen()
        self.assertEqual((resumen["cantidad"], resumen["promedio"]), (3, 3.0))

    def test_sin_login_no_se_puede_opinar(self):
        self.client.logout()

        respuesta = self.opinar(calificacion=5)

        self.assertIn(respuesta.status_code, (401, 403))
        self.assertEqual(respuesta.json()["detail"], "Ingresá a tu cuenta para poder participar.")
        self.assertFalse(Valoracion.objects.exists())

    def test_con_sesion_hace_falta_el_token_csrf(self):
        # Como el navegador. El frontend tiene que mandar el encabezado
        # X-CSRFToken con el valor de la cookie csrftoken.
        navegador = Client(enforce_csrf_checks=True)
        navegador.force_login(self.usuario)
        url = f"/api/salas/{self.sala.id}/valoraciones/"

        sin_token = navegador.post(url, {"calificacion": 5}, content_type="application/json")
        navegador.get("/_allauth/browser/v1/config")  # deja la cookie csrftoken
        con_token = navegador.post(
            url,
            {"calificacion": 5},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=navegador.cookies["csrftoken"].value,
        )

        self.assertEqual(sin_token.status_code, 403)
        self.assertEqual(con_token.status_code, 201)

    def test_sin_email_verificado_no_se_puede_opinar(self):
        self.client.force_login(crear_usuario("nueva@ejemplo.com", verificado=False))

        respuesta = self.opinar(calificacion=5)

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()["detail"], "Verificá tu email para poder participar.")
        self.assertFalse(Valoracion.objects.exists())

    def test_alcanza_con_solo_estrellas_o_solo_precio(self):
        self.assertEqual(self.opinar(calificacion=5).status_code, 201)
        self.client.force_login(crear_usuario("otra@ejemplo.com"))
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

    def test_no_se_puede_elegir_el_estado_ni_el_usuario(self):
        otro = crear_usuario("otro@ejemplo.com")

        self.opinar(calificacion=5, estado="rechazada", origen="admin", usuario=otro.id)

        valoracion = Valoracion.objects.get()
        self.assertEqual(valoracion.estado, "aprobada")
        self.assertEqual(valoracion.origen, "formulario_web")
        self.assertEqual(valoracion.usuario, self.usuario)


class MiValoracionTests(TestCase):
    """GET /api/salas/<id>/mi-valoracion/"""

    def setUp(self):
        self.sala = crear_sala(nombre="Rocket")
        self.usuario = crear_usuario()
        self.client.force_login(self.usuario)

    def mi_valoracion(self):
        return self.client.get(f"/api/salas/{self.sala.id}/mi-valoracion/")

    def test_si_no_opino_devuelve_null(self):
        respuesta = self.mi_valoracion()

        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.json()["valoracion"])

    def test_devuelve_su_opinion(self):
        Valoracion.objects.create(sala=self.sala, usuario=self.usuario, calificacion=4, precio=2)

        respuesta = self.mi_valoracion()

        self.assertEqual(respuesta.json()["valoracion"], {"precio": 2, "calificacion": 4})

    def test_no_muestra_la_opinion_de_otro(self):
        Valoracion.objects.create(
            sala=self.sala, usuario=crear_usuario("otra@ejemplo.com"), calificacion=1
        )

        self.assertIsNone(self.mi_valoracion().json()["valoracion"])

    def test_sin_login_no_se_puede_consultar(self):
        self.client.logout()

        self.assertIn(self.mi_valoracion().status_code, (401, 403))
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