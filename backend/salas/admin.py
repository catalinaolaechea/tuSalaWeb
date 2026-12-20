from django.contrib import admin, messages
from django.db.models import Case, IntegerField, Value, When

from .models import Sala


def contar_salas(cantidad):
    """1 -> "1 sala", 3 -> "3 salas" """
    return f"{cantidad} sala" if cantidad == 1 else f"{cantidad} salas"


@admin.register(Sala)
class SalaAdmin(admin.ModelAdmin):
    list_display = [
        "nombre",
        "barrio",
        "direccion",
        "estado",
        "ubicada",
        "precio",
        "calificacion",
        "creada_en",
    ]
    list_display_links = ["nombre"]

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
        return (
            super()
            .get_queryset(request)
            .annotate(orden_estado=orden_estado)
            .order_by("orden_estado", "-creada_en")
        )

    @admin.display(boolean=True, description="Ubicada")
    def ubicada(self, sala):
        return sala.latitud is not None and sala.longitud is not None

    @admin.action(description="Aprobar las salas seleccionadas")
    def aprobar_salas(self, request, queryset):
        sin_barrio = [s for s in queryset if not (s.barrio or "").strip()]
        para_aprobar = queryset.exclude(id__in=[s.id for s in sin_barrio])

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