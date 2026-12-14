from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from registro.models import Perfil

from ..models import Inscripcion, Torneo
from ..services import confirmar_inscripcion_gratuita

def listar_torneos(request):
    from pagos.conciliacion import expirar_inscripciones_pendientes

    expirar_inscripciones_pendientes()
    torneos = (
        Torneo.objects
        .filter(
            torneo_estado="Publicado",
            torneo_juego__juego_activo=True,
            torneo_inicio__gt=timezone.now(),
        )
        .select_related("torneo_juego", "torneo_liga")
        .order_by("torneo_inicio")
    )
    return render(
        request,
        "torneo/publico/listar.html",
        {"torneos": torneos}
    )


@login_required
@require_POST
def solicitar_inscripcion(request, pk):
    from pagos.conciliacion import expirar_inscripciones_pendientes

    expirar_inscripciones_pendientes()
    torneo = get_object_or_404(Torneo.objects.select_related("torneo_juego"), pk=pk)
    es_jugador = Perfil.objects.filter(
        user=request.user,
        rol__nombre="Jugador"
    ).exists()

    if not es_jugador:
        messages.error(
            request,
            "Solo los jugadores pueden inscribirse en torneos."
        )
        return redirect("listar_torneos")

    if not torneo.torneo_juego.juego_activo:
        messages.error(
            request,
            "No puedes inscribirte porque el juego de este torneo está desactivado."
        )
        return redirect("listar_torneos")

    if torneo.torneo_inicio <= timezone.now():
        messages.error(
            request,
            "Este torneo ya comenzó y no acepta nuevas inscripciones."
        )
        return redirect("listar_torneos")

    if torneo.torneo_estado != "Publicado":
        messages.error(
            request,
            "Este torneo no está disponible para inscripciones."
        )
        return redirect("listar_torneos")

    inscripcion_existente = Inscripcion.objects.filter(
        inscripcion_usuario=request.user,
        inscripcion_torneo=torneo
    ).first()
    if inscripcion_existente is not None:
        if inscripcion_existente.inscripcion_estado == "Pendiente":
            if inscripcion_existente.inscripcion_precio == 0:
                try:
                    confirmar_inscripcion_gratuita(
                        request.user,
                        torneo.pk,
                    )
                except ValidationError as error:
                    messages.error(request, "; ".join(error.messages))
                    return redirect("listar_torneos")

                messages.success(
                    request,
                    "Tu inscripción gratuita fue confirmada.",
                )
                return redirect("listar_torneos")

            return redirect(
                "resumen_pago",
                inscripcion_id=inscripcion_existente.pk
            )
        if inscripcion_existente.inscripcion_estado == "Confirmada":
            messages.info(
                request,
                "Ya estás inscrito en este torneo."
            )
            return redirect("listar_torneos")

        messages.warning(
            request,
            "Esta inscripción está cancelada. "
            "No puedes generar otra automáticamente."
        )
        return redirect("listar_torneos")

    precio = torneo.torneo_precio

    if precio == 0:
        try:
            confirmar_inscripcion_gratuita(
                request.user,
                torneo.pk,
            )
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
            return redirect("listar_torneos")

        messages.success(
            request,
            "Tu inscripción gratuita fue confirmada.",
        )
        return redirect("listar_torneos")

    if torneo.cupos_disponibles <= 0:
        messages.error(
            request,
            "Este torneo no tiene cupos disponibles."
        )
        return redirect("listar_torneos")

    try:
        with transaction.atomic():
            inscripcion = Inscripcion.objects.create(
                inscripcion_usuario=request.user,
                inscripcion_torneo=torneo,
                inscripcion_estado="Pendiente",
                inscripcion_precio=precio
            )
    except IntegrityError:

        inscripcion = Inscripcion.objects.filter(
            inscripcion_usuario=request.user,
            inscripcion_torneo=torneo
        ).first()
        if (
            inscripcion is not None
            and inscripcion.inscripcion_estado == "Pendiente"
        ):
            return redirect(
                "resumen_pago",
                inscripcion_id=inscripcion.pk
            )

        messages.warning(
            request,
            "No fue posible crear la inscripción."
        )
        return redirect("listar_torneos")

    return redirect(
        "resumen_pago",
        inscripcion_id=inscripcion.pk
    )