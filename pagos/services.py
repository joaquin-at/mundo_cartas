
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from datetime import timedelta

from torneo.models import Inscripcion, Torneo
from torneo.services import sincronizar_cupos_ocupados

from .models import Venta, DetalleVenta, Pago


def obtener_o_crear_venta(inscripcion_id):
    """
    Obtiene la venta de una inscripción pendiente.

    Si no existe, crea una venta y su detalle.
    Si ya existe, reutiliza la misma venta.
    """

    with transaction.atomic():

        inscripcion = (
            Inscripcion.objects
            .select_for_update()
            .select_related("inscripcion_torneo")
            .get(pk=inscripcion_id)
        )

        if inscripcion.inscripcion_estado != "Pendiente":
            raise ValidationError(
                "La inscripción no está pendiente de pago."
            )

        detalle = (
            DetalleVenta.objects
            .select_related("detalle_venta")
            .filter(detalle_inscripcion=inscripcion)
            .first()
        )

        if detalle is not None:
            return detalle.detalle_venta

        torneo = inscripcion.inscripcion_torneo

        if torneo.torneo_estado != "Publicado":
            raise ValidationError(
                "El torneo ya no está disponible."
            )

        if torneo.cupos_disponibles <= 0:
            raise ValidationError(
                "El torneo no tiene cupos disponibles."
            )

        precio = inscripcion.inscripcion_precio

        venta = Venta.objects.create(
            venta_usuario=inscripcion.inscripcion_usuario,
            venta_total=precio,
            venta_estado="Pendiente"
        )

        DetalleVenta.objects.create(
            detalle_venta=venta,
            detalle_inscripcion=inscripcion,
            detalle_precio=precio,
            detalle_cantidad=1
        )

        return venta


