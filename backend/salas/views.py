from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from .serializers import SalaPropuestaSerializer, SalaSerializer, ValoracionPropuestaSerializer
from .utils import calcular_centro, normalizar
from .models import Barrio, Sala , Valoracion
from django.db.models import Avg, Count, F, Prefetch, Q
from .utils import calcular_centro, distancia_km, normalizar, obtener_datos_direccion

CENTRO_CABA = {
    "lat": -34.6037,
    "lng": -58.3816
}


ORDENES_PERMITIDOS = {
    "nombre": "nombre",
    "-nombre": "-nombre",
    "promedio": F("promedio").asc(nulls_last=True),
    "-promedio": F("promedio").desc(nulls_last=True),
    "opiniones": "cantidad_opiniones",
    "-opiniones": "-cantidad_opiniones",
    "creada_en": "creada_en",
    "-creada_en": "-creada_en",
}

CANTIDAD_CERCANAS = 5


def salas_cercanas(centro):
    ubicadas = [s for s in salas_publicas() if s.latitud is not None and s.longitud is not None]
    for sala in ubicadas:
        sala.distancia = distancia_km(centro["lat"], centro["lng"], sala.latitud, sala.longitud)
    ubicadas.sort(key=lambda sala: sala.distancia)

    cercanas = []
    for sala in ubicadas[:CANTIDAD_CERCANAS]:
        datos = SalaSerializer(sala).data
        datos["distancia_km"] = round(sala.distancia, 1)
        cercanas.append(datos)
    return cercanas

def salas_publicas():
    return Sala.objects.filter(activa=True, estado="aprobada").prefetch_related(
        Prefetch(
            "valoraciones",
            queryset=Valoracion.objects.filter(estado="aprobada"),
            to_attr="valoraciones_aprobadas",
        )
    )

## en la pagina los usuarios solo pueden ver las salas aprobadas por el administrador
@api_view(['GET', 'POST'])
def lista_salas(request):
    if request.method == 'GET':
        aprobadas = Q(valoraciones__estado="aprobada")
        salas = salas_publicas().annotate(
            promedio=Avg("valoraciones__calificacion", filter=aprobadas),
            cantidad_opiniones=Count("valoraciones", filter=aprobadas),
        )

        barrio = request.GET.get('barrio')
        precio = request.GET.get('precio')
        calificacion = request.GET.get('calificacion')

        ## FILTROS
        if barrio:
            salas = salas.filter(barrio__iexact=barrio)

        if calificacion:
            salas = salas.filter(promedio__gte=calificacion)

        # ORDENAMIENTO
        ordering = request.GET.get('ordering')
        salas = salas.order_by(ORDENES_PERMITIDOS.get(ordering, "nombre"))

        if precio:
            salas = [
                sala for sala in salas
                if str(sala.resumen_valoraciones()["precio_mayoritario"]) == precio
            ]

        # PAGINACIÓN
        paginator = PageNumberPagination()
        paginator.page_size = 5
        result_page = paginator.paginate_queryset(salas, request)

        serializer = SalaSerializer(result_page, many=True)
        return paginator.get_paginated_response(serializer.data)

    elif request.method == 'POST':
        serializer = SalaPropuestaSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(estado="pendiente")
            return Response(serializer.data, status=201)
            # 201 created --> (POST exitoso)
        return Response(serializer.errors, status=400)
             # 400 bad rqst --> invalid 

@api_view(['GET'])
def detalle_sala(request, id):
    sala = get_object_or_404(salas_publicas(), id=id)
    serializer = SalaSerializer(sala)
    return Response(serializer.data)

