import logging

from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from ..conciliacion import consultar_pago_webpay
from ..models import Pago
from ..services import registrar_resultado_webpay
from ..webpay import confirmar_transaccion_webpay


@csrf_exempt
@require_http_methods(["GET", "POST"])
def retorno_webpay(request):
    """
    Procesa el retorno de Webpay Plus.

    - token_ws: retorno normal.
    - TBK_TOKEN: cancelación o retorno especial.
    - TBK_ORDEN_COMPRA y TBK_ID_SESION:
      retorno por timeout u otra interrupción.

    Evita ejecutar commit() repetidamente.
    """

    logger = logging.getLogger(__name__)

    def mostrar_resultado(pago, mensaje, exitoso=False):
        return render(
            request,
            "pagos/resultado_webpay.html",
            {
                "pago": pago,
                "mensaje": mensaje,
                "exitoso": exitoso,
            },
        )

    datos = request.POST if request.method == "POST" else request.GET

    token_ws = datos.get("token_ws")
    tbk_token = datos.get("TBK_TOKEN")
    orden_retorno = datos.get("TBK_ORDEN_COMPRA")
    sesion_retorno = datos.get("TBK_ID_SESION")

    token = tbk_token or token_ws

    if token:
        pago = (
            Pago.objects
            .select_related("pago_venta")
            .filter(pago_token=token)
            .first()
        )
    elif orden_retorno:
        pago = (
            Pago.objects
            .select_related("pago_venta")
            .filter(pago_orden_compra=orden_retorno)
            .first()
        )
    else:
        return mostrar_resultado(
            None,
            "No recibimos datos suficientes "
            "para identificar la transacción.",
        )

    if pago is None:
        return mostrar_resultado(
            None,
            "La transacción no existe en Mundo Cartas.",
        )

    if (
        orden_retorno
        and orden_retorno != pago.pago_orden_compra
    ):
        return mostrar_resultado(
            None,
            "Los datos de la transacción no coinciden.",
        )

    sesion_esperada = (
        f"MC-{pago.pago_venta.venta_usuario_id}-{pago.pk}"
    )

    if (
        sesion_retorno
        and sesion_retorno != sesion_esperada
    ):
        return mostrar_resultado(
            None,
            "La sesión de pago no coincide.",
        )

    if pago.pago_estado == "Aprobado":
        return mostrar_resultado(
            pago,
            "¡Pago aprobado! Tu inscripción "
            "fue confirmada.",
            True,
        )

    if pago.pago_estado in (
        "Rechazado",
        "Anulado",
    ):
        return mostrar_resultado(
            pago,
            "El pago no fue aprobado.",
        )

    retorno_especial = bool(
        tbk_token
        or orden_retorno
        or sesion_retorno
    )

    if retorno_especial:
        try:
            consultar_pago_webpay(pago.id)
        except Exception:
            logger.exception(
                "Error consultando retorno especial "
                "de Webpay, pago %s",
                pago.id,
            )

        pago.refresh_from_db()

        if pago.pago_estado == "Aprobado":
            return mostrar_resultado(
                pago,
                "El pago fue verificado y "
                "la inscripción está confirmada.",
                True,
            )

        return mostrar_resultado(
            pago,
            "La operación fue cancelada o "
            "interrumpida. No se ha confirmado "
            "un nuevo pago. Puedes consultar "
            "el estado desde Mundo Cartas.",
        )

    if not token_ws:
        return mostrar_resultado(
            pago,
            "No recibimos el token necesario "
            "para confirmar la transacción.",
        )

    if pago.pago_venta.venta_estado != "Pendiente":
        try:
            consultar_pago_webpay(pago.id)
        except Exception:
            logger.exception(
                "Error verificando un retorno tardío "
                "del pago %s",
                pago.id,
            )

        pago.refresh_from_db()

        return mostrar_resultado(
            pago,
            "Esta venta ya tiene un resultado. "
            "No realizaremos otra confirmación. "
            "El intento se revisará por seguridad.",
            pago.pago_estado == "Aprobado",
        )

    if pago.pago_estado == "Expirado":
        existe_intento_posterior = (
            Pago.objects.filter(
                pago_venta=pago.pago_venta,
                pago_fecha__gt=pago.pago_fecha,
            )
            .exclude(pk=pago.pk)
            .exists()
        )

        if existe_intento_posterior:
            try:
                consultar_pago_webpay(pago.id)
            except Exception:
                logger.exception(
                    "Error verificando pago antiguo %s",
                    pago.id,
                )

            return mostrar_resultado(
                pago,
                "Este intento fue reemplazado por "
                "otro más reciente. Su resultado "
                "requiere verificación.",
            )

    ahora = timezone.now()

    actualizado = Pago.objects.filter(
        pk=pago.id,
        pago_commit_iniciado_en__isnull=True,
        pago_estado__in=[
            "Pendiente",
            "Revision",
            "Expirado",
        ],
        pago_venta__venta_estado="Pendiente",
    ).update(
        pago_commit_iniciado_en=ahora,
    )

    if actualizado != 1:
        try:
            consultar_pago_webpay(pago.id)
        except Exception:
            logger.exception(
                "Error recuperando el pago %s",
                pago.id,
            )

        pago.refresh_from_db()

        if pago.pago_estado == "Aprobado":
            return mostrar_resultado(
                pago,
                "¡Pago aprobado! Tu inscripción "
                "está confirmada.",
                True,
            )

        return mostrar_resultado(
            pago,
            "Esta transacción ya está siendo "
            "procesada o necesita conciliación. "
            "No se realizará otro cobro.",
        )

    try:
        respuesta = confirmar_transaccion_webpay(
            token_ws
        )

        resultado = registrar_resultado_webpay(
            pago.id,
            respuesta,
        )

    except Exception:
        logger.exception(
            "Error confirmando el pago %s",
            pago.id,
        )

        try:
            consultar_pago_webpay(pago.id)
        except Exception:
            logger.exception(
                "No fue posible recuperar el pago %s",
                pago.id,
            )

        pago.refresh_from_db()

        if pago.pago_estado == "Aprobado":
            return mostrar_resultado(
                pago,
                "¡Pago aprobado! Tu inscripción "
                "fue confirmada.",
                True,
            )

        return mostrar_resultado(
            pago,
            "No pudimos completar la verificación "
            "del pago. La operación quedó registrada "
            "para conciliación. No vuelvas a pagar "
            "hasta conocer su resultado.",
        )

    pago.refresh_from_db()

    if resultado is True:
        return mostrar_resultado(
            pago,
            "¡Pago aprobado! Tu inscripción "
            "fue confirmada.",
            True,
        )

    if resultado is False:
        return mostrar_resultado(
            pago,
            "El pago no fue aprobado. "
            "Podrás intentar nuevamente "
            "cuando corresponda.",
        )

    return mostrar_resultado(
        pago,
        "La transacción necesita verificación. "
        "No realizaremos otro cobro mientras "
        "el resultado siga pendiente.",
    )