def reservar_cupo(inscripcion_id):

    with transaction.atomic():

        inscripcion = Inscripcion.objects.select_related(
            "inscripcion_torneo"
        ).get(pk=inscripcion_id)

        torneo = inscripcion.inscripcion_torneo

        Torneo.objects.filter(pk=torneo.pk).update(
            torneo_cuposOcupados=F("torneo_cuposOcupados")
        )

        torneo.refresh_from_db()
        torneo.torneo_cuposOcupados = sincronizar_cupos_ocupados(torneo.pk)
        ahora = timezone.now()

        if torneo.torneo_estado != "Publicado":
            raise ValidationError(
                "El torneo no está disponible."
            )

        if torneo.torneo_inicio <= ahora:
            raise ValidationError(
                "El torneo ya comenzó."
            )

        if inscripcion.inscripcion_estado != "Pendiente":
            raise ValidationError(
                "La inscripción no está pendiente."
            )

        reservas = Inscripcion.objects.filter(
            inscripcion_torneo=torneo,
            inscripcion_estado="Pendiente",
            inscripcion_reserva_hasta__isnull=False
        ).exclude(
            pk=inscripcion.pk
        ).filter(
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
            raise ValidationError(
                "El torneo no tiene cupos disponibles."
            )

        inscripcion.inscripcion_reserva_hasta = (
            ahora + timedelta(
                minutes=settings.WEBPAY_MINUTOS_PARA_EXPIRAR
            )
        )

        inscripcion.save(
            update_fields=["inscripcion_reserva_hasta"]
        )

        return inscripcion


def registrar_resultado_webpay(pago_id, respuesta):
    """
    Concilia el resultado de Transbank.

    True: pago confirmado.
    False: pago rechazado o revertido.
    None: pendiente o incidencia que requiere revisión.

    No confirma dos pagos de una misma venta.
    No incrementa dos veces los cupos.
    """

    with transaction.atomic():

        venta_id = Pago.objects.get(
            pk=pago_id
        ).pago_venta_id

        venta = (
            Venta.objects
            .select_for_update()
            .get(pk=venta_id)
        )

        pago = (
            Pago.objects
            .select_for_update()
            .get(pk=pago_id)
        )

        detalle = (
            DetalleVenta.objects
            .select_related(
                "detalle_inscripcion__inscripcion_torneo"
            )
            .get(detalle_venta=venta)
        )

        inscripcion = detalle.detalle_inscripcion

        if (
            respuesta.get("buy_order")
            != pago.pago_orden_compra
            or respuesta.get("amount")
            != pago.pago_monto
        ):
            raise ValidationError(
                "La orden o el monto de Webpay no coincide."
            )

        if venta.venta_total != pago.pago_monto:
            raise ValidationError(
                "El monto no coincide con la venta."
            )

        estado_transbank = respuesta.get(
            "status", ""
        )

        pago.pago_estado_transbank = estado_transbank
        pago.pago_codigo_respuesta = respuesta.get("response_code")
        pago.pago_ultima_verificacion = timezone.now()

        campos_basicos = [
            "pago_estado",
            "pago_estado_transbank",
            "pago_codigo_respuesta",
            "pago_ultima_verificacion",
        ]

        def notificar_jugador(mensaje, tipo):
            from gestion.notificaciones import crear_notificacion

            crear_notificacion(
                inscripcion.inscripcion_usuario,
                mensaje,
                tipo,
            )

        def marcar_incidencia(mensaje):
            cambio_a_incidencia = pago.pago_estado != "Incidencia"
            pago.pago_estado = "Incidencia"
            pago.save(update_fields=campos_basicos)
            if cambio_a_incidencia:
                notificar_jugador(
                    f"El pago para «{inscripcion.inscripcion_torneo.torneo_nombre}» requiere revisión. "
                    f"{mensaje} No intentes pagar nuevamente por ahora.",
                    "warning",
                )
            return None

        if pago.pago_estado in ("Aprobado", "Devuelto"):
            pago.save(
                update_fields=[
                    "pago_estado_transbank",
                    "pago_codigo_respuesta",
                    "pago_ultima_verificacion",
                ]
            )
            return pago.pago_estado == "Aprobado"

        if pago.pago_estado == "Incidencia":
            pago.save(
                update_fields=[
                    "pago_estado_transbank",
                    "pago_codigo_respuesta",
                    "pago_ultima_verificacion",
                ]
            )
            return None

        if estado_transbank == "INITIALIZED":
            estaba_pendiente = pago.pago_estado == "Pendiente"
            if estaba_pendiente:
                pago.pago_estado = "Revision"

            pago.save(update_fields=campos_basicos)
            if estaba_pendiente:
                notificar_jugador(
                    f"Estamos verificando el estado de tu pago para «{inscripcion.inscripcion_torneo.torneo_nombre}». "
                    "No vuelvas a pagar hasta recibir una confirmación.",
                    "info",
                )
            return None


        if estado_transbank in (
            "FAILED",
            "REVERSED",
            "NULLIFIED",
        ):
            avisar_rechazo = pago.pago_estado != "Rechazado"
            pago.pago_estado = "Rechazado"
            pago.save(update_fields=campos_basicos)
            if avisar_rechazo:
                notificar_jugador(
                    f"Transbank no aprobó tu pago para «{inscripcion.inscripcion_torneo.torneo_nombre}». Puedes iniciar un nuevo intento.",
                    "warning",
                )

            reserva_hasta = inscripcion.inscripcion_reserva_hasta

            if reserva_hasta is not None:
                reserva_desde = reserva_hasta - timedelta(
                    minutes=settings.WEBPAY_MINUTOS_PARA_EXPIRAR
                )

                if reserva_desde <= pago.pago_fecha <= reserva_hasta:
                    inscripcion.inscripcion_reserva_hasta = None
                    inscripcion.save(
                        update_fields=["inscripcion_reserva_hasta"]
                    )

            return False

        if (
            estado_transbank != "AUTHORIZED"
            or respuesta.get("response_code") != 0
        ):
            return marcar_incidencia(
                "Transbank no confirmó si el cobro se realizó."
            )

        existe_otro_aprobado = (
            Pago.objects.filter(
                pago_venta=venta,
                pago_estado="Aprobado",
            )
            .exclude(pk=pago.pk)
            .exists()
        )

        if (
            existe_otro_aprobado
            or venta.venta_estado != "Pendiente"
            or inscripcion.inscripcion_estado != "Pendiente"
        ):
            return marcar_incidencia(
                "El equipo revisará el cobro antes de actualizar tu inscripción."
            )

        existe_otro_abierto = (
            Pago.objects.filter(
                pago_venta=venta,
                pago_estado__in=[
                    "Pendiente",
                    "Revision",
                ],
            )
            .exclude(pk=pago.pk)
            .exists()
        )

        if existe_otro_abierto:
            return marcar_incidencia(
                "Hay otro intento de pago que aún debe verificarse."
            )

        reserva_hasta = inscripcion.inscripcion_reserva_hasta

        if reserva_hasta is None:
            return marcar_incidencia(
                "El cupo necesita una revisión manual."
            )

        reserva_desde = reserva_hasta - timedelta(
            minutes=settings.WEBPAY_MINUTOS_PARA_EXPIRAR
        )

        if (
            pago.pago_fecha < reserva_desde
            or pago.pago_fecha > reserva_hasta
        ):
            return marcar_incidencia(
                "El pago se recibió fuera del período de reserva del cupo."
            )

        if pago.pago_estado not in ("Pendiente", "Revision"):
            return marcar_incidencia(
                "El equipo revisará este intento antes de actualizar tu inscripción."
            )

        torneo = inscripcion.inscripcion_torneo
        Torneo.objects.filter(pk=torneo.pk).update(
            torneo_cuposOcupados=F("torneo_cuposOcupados")
        )

        torneo.refresh_from_db()
        torneo.torneo_cuposOcupados = sincronizar_cupos_ocupados(torneo.pk)
        otras_reservas = Inscripcion.objects.filter(
            inscripcion_torneo=torneo,
            inscripcion_estado="Pendiente",
            inscripcion_reserva_hasta__isnull=False
        ).exclude(
            pk=inscripcion.pk
        ).filter(
            Q(inscripcion_reserva_hasta__gt=timezone.now())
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

        if (
            torneo.torneo_cuposOcupados + otras_reservas
            >= torneo.torneo_cupoMaximo
        ):
            return marcar_incidencia(
                "Se detectó un problema al asignar el cupo."
            )


        if torneo.torneo_estado != "Publicado":
            return marcar_incidencia(
                "El torneo ya no está disponible y el cobro debe revisarse."
            )

        pago.pago_estado = "Aprobado"
        pago.pago_codigo_autorizacion = str(
            respuesta.get("authorization_code") or ""
        )

        pago.save(
            update_fields=campos_basicos + [
                "pago_codigo_autorizacion",
            ]
        )

        venta.venta_estado = "Pagada"
        venta.save(
            update_fields=["venta_estado"]
        )

        inscripcion.inscripcion_estado = "Confirmada"
        inscripcion.inscripcion_reserva_hasta = None
        inscripcion.save(
            update_fields=[
                "inscripcion_estado",
                "inscripcion_reserva_hasta",
            ]
        )

        sincronizar_cupos_ocupados(torneo.pk)

        notificar_jugador(
            f"Tu pago para «{torneo.torneo_nombre}» fue aprobado y tu inscripción quedó confirmada.",
            "success",
        )

        return True
