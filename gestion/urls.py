from django.urls import path
from . import views
from torneo.views import juegos as torneo_juegos
from torneo.views import ligas as torneo_ligas
from . import jugadores
from . import notificaciones


urlpatterns = [
    path("notificaciones/vaciar/", notificaciones.vaciar_notificaciones, name="vaciar_notificaciones"),
    path("", views.inicioView, name="inicio"),
    path("gestion/panel/", views.panel_administrador, name="panel_administrador"),
    path("gestion/noticias/", views.admin_noticias_portada, name="admin_noticias_portada"),
    path("gestion/noticias/nueva/", views.admin_crear_noticia_portada, name="admin_crear_noticia_portada"),
    path("gestion/noticias/<int:pk>/editar/", views.admin_editar_noticia_portada, name="admin_editar_noticia_portada"),
    path("gestion/noticias/<int:pk>/eliminar/", views.admin_eliminar_noticia_portada, name="admin_eliminar_noticia_portada"),
    path("gestion/jugadores/", jugadores.admin_listar_jugadores, name="admin_listar_jugadores"),
    path("gestion/jugadores/crear/", jugadores.admin_crear_jugador, name="admin_crear_jugador"),
    path("gestion/jugadores/<int:pk>/editar/", jugadores.admin_editar_jugador, name="admin_editar_jugador"),
    path("gestion/jugadores/<int:pk>/historial/", jugadores.admin_detalle_jugador, name="admin_detalle_jugador"),
    path("gestion/jugadores/<int:pk>/contrasena/", jugadores.admin_cambiar_contrasena_jugador, name="admin_cambiar_contrasena_jugador"),
    path("gestion/jugadores/<int:pk>/<str:accion>/", jugadores.admin_estado_jugador, name="admin_estado_jugador"),
    path("mi-perfil/desactivacion/solicitar/", jugadores.solicitar_desactivacion, name="solicitar_desactivacion"),
    path("mi-perfil/desactivacion/cancelar/", jugadores.cancelar_desactivacion, name="cancelar_desactivacion"),
    path("gestion/comentarios/",views.admin_comentarios_sugerencias,name="admin_comentarios_sugerencias",),
    path("mi-perfil/", views.mi_perfil, name="mi_perfil"),
    path("mi-perfil/inscripciones/<int:inscripcion_id>/cancelar/", views.cancelar_inscripcion, name="cancelar_inscripcion"),
    path("mi-perfil/contrasena/", views.cambiar_contrasena, name="cambiar_contrasena"),
    path("mi-perfil/foto/", views.actualizar_foto_perfil, name="actualizar_foto_perfil"),
    path("mi-perfil/enviar-comentario/",views.enviar_comentario_sugerencia,name="enviar_comentario_sugerencia",),
    path("mi-perfil/comentarios/<int:pk>/eliminar/", views.eliminar_comentario_propio, name="eliminar_comentario_propio"),
    path("gestion/comentarios/eliminar/",views.admin_eliminar_comentarios,name="admin_eliminar_comentarios",),
    path("gestion/comentarios/archivar/", views.admin_archivar_comentarios, name="admin_archivar_comentarios"),
    path("gestion/comentarios/restaurar/", views.admin_restaurar_comentarios, name="admin_restaurar_comentarios"),
    path("gestion/comentarios/<int:pk>/estado/",views.admin_cambiar_estado_comentario,name="admin_cambiar_estado_comentario",),
    path("gestion/comentarios/<int:pk>/responder/", views.admin_responder_comentario, name="admin_responder_comentario"),
    path("mi-perfil/historial/", views.historial_torneos, name="historial_torneos"),
    path("clasificacion/", views.clasificacion, name="clasificacion"),
    path("juegos/", views.listar_juegos, name="listar_juegos"),
    path("juegos/<int:pk>/", views.detalle_juego, name="detalle_juego"),
    # Catálogo de juegos y ligas gestionado desde la administración.
    path("gestion/juegos/", torneo_juegos.admin_listar_juegos, name="admin_listar_juegos"),
    path("gestion/juegos/crear/", torneo_juegos.admin_crear_juego, name="admin_crear_juego"),
    path("gestion/juegos/<int:pk>/editar/", torneo_juegos.admin_actualizar_juego, name="admin_actualizar_juego"),
    path("gestion/juegos/<int:pk>/desactivar/", torneo_juegos.admin_desactivar_juego, name="admin_desactivar_juego"),
    path("gestion/ligas/", torneo_ligas.admin_listar_ligas, name="admin_listar_ligas"),
    path("gestion/ligas/crear/", torneo_ligas.admin_crear_liga, name="admin_crear_liga"),
    path("gestion/ligas/<int:pk>/editar/", torneo_ligas.admin_editar_liga, name="admin_editar_liga"),
]