from django.urls import path

from .views import juegos, ligas, publicas, puntuacion, resultados, torneos


urlpatterns = [
    path("", publicas.listar_torneos, name="listar_torneos"),
    path("<int:pk>/inscribirse/", publicas.solicitar_inscripcion, name="solicitar_inscripcion"),

    path("administrar/", torneos.admin_listar_torneos, name="admin_listar_torneos"),
    path("administrar/crear/", torneos.admin_crear_torneo, name="admin_crear_torneo"),
    path("administrar/<int:pk>/actualizar/", torneos.admin_actualizar_torneo, name="admin_actualizar_torneo"),
    path("administrar/<int:pk>/cancelar/", torneos.admin_cancelar_torneo, name="admin_cancelar_torneo"),
    path("administrar/<int:pk>/eliminar/", torneos.admin_eliminar_torneo, name="admin_eliminar_torneo"),

    path("administrar/resultados/", resultados.admin_resultados_torneos, name="admin_resultados_torneos"),
    path("administrar/resultados/<int:pk>/", resultados.admin_resultados_detalle, name="admin_resultados_detalle"),
    path("administrar/resultados/<int:pk>/inscripcion/<int:inscripcion_id>/asistencia/", resultados.admin_guardar_asistencia, name="admin_guardar_asistencia"),
    path("administrar/resultados/<int:pk>/inscripcion/<int:inscripcion_id>/", resultados.admin_registrar_resultado, name="admin_registrar_resultado"),

    path("administrar/ligas/<int:liga_id>/torneos/<int:torneo_id>/puntajes/", ligas.admin_puntajes_liga, name="admin_puntajes_liga"),
    path("administrar/ligas/<int:pk>/eliminar/", ligas.admin_eliminar_liga, name="admin_eliminar_liga"),
    path("administrar/ligas/<int:pk>/", ligas.admin_detalle_liga, name="admin_detalle_liga"),
    path("administrar/ligas/<int:pk>/clasificacion/", ligas.admin_clasificacion_liga, name="admin_clasificacion_liga"),
    path("administrar/puntuacion/", puntuacion.admin_configurar_puntuacion, name="admin_configurar_puntuacion"),
]