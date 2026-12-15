from django.contrib import admin
from .models import Juego, Liga, Torneo, Inscripcion, ResultadoTorneo, ReglaPuntuacionTorneo
from .forms import JuegoForm


@admin.register(Juego)
class JuegoAdmin(admin.ModelAdmin):
    form = JuegoForm
    list_display = ("id", "juego_nombre", "juego_tipo", "juego_activo")


@admin.register(Liga)
class LigaAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "liga_nombre",
        "liga_juego",
        "liga_inicio",
        "liga_fin",
        "liga_estado",
    )


@admin.register(Torneo)
class TorneoAdmin(admin.ModelAdmin):
    def get_form(self, request, obj=None, **kwargs):
        formulario = super().get_form(request, obj, **kwargs)
        torneo = obj if obj is not None else Torneo()
        estados = torneo.estados_permitidos
        formulario.base_fields["torneo_estado"].choices = [
            (valor, texto) for valor, texto in Torneo.ESTADOS if valor in estados
        ]
        return formulario

    list_display = (
        "id",
        "torneo_nombre",
        "torneo_juego",
        "torneo_liga",
        "torneo_inicio",
        "torneo_rondas",
        "torneo_estado",
    )
    list_filter = ("torneo_estado", "torneo_juego")
    search_fields = ("torneo_nombre",)


@admin.register(Inscripcion)
class InscripcionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "inscripcion_usuario",
        "inscripcion_torneo",
        "inscripcion_estado",
        "inscripcion_precio",
        "inscripcion_fecha",
        "asistencia",
    )

    list_filter = ("inscripcion_estado",)
    search_fields = (
        "inscripcion_usuario__username",
        "inscripcion_torneo__torneo_nombre",
    )

    readonly_fields = ("inscripcion_fecha", "asistencia")


@admin.register(ResultadoTorneo)
class ResultadoTorneoAdmin(admin.ModelAdmin):
    readonly_fields = ("torneo",)
    list_display = (
        "inscripcion",
        "participo",
        "victorias",
        "empates",
        "derrotas",
        "posicion_final",
    )


@admin.register(ReglaPuntuacionTorneo)
class ReglaPuntuacionTorneoAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "puntos_victoria",
        "puntos_empate",
        "puntos_derrota",
    )
