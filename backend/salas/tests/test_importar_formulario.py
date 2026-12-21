"""Tests del comando importar_formulario."""

import io
import os
import tempfile
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase
from django.utils import timezone

from ..models import Sala, Valoracion
from .datos_de_prueba import crear_sala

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