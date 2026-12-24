import re
from io import StringIO
from urllib.parse import unquote

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.mail import EmailMessage
from django.test import Client, TestCase

from salas.correo_consola import EmailBackend

API = "/_allauth/browser/v1"
EMAIL = "cata@ejemplo.com"
CONTRASENA = "banda-de-rock-2026"


class CuentasTests(TestCase):
    """Registro, ingreso y salida, tal como los usa el frontend."""

    def setUp(self):
        # allauth limita cuántos emails se mandan por dirección y lo anota en
        # la caché. Se vacía para que un test no le gaste el límite al otro.
        cache.clear()
        # Como el navegador: rechaza los pedidos sin token CSRF.
        self.client = Client(enforce_csrf_checks=True)
        # El frontend pide la configuración al cargar y así recibe la cookie
        # csrftoken, que después manda en el encabezado X-CSRFToken.
        self.client.get(f"{API}/config")

    def enviar(self, ruta, datos=None):
        token = self.client.cookies["csrftoken"].value
        # allauth manda los emails cuando se guarda todo en la base;
        # en los tests eso no pasa solo, así que lo forzamos.
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                f"{API}{ruta}",
                datos or {},
                content_type="application/json",
                HTTP_X_CSRFTOKEN=token,
            )

    def registrarse(self, email=EMAIL, contrasena=CONTRASENA):
        return self.enviar("/auth/signup", {"email": email, "password": contrasena})

    def clave_del_email(self, email):
        """Saca la clave del link que llega por email (lo que hace el frontend)."""
        link = re.search(r"http://localhost:5173/\S+/(\S+)", email.body)
        return unquote(link.group(1))

    def registrarse_y_verificar(self):
        self.registrarse()
        clave = self.clave_del_email(mail.outbox[-1])
        return self.enviar("/auth/email/verify", {"key": clave})

    def test_sin_sesion_no_hay_usuario(self):
        respuesta = self.client.get(f"{API}/auth/session")

        self.assertEqual(respuesta.status_code, 401)
        self.assertFalse(respuesta.json()["meta"]["is_authenticated"])

    def test_se_ingresa_con_email_sin_nombre_de_usuario(self):
        respuesta = self.client.get(f"{API}/config")

        self.assertEqual(respuesta.json()["data"]["account"]["login_methods"], ["email"])

    def test_registrarse_crea_la_cuenta_y_manda_email_de_verificacion(self):
        respuesta = self.registrarse()

        # Todavía no está logueado: falta confirmar el email.
        self.assertEqual(respuesta.status_code, 401)
        flujos = {f["id"]: f for f in respuesta.json()["data"]["flows"]}
        self.assertTrue(flujos["verify_email"]["is_pending"])
        self.assertTrue(get_user_model().objects.filter(email=EMAIL).exists())

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [EMAIL])
        self.assertIn("Confirmá tu email", mail.outbox[0].subject)
        self.assertIn("http://localhost:5173/verificar-email/", mail.outbox[0].body)

    def test_sin_verificar_no_puede_ingresar(self):
        self.registrarse()

        respuesta = self.enviar("/auth/login", {"email": EMAIL, "password": CONTRASENA})

        self.assertEqual(respuesta.status_code, 401)
        self.assertFalse(respuesta.json()["meta"]["is_authenticated"])

    def test_verificar_el_email_inicia_la_sesion(self):
        respuesta = self.registrarse_y_verificar()

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.json()["meta"]["is_authenticated"])

        sesion = self.client.get(f"{API}/auth/session")
        self.assertEqual(sesion.status_code, 200)
        self.assertEqual(sesion.json()["data"]["user"]["email"], EMAIL)

    def test_clave_de_verificacion_invalida(self):
        self.registrarse()

        respuesta = self.enviar("/auth/email/verify", {"key": "cualquier-cosa"})

        self.assertEqual(respuesta.status_code, 400)

    def test_ingresar_y_salir(self):
        self.registrarse_y_verificar()
        token = self.client.cookies["csrftoken"].value
        self.client.delete(f"{API}/auth/session", HTTP_X_CSRFTOKEN=token)

        ingreso = self.enviar("/auth/login", {"email": EMAIL, "password": CONTRASENA})
        self.assertEqual(ingreso.status_code, 200)
        self.assertTrue(ingreso.json()["meta"]["is_authenticated"])

        token = self.client.cookies["csrftoken"].value
        salida = self.client.delete(f"{API}/auth/session", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(salida.status_code, 401)
        self.assertEqual(self.client.get(f"{API}/auth/session").status_code, 401)

    def test_contrasena_incorrecta(self):
        self.registrarse_y_verificar()
        token = self.client.cookies["csrftoken"].value
        self.client.delete(f"{API}/auth/session", HTTP_X_CSRFTOKEN=token)

        respuesta = self.enviar("/auth/login", {"email": EMAIL, "password": "otra-cosa-123"})

        self.assertEqual(respuesta.status_code, 400)

    def test_contrasena_corta_o_comun(self):
        respuesta = self.registrarse(contrasena="1234")

        self.assertEqual(respuesta.status_code, 400)
        codigos = {e["code"] for e in respuesta.json()["errors"]}
        self.assertIn("password_too_short", codigos)
        self.assertFalse(get_user_model().objects.exists())

    def test_email_repetido_no_crea_otra_cuenta(self):
        self.registrarse()

        # No dice "ese email ya existe" para no revelar quién tiene cuenta:
        # responde igual que siempre y le avisa por email al dueño.
        respuesta = self.registrarse()

        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(get_user_model().objects.filter(email=EMAIL).count(), 1)

    def test_recuperar_contrasena(self):
        self.registrarse_y_verificar()
        token = self.client.cookies["csrftoken"].value
        self.client.delete(f"{API}/auth/session", HTTP_X_CSRFTOKEN=token)

        pedido = self.enviar("/auth/password/request", {"email": EMAIL})
        self.assertEqual(pedido.status_code, 200)
        email = mail.outbox[-1]
        self.assertIn("Cambiá tu contraseña", email.subject)
        self.assertIn("http://localhost:5173/nueva-contrasena/", email.body)

        nueva = "otra-banda-2027"
        cambio = self.enviar(
            "/auth/password/reset",
            {"key": self.clave_del_email(email), "password": nueva},
        )
        # Cambia la contraseña pero no inicia sesión: hay que ingresar con la nueva.
        self.assertEqual(cambio.status_code, 401)

        token = self.client.cookies["csrftoken"].value
        self.client.delete(f"{API}/auth/session", HTTP_X_CSRFTOKEN=token)
        ingreso = self.enviar("/auth/login", {"email": EMAIL, "password": nueva})
        self.assertEqual(ingreso.status_code, 200)

    def test_sin_token_csrf_se_rechaza(self):
        respuesta = self.client.post(
            f"{API}/auth/signup",
            {"email": EMAIL, "password": CONTRASENA},
            content_type="application/json",
        )

        self.assertEqual(respuesta.status_code, 403)


class CorsConSesionTests(TestCase):
    def test_el_frontend_puede_mandar_la_cookie_de_sesion(self):
        respuesta = self.client.options(
            f"{API}/auth/login",
            HTTP_ORIGIN="http://localhost:5173",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,x-csrftoken",
        )

        self.assertEqual(
            respuesta["Access-Control-Allow-Origin"], "http://localhost:5173"
        )
        self.assertEqual(respuesta["Access-Control-Allow-Credentials"], "true")
        self.assertIn("x-csrftoken", respuesta["Access-Control-Allow-Headers"])


class CorreoEnConsolaTests(TestCase):
    def test_muestra_el_email_legible(self):
        salida = StringIO()
        link = "http://localhost:5173/verificar-email/" + "x" * 90
        EmailBackend(stream=salida).send_messages(
            [EmailMessage("Confirmá tu email", f"Entrá acá:\n{link}", to=[EMAIL])]
        )

        texto = salida.getvalue()
        self.assertIn(f"Para: {EMAIL}", texto)
        self.assertIn("Asunto: Confirmá tu email", texto)
        # El link entero en una sola línea, para poder copiarlo.
        self.assertIn(link, texto.splitlines())