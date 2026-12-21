from django.contrib import admin, messages
from django.db.models import Avg, Case, Count, IntegerField, Q, Value, When

from .models import Sala, Valoracion


def contar_salas(cantidad):
    """1 -> "1 sala", 3 -> "3 salas" """
    return f"{cantidad} sala" if cantidad == 1 else f"{cantidad} salas"


class ValoracionInline(admin.TabularInline):
    """Las opiniones de una sala, dentro de su ficha en el admin."""

    model = Valoracion
    extra = 0  
    fields = ["calificacion", "precio", "estado", "origen", "creada_en"]
    readonly_fields = ["creada_en"]


@admin.register(Sala)
class SalaAdmin(admin.ModelAdmin):

    list_display = [
        "nombre",
        "barrio",
        "direccion",
        "estado",
        "ubicada",
        "promedio_estrellas",
        "opiniones",
        "por_revisar",
        "creada_en",
    ]
    list_display_links = ["nombre"]

    inlines = [ValoracionInline]

    exclude = ["precio", "calificacion"]

    list_filter = ["estado", "barrio", "activa"]
    search_fields = ["nombre", "direccion", "barrio", "instagram"]

    list_per_page = 50
    actions = ["aprobar_salas", "rechazar_salas"]

    def get_queryset(self, request):
        orden_estado = Case(
            When(estado="pendiente", then=Value(0)),
            When(estado="aprobada", then=Value(1)),
            default=Value(2),
            output_field=IntegerField(),
        )
        aprobadas = Q(valoraciones__estado="aprobada")
        pendientes = Q(valoraciones__estado="pendiente")
        return (
            super()
            .get_queryset(request)
            .annotate(
                orden_estado=orden_estado,
                promedio=Avg("valoraciones__calificacion", filter=aprobadas),
                cantidad_opiniones=Count("valoraciones", filter=aprobadas),
                opiniones_por_revisar=Count("valoraciones", filter=pendientes),
            )
            .order_by("orden_estado", "-creada_en")
        )

    @admin.display(description="Promedio", ordering="promedio")
    def promedio_estrellas(self, sala):
        return f"{sala.promedio:.1f} ★" if sala.promedio is not None else "-"

    @admin.display(description="Opiniones", ordering="cantidad_opiniones")
    def opiniones(self, sala):
        return sala.cantidad_opiniones

    @admin.display(description="Por revisar", ordering="opiniones_por_revisar")
    def por_revisar(self, sala):
        return sala.opiniones_por_revisar or ""

    @admin.display(boolean=True, description="Ubicada")
    def ubicada(self, sala):
        return sala.latitud is not None and sala.longitud is not None

    @admin.action(description="Aprobar las salas seleccionadas")
    def aprobar_salas(self, request, queryset):
        sin_barrio = [s for s in queryset if not (s.barrio or "").strip()]
        para_aprobar = queryset.exclude(id__in=[s.id for s in sin_barrio])

        Valoracion.objects.filter(sala__in=para_aprobar, estado="pendiente").update(
            estado="aprobada"
        )
        cantidad = para_aprobar.update(estado="aprobada")
        if cantidad:
            verbo = "Se aprobó" if cantidad == 1 else "Se aprobaron"
            self.message_user(request, f"{verbo} {contar_salas(cantidad)}.", messages.SUCCESS)

        if sin_barrio:
            nombres = ", ".join(s.nombre for s in sin_barrio)
            self.message_user(
                request,
                f"No se aprobaron porque les falta el barrio: {nombres}.",
                messages.WARNING,
            )

    @admin.action(description="Rechazar las salas seleccionadas")
    def rechazar_salas(self, request, queryset):
        cantidad = queryset.update(estado="rechazada")
        verbo = "Se rechazó" if cantidad == 1 else "Se rechazaron"
        self.message_user(request, f"{verbo} {contar_salas(cantidad)}.", messages.SUCCESS)


@admin.register(Valoracion)
class ValoracionAdmin(admin.ModelAdmin):
    list_display = ["sala", "calificacion", "precio", "estado", "origen", "creada_en"]
    list_filter = ["estado", "origen", "calificacion"]
    search_fields = ["sala__nombre"]
    list_select_related = ["sala"]
    actions = ["aprobar_valoraciones", "rechazar_valoraciones"]

    @admin.action(description="Aprobar las valoraciones seleccionadas")
    def aprobar_valoraciones(self, request, queryset):
        cantidad = queryset.update(estado="aprobada")
        self.message_user(request, f"Valoraciones aprobadas: {cantidad}.", messages.SUCCESS)

    @admin.action(description="Rechazar las valoraciones seleccionadas")
    def rechazar_valoraciones(self, request, queryset):
        cantidad = queryset.update(estado="rechazada")
        self.message_user(request, f"Valoraciones rechazadas: {cantidad}.", messages.SUCCESS)