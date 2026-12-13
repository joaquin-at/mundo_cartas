from datetime import timedelta
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from torneo.models import Inscripcion
from torneo.services import confirmar_inscripcion_gratuita

from ..conciliacion import consultar_pago_webpay, expirar_inscripciones_pendientes
from ..models import Pago, Venta
from ..services import obtener_o_crear_venta, reservar_cupo
from ..webpay import crear_transaccion_webpay


@login_required
def resumen_pago(request, inscripcion_id):
    expirar_inscripciones_pendientes()
    inscripcion = get_object_or_404(
        Inscripcion.objects.select_related(
            "inscripcion_torneo",
            "inscripcion_usuario",
        ),
        pk=inscripcion_id,
        inscripcion_usuario=request.user,
    )

    if inscripcion.inscripcion_estado != "Pendiente":
        messages.warning(
            request,
            "Esta inscripción no está pendiente de pago.",
        )
        return redirect("listar_torneos")

    if inscripcion.inscripcion_precio == 0:
        try:
            confirmar_inscripcion_gratuita(
                request.user,
                inscripcion.inscripcion_torneo_id,
            )
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
        else:
            messages.success(
                request,
                "Tu inscripción gratuita fue confirmada.",
            )
        return redirect("listar_torneos")

    try:
        venta = obtener_o_crear_venta(inscripcion.id)
    except ValidationError as error:
        messages.error(request, "; ".join(error.messages))
        return redirect("listar_torneos")

    return render(
        request,
        "pagos/resumen.html",
        {
            "inscripcion": inscripcion,
            "torneo": inscripcion.inscripcion_torneo,
            "venta": venta,
            "detalle": venta.detalle,
        },
    )


@login_required
@require_POST
def iniciar_pago_webpay(request, inscripcion_id):
    expirar_inscripciones_pendientes()

    inscripcion = get_object_or_404(
        Inscripcion,
        pk=inscripcion_id,
        inscripcion_usuario=request.user,
    )

    if (
        inscripcion.inscripcion_estado == "Pendiente"
        and inscripcion.inscripcion_precio == 0
    ):
        try:
            confirmar_inscripcion_gratuita(
                request.user,
                inscripcion.inscripcion_torneo_id,
            )
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
        else:
            messages.success(
                request,
                "Tu inscripción gratuita fue confirmada.",
            )
        return redirect("listar_torneos")

    try:
        venta = obtener_o_crear_venta(inscripcion.id)
    except ValidationError as error:
        messages.error(
            request,
            "; ".join(error.messages),
        )
        return redirect("listar_torneos")

    if venta.venta_estado != "Pendiente":
        messages.warning(
            request,
            "Esta inscripción ya no está pendiente de pago.",
        )
        return redirect("listar_torneos")

    torneo = inscripcion.inscripcion_torneo
    torneo.refresh_from_db()

    if torneo.torneo_estado != "Publicado":
        messages.error(
            request,
            "Este torneo ya no está disponible "
            "para inscripciones.",
        )
        return redirect(
            "resumen_pago",
            inscripcion_id=inscripcion.id,
        )
    
    if venta.venta_total <= 0:
        messages.error(
            request,
            "El monto de la venta no es válido.",
        )
        return redirect(
            "resumen_pago",
            inscripcion_id=inscripcion.id,
        )

    pagos_abiertos = list(
        Pago.objects.filter(
            pago_venta=venta,
            pago_estado__in=[
                "Pendiente",
                "Revision",
                "Incidencia",
            ],
        ).order_by("id")
    )

    for pago_anterior in pagos_abiertos:

        resultado = consultar_pago_webpay(
            pago_anterior.id
        )

        pago_anterior.refresh_from_db()

        if pago_anterior.pago_estado == "Aprobado":
            messages.success(
                request,
                "Tu pago ya fue aprobado y "
                "la inscripción fue confirmada.",
            )
            return redirect("listar_torneos")

        if pago_anterior.pago_estado in (
            "Rechazado",
            "Anulado",
            "Expirado",
        ):
            continue

        if resultado.get("resultado") == "INITIALIZED":
            mensaje = (
                "Tu intento anterior sigue sin completar "
                "en Transbank. Estamos verificando su "
                "resultado antes de permitir otro pago."
            )
        else:
            mensaje = (
                "Hay un intento de pago que necesita "
                "verificación. No iniciaremos otro cobro "
                "hasta resolverlo."
            )

        messages.warning(request, mensaje)

        return redirect(
            "resumen_pago",
            inscripcion_id=inscripcion.id,
        )

    try:
        with transaction.atomic():

            venta_actual = (
                Venta.objects
                .select_for_update()
                .get(pk=venta.pk)
            )

            if venta_actual.venta_estado != "Pendiente":
                messages.warning(
                    request,
                    "Esta venta ya no está pendiente.",
                )
                return redirect("listar_torneos")

            if Pago.objects.filter(
                pago_venta=venta_actual,
                pago_estado__in=[
                    "Pendiente",
                    "Revision",
                    "Incidencia",
                ],
            ).exists():

                messages.warning(
                    request,
                    "Ya existe un intento de pago "
                    "en proceso o en revisión.",
                )

                return redirect(
                    "resumen_pago",
                    inscripcion_id=inscripcion.id,
                )

            reservar_cupo(inscripcion.id)

            orden_compra = (
                f"MC-{venta_actual.pk}-{uuid4().hex[:12]}"
            )

            pago = Pago.objects.create(
                pago_venta=venta_actual,
                pago_monto=venta_actual.venta_total,
                pago_estado="Pendiente",
                pago_metodo="Webpay",
                pago_orden_compra=orden_compra,
                pago_revisar_desde=(
                    timezone.now()
                    + timedelta(minutes=5)
                ),
            )

    except ValidationError as error:
        messages.error(
            request,
            "; ".join(error.messages)
        )
        return redirect("listar_torneos")


    except IntegrityError:

        messages.warning(
            request,
            "Ya se está procesando otro intento "
            "de pago para esta inscripción.",
        )

        return redirect(
            "resumen_pago",
            inscripcion_id=inscripcion.id,
        )

    except OperationalError:

        messages.error(
            request,
            "El sistema de pagos está ocupado. "
            "Vuelve a intentarlo en unos momentos.",
        )

        return redirect(
            "resumen_pago",
            inscripcion_id=inscripcion.id,
        )


    url_retorno = request.build_absolute_uri(
        reverse("retorno_webpay")
    )

    try:
        respuesta = crear_transaccion_webpay(
            orden_compra=orden_compra,
            sesion_id=f"MC-{request.user.pk}-{pago.pk}",
            monto=venta_actual.venta_total,
            url_retorno=url_retorno,
        )

        token = respuesta["token"]
        url_webpay = respuesta["url"]

        pago.pago_token = token
        pago.save(
            update_fields=["pago_token"]
        )

    except Exception:

        pago.pago_estado = "Revision"
        pago.save(
            update_fields=["pago_estado"]
        )

        messages.error(
            request,
            "No fue posible iniciar Webpay. "
            "El intento quedó registrado para revisión.",
        )
        return redirect(
            "resumen_pago",
            inscripcion_id=inscripcion.id,
        )

    return render(
        request,
        "pagos/redirect_webpay.html",
        {
            "url_webpay": url_webpay,
            "token": token,
        },
    )