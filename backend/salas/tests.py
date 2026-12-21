import importlib
import io
import os
import tempfile
from unittest.mock import MagicMock, patch

from django.apps import apps
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.utils import timezone

from .models import Barrio, Sala, Valoracion
from .utils import consultar_usig, obtener_datos_direccion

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

    def test_sugerencias_no_muestran_barrios_inventados_de_salas_pendientes(self, _geo):
        crear_sala(barrio="Barrio Inventado", estado="pendiente")

        respuesta = self.client.get("/barrios/", {"q": "inventado"})

        self.assertEqual(respuesta.json(), [])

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



# Si algo llamara a una API externa, este reemplazo hace fallar el test.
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


class MigracionValoracionesTests(TestCase):
    """La migración 0007 pasa el precio y las estrellas de cada sala a su primera Valoracion."""

    def correr_migracion(self):
        migracion = importlib.import_module("salas.migrations.0007_pasar_opiniones_a_valoraciones")
        migracion.pasar_opiniones_a_valoraciones(apps, None)

    def test_crea_una_valoracion_por_sala_con_opinion(self):
        con_opinion = crear_sala(nombre="Con opinión", precio=2, calificacion=4)
        crear_sala(nombre="Sin opinión")

        self.correr_migracion()

        self.assertEqual(Valoracion.objects.count(), 1)
        valoracion = Valoracion.objects.get()
        self.assertEqual(valoracion.sala, con_opinion)
        self.assertEqual((valoracion.precio, valoracion.calificacion), (2, 4))
        self.assertEqual(valoracion.origen, "carga_inicial")
        self.assertEqual(valoracion.creada_en, con_opinion.creada_en)

    def test_la_valoracion_copia_el_estado_de_la_sala(self):
        crear_sala(nombre="Aprobada", calificacion=5)
        crear_sala(nombre="Pendiente", calificacion=3, estado="pendiente")

        self.correr_migracion()

        estados = {v.sala.nombre: v.estado for v in Valoracion.objects.all()}
        self.assertEqual(estados, {"Aprobada": "aprobada", "Pendiente": "pendiente"})


@patch("salas.models.obtener_datos_direccion", return_value=None)
class ProponerSalaConValoracionTests(TestCase):
    """El formulario de la web guarda el precio y las estrellas como una Valoracion."""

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
        # La opinión ya no se guarda dentro de la sala
        self.assertIsNone(sala.precio)
        self.assertIsNone(sala.calificacion)

    def test_sin_precio_ni_estrellas_no_crea_valoracion(self, _geo):
        self.proponer(precio=None, calificacion=None)

        self.assertFalse(Valoracion.objects.exists())

    def test_estrellas_fuera_de_rango_se_rechazan(self, _geo):
        respuesta = self.proponer(calificacion=9)

        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(Sala.objects.exists())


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

    

# Respuestas reales de la API de la Ciudad (USIG), recortadas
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

    

CSV_FORMULARIO = """Marca temporal,Nombre de la sala  ,Red social de contacto (wpp/instagram/facebook),"Ubicación precisa (ej:  Parana 673 caba, San Nicolas)",Precio ,Calificación (por comodidad/sonido/recepción/cuidado/etc)
19/03/2025 2:35:29,El Fino,@teatroelfino @elfinojazzclub,Parana 673 caba,$$ (precio medio),4
13/04/2025 22:12:15,el refugio,11 6282 8553,av Olazabal 2425,$$$(precio altos),5
13/04/2025 22:23:46,,,"ensenada 186, Flores",$$ (precio medio),4
"""


@patch("salas.models.obtener_datos_direccion", return_value=None)
class ImportarFormularioTests(TestCase):
    """python manage.py importar_formulario respuestas.csv"""

    def importar(self, contenido=CSV_FORMULARIO):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8"
        ) as archivo:
            archivo.write(contenido)
        self.addCleanup(os.remove, archivo.name)

        salida = io.StringIO()
        call_command("importar_formulario", archivo.name, stdout=salida)
        return salida.getvalue()

    def test_crea_salas_nuevas_con_su_valoracion_pendientes(self, _geo):
        self.importar()

        self.assertEqual(Sala.objects.count(), 2)
        fino = Sala.objects.get(nombre="El Fino")
        self.assertEqual(fino.estado, "pendiente")
        self.assertEqual(fino.instagram, "teatroelfino")

        valoracion = fino.valoraciones.get()
        self.assertEqual((valoracion.precio, valoracion.calificacion), (2, 4))
        self.assertEqual(valoracion.estado, "pendiente")
        self.assertEqual(valoracion.origen, "formulario_google")
        self.assertEqual(valoracion.referencia_externa, "google:19/03/2025 2:35:29")

        fecha_local = timezone.localtime(valoracion.creada_en)
        self.assertEqual(
            (fecha_local.year, fecha_local.month, fecha_local.day, fecha_local.hour),
            (2025, 3, 19, 2),
        )

    def test_telefono_va_a_whatsapp(self, _geo):
        self.importar()

        refugio = Sala.objects.get(nombre="el refugio")
        self.assertEqual(refugio.telefono_whatsapp, "1162828553")
        self.assertIsNone(refugio.instagram)

    def test_saltea_filas_sin_nombre_y_lo_avisa(self, _geo):
        salida = self.importar()

        self.assertFalse(Sala.objects.filter(direccion__icontains="ensenada").exists())
        self.assertIn("fila 4", salida)
        self.assertIn("sin nombre", salida)

    def test_sala_que_ya_existe_suma_una_opinion(self, _geo):
        # Mismo nombre, distinto uso de mayúsculas y tildes
        existente = crear_sala(nombre="EL FINO", direccion="Paraná 673")

        self.importar()

        self.assertEqual(Sala.objects.filter(nombre__iexact="el fino").count(), 1)
        self.assertEqual(existente.valoraciones.count(), 1)

    def test_vincula_la_opinion_de_carga_inicial_en_lugar_de_duplicarla(self, _geo):
        # Así quedaron las salas después de la migración 0007
        existente = crear_sala(nombre="El Fino", direccion="Parana 673 caba")
        inicial = Valoracion.objects.create(
            sala=existente, precio=2, calificacion=4, estado="aprobada", origen="carga_inicial"
        )

        salida = self.importar()

        inicial.refresh_from_db()
        self.assertEqual(existente.valoraciones.count(), 1)
        self.assertEqual(inicial.origen, "formulario_google")
        self.assertEqual(inicial.referencia_externa, "google:19/03/2025 2:35:29")
        self.assertEqual(inicial.estado, "aprobada")  # no pierde la aprobación
        self.assertIn("vinculadas", salida)

    def test_correrlo_dos_veces_no_duplica(self, _geo):
        self.importar()
        segunda = self.importar()

        self.assertEqual(Sala.objects.count(), 2)
        self.assertEqual(Valoracion.objects.count(), 2)
        self.assertIn("ya importada", segunda)

    def test_csv_con_columnas_que_faltan_da_error_claro(self, _geo):
        with self.assertRaisesMessage(CommandError, "No encontré la columna"):
            self.importar("Marca temporal,Otra cosa\n19/03/2025 2:35:29,algo\n")