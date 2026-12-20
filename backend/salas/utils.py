import unicodedata

from geopy.geocoders import Nominatim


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

def construir_direccion(direccion, barrio):
    if barrio:
        return f"{direccion}, {barrio}"
    return direccion

## de una dirección
def obtener_datos_direccion(direccion):
    geolocator = Nominatim(user_agent="tuSalaWeb")

    try:
        location = geolocator.geocode(
            f"{direccion}, Buenos Aires, Argentina",
            addressdetails=True
        )

        if location:
            address = location.raw.get("address", {})

            barrio = (
                address.get("suburb")
                or address.get("neighbourhood")
                or address.get("city_district")
            )

            return {
                "lat": location.latitude,
                "lng": location.longitude,
                "barrio": barrio
            }

    except:
        pass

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
