from .permisos import administrador_requerido
from .publicas import (
    listar_torneos,
    solicitar_inscripcion,
)
from .torneos import (
    admin_listar_torneos,
    admin_crear_torneo,
    admin_actualizar_torneo,
    admin_cancelar_torneo,
    admin_eliminar_torneo,
)
from .juegos import (
    admin_listar_juegos,
    admin_crear_juego,
    admin_actualizar_juego,
    admin_desactivar_juego,
)
from .ligas import (
    admin_listar_ligas,
    admin_crear_liga,
    admin_editar_liga,
    admin_eliminar_liga,
    admin_detalle_liga,
    admin_puntajes_liga,
    admin_clasificacion_liga,
)
from .resultados import (
    admin_resultados_torneos,
    admin_resultados_detalle,
    admin_registrar_resultado,
    admin_guardar_asistencia,
)
from .puntuacion import (
    admin_configurar_puntuacion,
)

__all__ = [
    "administrador_requerido",
    "listar_torneos",
    "solicitar_inscripcion",
    "admin_listar_torneos",
    "admin_crear_torneo",
    "admin_actualizar_torneo",
    "admin_cancelar_torneo",
    "admin_eliminar_torneo",
    "admin_listar_juegos",
    "admin_crear_juego",
    "admin_actualizar_juego",
    "admin_desactivar_juego",
    "admin_listar_ligas",
    "admin_crear_liga",
    "admin_editar_liga",
    "admin_eliminar_liga",
    "admin_detalle_liga",
    "admin_puntajes_liga",
    "admin_clasificacion_liga",
    "admin_resultados_torneos",
    "admin_resultados_detalle",
    "admin_registrar_resultado",
    "admin_guardar_asistencia",
    "admin_configurar_puntuacion",
]