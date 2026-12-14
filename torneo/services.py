from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q, Sum
from django.utils import timezone

from django.contrib.auth import get_user_model
from .models import Inscripcion, PuntajeLiga, ResultadoTorneo, Torneo

CUPOS_PLAYOFF_LIGA = 8


def sincronizar_cupos_ocupados(torneo_id):
    """Actualiza el contador a partir de las inscripciones confirmadas."""

    with transaction.atomic():
        Torneo.objects.filter(pk=torneo_id).update(
            torneo_cuposOcupados=F("torneo_cuposOcupados")
        )
        ocupados = Inscripcion.objects.filter(
            inscripcion_torneo_id=torneo_id,
            inscripcion_estado="Confirmada",
        ).count()
        Torneo.objects.filter(pk=torneo_id).update(
            torneo_cuposOcupados=ocupados,
        )
    return ocupados


def confirmar_inscripcion_gratuita(usuario, torneo_id):
    """Confirma una inscripción sin crear una venta ni iniciar Webpay."""

    with transaction.atomic():
        # Bloquear el torneo antes de volver a revisar sus cupos.
        Torneo.objects.filter(pk=torneo_id).update(
            torneo_cuposOcupados=F("torneo_cuposOcupados")
        )

        torneo = Torneo.objects.select_related(
            "torneo_juego"
        ).get(pk=torneo_id)
        torneo.torneo_cuposOcupados = sincronizar_cupos_ocupados(torneo.pk)

        if torneo.torneo_estado != "Publicado":
            raise ValidationError("El torneo ya no está disponible.")

        if torneo.torneo_juego.juego_activo is False:
            raise ValidationError("El juego de este torneo está desactivado.")

        if torneo.torneo_inicio <= timezone.now():
            raise ValidationError("El torneo ya comenzó.")

        inscripcion = Inscripcion.objects.filter(
            inscripcion_usuario=usuario,
            inscripcion_torneo=torneo,
        ).first()

        if inscripcion and inscripcion.inscripcion_estado == "Confirmada":
            return inscripcion

        if inscripcion and inscripcion.inscripcion_estado == "Cancelada":
            raise ValidationError(
                "Esta inscripción está cancelada y no se puede reactivar automáticamente."
            )

        if inscripcion and inscripcion.inscripcion_precio != 0:
            raise ValidationError(
                "Esta inscripción tiene un precio guardado y debe pagarse con ese monto."
            )

        if not inscripcion and torneo.torneo_precio != 0:
            raise ValidationError("Este torneo ya no es gratuito.")

        ahora = timezone.now()
        reservas = Inscripcion.objects.filter(
            inscripcion_torneo=torneo,
            inscripcion_estado="Pendiente",
            inscripcion_reserva_hasta__isnull=False,
        )

        if inscripcion:
            reservas = reservas.exclude(pk=inscripcion.pk)

        reservas = reservas.filter(
            Q(inscripcion_reserva_hasta__gt=ahora)
            |
            Q(
                detalle_venta__detalle_venta__pagos__pago_estado__in=[
                    "Pendiente",
                    "Revision",
                    "Incidencia",
                ]
            )
        ).exclude(
            Q(
                detalle_venta__detalle_venta__pagos__pago_estado="Incidencia",
            )
            & Q(
                detalle_venta__detalle_venta__pagos__pago_estado_transbank="AUTHORIZED",
            )
        ).distinct().count()

        if torneo.torneo_cuposOcupados + reservas >= torneo.torneo_cupoMaximo:
            raise ValidationError("Este torneo no tiene cupos disponibles.")

        if inscripcion:
            # Limpiar una venta sin cobros que pudo crearse antes
            # de confirmar directamente los torneos gratuitos.
            from pagos.models import Venta

            venta = Venta.objects.filter(
                detalle__detalle_inscripcion=inscripcion,
            ).first()

            if venta:
                tiene_pago_no_resuelto = venta.pagos.filter(
                    pago_estado__in=[
                        "Pendiente",
                        "Revision",
                        "Incidencia",
                        "Aprobado",
                        "Devuelto",
                    ],
                ).exists()

                if tiene_pago_no_resuelto:
                    raise ValidationError(
                        "Esta inscripción tiene un pago que debe revisarse antes de confirmarla gratis."
                    )

                if venta.venta_estado == "Pendiente":
                    venta.venta_estado = "Cancelada"
                    venta.save(update_fields=["venta_estado"])

            inscripcion.inscripcion_estado = "Confirmada"
            inscripcion.inscripcion_reserva_hasta = None
            inscripcion.save(
                update_fields=[
                    "inscripcion_estado",
                    "inscripcion_reserva_hasta",
                ]
            )
        else:
            inscripcion = Inscripcion.objects.create(
                inscripcion_usuario=usuario,
                inscripcion_torneo=torneo,
                inscripcion_estado="Confirmada",
                inscripcion_precio=0,
            )

        sincronizar_cupos_ocupados(torneo.pk)

        from gestion.notificaciones import crear_notificacion

        crear_notificacion(
            usuario,
            f"Tu inscripción al torneo «{torneo.torneo_nombre}» quedó confirmada.",
            "success",
        )

        return inscripcion


