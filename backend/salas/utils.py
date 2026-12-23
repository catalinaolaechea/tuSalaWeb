import json
import math
from collections import Counter
import unicodedata
from urllib.parse import urlencode
from urllib.request import urlopen

USIG_URL = "https://servicios.usig.buenosaires.gob.ar/normalizar/"
USIG_ESPERA = 10  
NOMBRES_DE_CABA = {"caba", "capital", "capital federal", "ciudad autonoma de buenos aires"}

def normalizar(texto):
    """'  Núñez ' -> 'nunez'. Sirve para comparar nombres sin mayúsculas ni tildes."""
    sin_tildes = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def punto_en_anillo(x, y, anillo):
    """True si el punto (x, y) está adentro del contorno [[x, y], ...].

    Traza una línea horizontal desde el punto y cuenta cuántas veces cruza el
    contorno: si es un número impar, está adentro ("ray casting").
    """
    adentro = False
    j = len(anillo) - 1
    for i in range(len(anillo)):
        xi, yi = anillo[i]
        xj, yj = anillo[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            adentro = not adentro
        j = i
    return adentro


def punto_en_multipoligono(x, y, multipoligono):
    """Igual que punto_en_anillo, para un contorno GeoJSON MultiPolygon (con huecos)."""
    for poligono in multipoligono:
        exterior, *huecos = poligono
        if punto_en_anillo(x, y, exterior) and not any(
            punto_en_anillo(x, y, hueco) for hueco in huecos
        ):
            return True
    return False

def consultar_usig(direccion):
    parametros = urlencode({"direccion": direccion, "geocodificar": "TRUE", "srid": 4326})
    try:
        with urlopen(f"{USIG_URL}?{parametros}", timeout=5) as respuesta:
            cuerpo = respuesta.read()
            charset = respuesta.headers.get_content_charset() or "utf-8"
    except OSError:
        return []
    try:
        texto = cuerpo.decode(charset)
    except (UnicodeDecodeError, LookupError):
        texto = cuerpo.decode("latin-1")

    try:
        return json.loads(texto).get("direccionesNormalizadas") or []
    except (ValueError, AttributeError):
        return []

def es_de_caba(texto):
    """True si el texto es "CABA" o el nombre de un barrio porteño ("Palermo")."""
    from .models import Barrio 

    clave = normalizar(texto)
    return clave in NOMBRES_DE_CABA or Barrio.buscar(clave) is not None


def obtener_datos_direccion(direccion):
    completa = direccion.strip()
    calle_y_altura, *resto = [parte.strip() for parte in completa.split(",")]
    resto = [parte for parte in resto if parte]

    if not resto or any(es_de_caba(parte) for parte in resto):
        intentos = [calle_y_altura]
    else:
        intentos = [completa, calle_y_altura]

    for texto in intentos:
        for resultado in consultar_usig(texto):
            coordenadas = resultado.get("coordenadas") or {}
            if coordenadas.get("x") is not None and coordenadas.get("y") is not None:
                return {
                    "lat": float(coordenadas["y"]),
                    "lng": float(coordenadas["x"]),
                    "localidad": resultado.get("nombre_localidad"),
                }

    return None

def calcular_centro(coordenadas):
    if not coordenadas:
        return None

    lat_prom = sum(c["lat"] for c in coordenadas) / len(coordenadas)
    lng_prom = sum(c["lng"] for c in coordenadas) / len(coordenadas)

    return {
        "lat": lat_prom,
        "lng": lng_prom
    }



MINIMO_OPINIONES = 3  


def resumir_valoraciones(valoraciones):
    """Resumen de una lista de valoraciones (ya filtradas: solo las aprobadas).

    {"promedio": 4.3, "cantidad": 7, "precio_mayoritario": 2, "pocas_opiniones": False}
    """
    estrellas = [v.calificacion for v in valoraciones if v.calificacion is not None]
    precios = [v.precio for v in valoraciones if v.precio is not None]

    promedio = round(sum(estrellas) / len(estrellas), 1) if estrellas else None

    precio_mayoritario = None
    if precios:
        votos = Counter(precios)  
        precio_mayoritario = min(votos, key=lambda precio: (-votos[precio], precio))

    return {
        "promedio": promedio,
        "cantidad": len(valoraciones),
        "precio_mayoritario": precio_mayoritario,
        "pocas_opiniones": len(valoraciones) < MINIMO_OPINIONES,
    }


RADIO_TIERRA_KM = 6371


def distancia_km(lat1, lng1, lat2, lng2):
    """Distancia en km entre dos puntos, siguiendo la curva de la Tierra (haversine)."""
    lat1, lng1, lat2, lng2 = map(math.radians, (lat1, lng1, lat2, lng2))
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * RADIO_TIERRA_KM * math.asin(math.sqrt(a))