## GET http://localhost:8000/salas-por-barrio/?barrio=barrio
## barrio= Palermo || barrio = Monserrat || etc
@api_view(['GET'])
def salas_por_barrio(request):

    barrio = request.GET.get("barrio")

    # si el usuario completa un barrio
    if barrio:
        barrio = barrio.strip()
        barrio_oficial = Barrio.buscar(barrio)

        # Comparamos sin mayúsculas ni tildes: "Nuñez", "núñez" y "Núñez" son lo mismo.
        claves = {normalizar(barrio)}
        if barrio_oficial:
            claves.add(barrio_oficial.nombre_normalizado)

        salas = [s for s in salas_publicas() if normalizar(s.barrio) in claves]

        ubicadas = [
            {"lat": s.latitud, "lng": s.longitud}
            for s in salas
            if s.latitud is not None and s.longitud is not None
        ]

        # si existen salas ubicadas en ese barrio -> centro promedio
        if ubicadas:
            centro = calcular_centro(ubicadas)

        # si no -> centro del barrio (guardado en la base, sin Nominatim)
        elif barrio_oficial:
            centro = {"lat": barrio_oficial.latitud, "lng": barrio_oficial.longitud}

        else:
            centro = CENTRO_CABA

        cercanas = salas_cercanas(centro) if not salas and barrio_oficial else []

    else:
        salas = salas_publicas().order_by("?")[:10]

        centro = CENTRO_CABA
        cercanas = []

    serializer = SalaSerializer(salas, many=True)

    return Response({
        "centro": centro,
        "salas": serializer.data,
        "cercanas": cercanas,
    })

@api_view(['GET'])
def sugerencias_barrios(request):

    q = request.GET.get("q", "").strip()

    if not q:
        return Response([])

    barrios = (
        Barrio.objects
        .filter(nombre_normalizado__contains=normalizar(q))
        .values_list("nombre", flat=True)
    )

    return Response(list(barrios))

    return Response(list(barrios))

@api_view(['POST'])
def punto_medio(request):

    barrios = request.data.get("barrios", [])

    if not barrios:
        return Response({"error": "Debe enviar al menos un barrio"}, status=400)

    encontrados = []
    no_encontrados = []

    for nombre in barrios:
        barrio = Barrio.buscar(nombre)
        if barrio:
            encontrados.append(barrio)
        else:
            no_encontrados.append(nombre)

    if not encontrados:
        return Response(
            {
                "error": "No reconocimos ningún barrio de CABA",
                "no_encontrados": no_encontrados,
            },
            status=400,
        )

    centro = calcular_centro(
        [{"lat": b.latitud, "lng": b.longitud} for b in encontrados]
    )

    # El barrio donde cae el centro. Si cae fuera de CABA (ej. en el río),
    # el que tenga el centro más cercano.
    barrio_centro = (
        Barrio.en_punto(centro["lat"], centro["lng"])
        or Barrio.mas_cercano(centro["lat"], centro["lng"])
    )

    return Response({
        "centro": centro,
        "barrio": barrio_centro.nombre if barrio_centro else None,
        "no_encontrados": no_encontrados,
    })    



@api_view(["GET"])
def buscar_salas_por_nombre(request):
    """¿La sala ya está cargada? Salas aprobadas con un nombre parecido a "q".

    Lo usa el formulario de nueva sala para mostrar "¿Es alguna de estas?".
    """
    q = normalizar(request.GET.get("q", ""))
    if len(q) < 3:
        return Response([])

    parecidas = [
        sala for sala in Sala.objects.filter(estado="aprobada", activa=True).order_by("nombre")
        if q in normalizar(sala.nombre)
    ][:5]

    return Response([
        {"id": sala.id, "nombre": sala.nombre, "direccion": sala.direccion, "barrio": sala.barrio}
        for sala in parecidas
    ])




@api_view(["GET"])
def buscar_salas_por_nombre(request):
    """¿La sala ya está cargada? Salas aprobadas con un nombre parecido a "q".

    Lo usa el formulario de nueva sala para mostrar "¿Es alguna de estas?".
    """
    q = normalizar(request.GET.get("q", ""))
    if len(q) < 3:
        return Response([])

    parecidas = [
        sala for sala in Sala.objects.filter(estado="aprobada", activa=True).order_by("nombre")
        if q in normalizar(sala.nombre)
    ][:5]

    return Response([
        {"id": sala.id, "nombre": sala.nombre, "direccion": sala.direccion, "barrio": sala.barrio}
        for sala in parecidas
    ])


@api_view(["POST"])
def opinar_sobre_sala(request, id):
    sala = get_object_or_404(Sala, id=id, estado="aprobada", activa=True)

    serializer = ValoracionPropuestaSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)

    serializer.save(sala=sala, origen="formulario_web") 

    return Response(
        {"mensaje": "¡Gracias! Tu opinión se publica cuando la revisemos."},
        status=201,
    )