def obtener_clasificacion_liga(liga):
    if liga is None or liga.pk is None:
        return []

    resultados = list(
        ResultadoTorneo.objects
        .filter(
            inscripcion__inscripcion_torneo__torneo_liga_id=liga.pk,
            inscripcion__inscripcion_torneo__torneo_estado="Finalizado",
            inscripcion__inscripcion_estado="Confirmada",
            participo=True,
            posicion_final__isnull=False,
        )
        .select_related(
            "inscripcion__inscripcion_usuario__perfil",
        )
    )
    puntajes = list(
        PuntajeLiga.objects.filter(
            inscripcion__inscripcion_torneo__torneo_liga_id=liga.pk,
            inscripcion__inscripcion_torneo__torneo_estado="Finalizado",
            inscripcion__inscripcion_estado="Confirmada",
        ).select_related("inscripcion__inscripcion_usuario__perfil")
    )
    puntajes_por_inscripcion = {
        puntaje.inscripcion_id: puntaje for puntaje in puntajes
    }
    resultados_por_inscripcion = {
        resultado.inscripcion_id: resultado for resultado in resultados
    }

    clasificacion = {}

    for resultado in resultados:
        jugador = resultado.inscripcion.inscripcion_usuario

        if jugador.pk not in clasificacion:
            clasificacion[jugador.pk] = {
                "jugador": jugador,
                "puntos": 0,
                "torneos_jugados": 0,
                "puntajes_pendientes": 0,
            }

        clasificacion[jugador.pk]["torneos_jugados"] += 1
        if resultado.inscripcion_id not in puntajes_por_inscripcion:
            clasificacion[jugador.pk]["puntajes_pendientes"] += 1

    for puntaje in puntajes:
        jugador = puntaje.inscripcion.inscripcion_usuario
        if jugador.pk not in clasificacion:
            clasificacion[jugador.pk] = {
                "jugador": jugador,
                "puntos": 0,
                "torneos_jugados": 0,
                "puntajes_pendientes": 0,
            }

        fila = clasificacion[jugador.pk]
        fila["puntos"] += puntaje.puntos
        if puntaje.inscripcion_id not in resultados_por_inscripcion:
            fila["torneos_jugados"] += 1

    return sorted(
        clasificacion.values(),
        key=lambda fila: (
            -fila["puntos"],
            fila["jugador"].username.lower(),
        ),
    )


def obtener_clasificados_playoff(liga):
    """Elige un jugador distinto por torneo hasta completar ocho cupos."""
    if liga is None or liga.pk is None:
        return []

    resultados = ResultadoTorneo.objects.filter(
        inscripcion__inscripcion_torneo__torneo_liga_id=liga.pk,
        inscripcion__inscripcion_torneo__torneo_estado="Finalizado",
        inscripcion__inscripcion_estado="Confirmada",
        participo=True,
        posicion_final__isnull=False,
    ).select_related(
        "inscripcion__inscripcion_usuario__perfil",
        "inscripcion__inscripcion_torneo",
    ).order_by(
        "inscripcion__inscripcion_torneo__torneo_inicio",
        "inscripcion__inscripcion_torneo_id",
        "posicion_final",
        "inscripcion__inscripcion_usuario__username",
    )

    clasificados = []
    jugadores_clasificados = set()
    torneos_con_cupo = set()

    for resultado in resultados:
        torneo_id = resultado.inscripcion.inscripcion_torneo_id
        jugador_id = resultado.inscripcion.inscripcion_usuario_id

        if torneo_id in torneos_con_cupo:
            continue
        if jugador_id in jugadores_clasificados:
            continue

        clasificados.append(resultado)
        jugadores_clasificados.add(jugador_id)
        torneos_con_cupo.add(torneo_id)

        if len(clasificados) == CUPOS_PLAYOFF_LIGA:
            break

    return clasificados


def obtener_ranking_por_juego():
    
    totales = (
        ResultadoTorneo.objects
        .filter(
            inscripcion__inscripcion_estado="Confirmada",
            inscripcion__inscripcion_torneo__torneo_estado="Finalizado",
            participo=True,
            puntos_torneo_guardados__isnull=False,
        )
        .values(
            "inscripcion__inscripcion_torneo__torneo_juego_id",
            "inscripcion__inscripcion_torneo__torneo_juego__juego_nombre",
            "inscripcion__inscripcion_usuario_id",
            "inscripcion__inscripcion_usuario__username",
        )
        .annotate(
            puntos=Sum("puntos_torneo_guardados")
        )
        .order_by(
            "inscripcion__inscripcion_torneo__torneo_juego_id",
            "-puntos",
            "inscripcion__inscripcion_usuario__username",
        )
    )

    totales = list(totales)
    jugadores = {
        usuario.pk: usuario
        for usuario in get_user_model().objects.filter(
            pk__in=[fila["inscripcion__inscripcion_usuario_id"] for fila in totales]
        ).select_related("perfil")
    }
    ranking = []
    juego_anterior = None
    puntos_anteriores = None
    numero_jugador = 0
    posicion = 0

    for fila in totales:
        juego_id = fila[
            "inscripcion__inscripcion_torneo__torneo_juego_id"
        ]

       
        if juego_id != juego_anterior:
            juego_anterior = juego_id
            puntos_anteriores = None
            numero_jugador = 0

        numero_jugador += 1

       
        if puntos_anteriores != fila["puntos"]:
            posicion = numero_jugador

        puntos_anteriores = fila["puntos"]

        ranking.append({
            "usuario": jugadores[fila["inscripcion__inscripcion_usuario_id"]],
            "juego_id": juego_id,
            "juego": fila[
                "inscripcion__inscripcion_torneo__torneo_juego__juego_nombre"
            ],
            "jugador_id": fila["inscripcion__inscripcion_usuario_id"],
            "jugador": fila["inscripcion__inscripcion_usuario__username"],
            "puntos": fila["puntos"],
            "posicion": posicion,
        })

    return ranking
