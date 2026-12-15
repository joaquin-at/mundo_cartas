import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F, Q
from django.db.models.deletion import ProtectedError, RestrictedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from ..forms import ConfirmarEliminarTorneoForm, TorneoForm
from ..models import MAX_TORNEOS_POR_LIGA, Inscripcion, Juego, Liga, Torneo
from ..services import sincronizar_cupos_ocupados
from .permisos import administrador_requerido

logger = logging.getLogger(__name__)


@administrador_requerido
def admin_listar_torneos(request):
    for torneo in Torneo.objects.only("pk").iterator():
        sincronizar_cupos_ocupados(torneo.pk)

    torneos = (
        Torneo.objects
        .select_related("torneo_juego", "torneo_liga")
        .order_by("-torneo_inicio")
    )
    liga_filtro = None
    liga_id = request.GET.get("liga", "")
    if liga_id.isdigit():
        liga_filtro = get_object_or_404(Liga, pk=int(liga_id))
        torneos = torneos.filter(torneo_liga=liga_filtro)

    liga_objetivo = None
    asociar_liga_id = request.GET.get("asociar_liga", "")
    if asociar_liga_id.isdigit():
        liga_objetivo = get_object_or_404(Liga, pk=int(asociar_liga_id))
    total_torneos_liga_objetivo = (
        liga_objetivo.torneos.count() if liga_objetivo else 0
    )

    juegos = list(Juego.objects.order_by("juego_nombre"))
    juego_seleccionado = request.GET.get("juego", "")
    if juego_seleccionado in {str(juego.pk) for juego in juegos}:
        torneos = torneos.filter(torneo_juego_id=juego_seleccionado)
    else:
        juego_seleccionado = ""

    busqueda = request.GET.get("q", "").strip()[:100]
    if busqueda:
        torneos = torneos.filter(
            Q(torneo_nombre__icontains=busqueda)
            | Q(torneo_juego__juego_nombre__icontains=busqueda)
            | Q(torneo_liga__liga_nombre__icontains=busqueda)
        )

    filtros_liga = {}
    if liga_filtro:
        filtros_liga["liga"] = liga_filtro.pk
    if liga_objetivo:
        filtros_liga["asociar_liga"] = liga_objetivo.pk

    return render(
        request,
        "torneo/admin/torneos/admin_listar.html",
        {
            "torneos": torneos,
            "liga_filtro": liga_filtro,
            "liga_objetivo": liga_objetivo,
            "total_torneos_liga_objetivo": total_torneos_liga_objetivo,
            "max_torneos_liga": MAX_TORNEOS_POR_LIGA,
            "juegos": juegos,
            "juego_seleccionado": juego_seleccionado,
            "busqueda": busqueda,
            "total_torneos": torneos.count(),
            "hay_filtros": bool(busqueda or juego_seleccionado),
            "filtros_liga": urlencode(filtros_liga),
        }
    )


@administrador_requerido
def admin_crear_torneo(request):
    form = TorneoForm()
    if request.method == "POST":
        form = TorneoForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Torneo creado correctamente.")
            return redirect("admin_listar_torneos")
    return render(
        request,
        "torneo/admin/torneos/admin_torneo_formulario.html",
        {
            "form": form,
            "titulo": "Crear torneo",
            "texto_boton": "Crear torneo",
        }
    )


@administrador_requerido
def admin_actualizar_torneo(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    initial = {}
    liga_id = request.GET.get("liga", "")
    if liga_id.isdigit():
        liga_objetivo = get_object_or_404(Liga, pk=int(liga_id))
        if torneo.torneo_liga_id and torneo.torneo_liga_id != liga_objetivo.pk:
            messages.error(
                request,
                "Este torneo ya está asociado a otra liga y no se puede volver a asociar."
            )
            return redirect(f"{reverse('admin_listar_torneos')}?asociar_liga={liga_objetivo.pk}")
        initial["torneo_liga"] = liga_objetivo
    form = TorneoForm(instance=torneo, initial=initial)
    if request.method == "POST":
        form = TorneoForm(request.POST, instance=torneo)
        if form.is_valid():
            liga_seleccionada = form.cleaned_data.get("torneo_liga")
            liga_seleccionada_id = liga_seleccionada.pk if liga_seleccionada else None
            if torneo.torneo_liga_id and liga_seleccionada_id != torneo.torneo_liga_id:
                form.add_error(
                    "torneo_liga",
                    "Este torneo ya está asociado a una liga y no se puede cambiar a otra."
                )
            else:
                form.save()
                messages.success(
                    request,
                    "Torneo actualizado correctamente."
                )
                return redirect("admin_listar_torneos")
    return render(
        request,
        "torneo/admin/torneos/admin_torneo_formulario.html",
        {
            "form": form,
            "torneo": torneo,
            "titulo": "Actualizar torneo",
            "texto_boton": "Guardar cambios",
        }
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_cancelar_torneo(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    if request.method == "POST":
        notificaciones = []
        pagos_por_devolver = 0
        cambio_realizado = False

        with transaction.atomic():
            # Coordinar la cancelación con los pagos que se estén confirmando.
            Torneo.objects.filter(pk=torneo.pk).update(
                torneo_cuposOcupados=F("torneo_cuposOcupados")
            )
            torneo = Torneo.objects.get(pk=torneo.pk)

            if torneo.torneo_estado == "Cancelado":
                messages.info(request, "El torneo ya estaba cancelado.")
            elif not torneo.puede_cancelarse:
                messages.error(request, "No puedes cancelar un torneo finalizado.")
            else:
                actualizado = Torneo.objects.filter(
                    pk=torneo.pk,
                    torneo_estado=torneo.torneo_estado,
                ).update(
                    torneo_estado="Cancelado",
                )

                if actualizado:
                    from pagos.models import Pago, Venta

                    inscripciones = Inscripcion.objects.filter(
                        inscripcion_torneo=torneo,
                        inscripcion_estado__in=["Pendiente", "Confirmada"],
                    ).select_related("inscripcion_usuario")

                    for inscripcion in inscripciones:
                        venta = (
                            Venta.objects
                            .filter(detalle__detalle_inscripcion=inscripcion)
                            .prefetch_related("pagos")
                            .first()
                        )
                        pagos = list(venta.pagos.all()) if venta else []
                        pago_cobrado = bool(
                            venta and venta.venta_estado == "Pagada"
                        )
                        pago_pendiente = False

                        for pago in pagos:
                            if pago.pago_estado == "Aprobado":
                                # Las devoluciones se gestionan desde
                                # la bandeja de incidencias de pagos.
                                pago.pago_estado = "Incidencia"
                                if not pago.pago_estado_transbank:
                                    pago.pago_estado_transbank = "AUTHORIZED"
                                if pago.pago_codigo_respuesta is None:
                                    pago.pago_codigo_respuesta = 0
                                pago.save(
                                    update_fields=[
                                        "pago_estado",
                                        "pago_estado_transbank",
                                        "pago_codigo_respuesta",
                                    ]
                                )
                                pago_cobrado = True
                                pagos_por_devolver += 1
                            elif (
                                pago.pago_estado == "Incidencia"
                                and pago.pago_estado_transbank == "AUTHORIZED"
                                and pago.pago_codigo_respuesta == 0
                            ):
                                pago_cobrado = True
                                pagos_por_devolver += 1

                            if pago.pago_estado in (
                                "Pendiente",
                                "Revision",
                                "Incidencia",
                            ):
                                pago_pendiente = True

                        if venta and venta.venta_estado != "Pagada":
                            venta.venta_estado = "Cancelada"
                            venta.save(update_fields=["venta_estado"])

                        inscripcion.inscripcion_estado = "Cancelada"
                        inscripcion.inscripcion_reserva_hasta = None
                        inscripcion.save(
                            update_fields=[
                                "inscripcion_estado",
                                "inscripcion_reserva_hasta",
                            ]
                        )

                        jugador = inscripcion.inscripcion_usuario
                        asunto = f"Cancelación del torneo: {torneo.torneo_nombre}"

                        if pago_cobrado:
                            detalle_pago = (
                                "Tu pago fue aprobado. La inscripción quedó cancelada y "
                                "el pago fue enviado a administración para gestionar "
                                "la devolución. No realices otro pago."
                            )
                        elif pago_pendiente:
                            detalle_pago = (
                                "El estado de tu pago todavía está en revisión. "
                                "No realices otro pago; administración verificará "
                                "el resultado y te informará."
                            )
                        else:
                            detalle_pago = (
                                "Tu inscripción quedó cancelada. No se registró "
                                "ningún pago aprobado para esta inscripción."
                            )

                        from gestion.notificaciones import crear_notificacion

                        if pago_cobrado:
                            mensaje_notificacion = (
                                f"Se canceló el torneo «{torneo.torneo_nombre}». "
                                "Tu pago quedó pendiente de devolución; administración te avisará cuando la registre."
                            )
                            tipo_notificacion = "warning"
                        elif pago_pendiente:
                            mensaje_notificacion = (
                                f"Se canceló el torneo «{torneo.torneo_nombre}». "
                                "Tu pago continúa en revisión; no intentes pagar nuevamente."
                            )
                            tipo_notificacion = "warning"
                        else:
                            mensaje_notificacion = (
                                f"Se canceló el torneo «{torneo.torneo_nombre}» y tu inscripción quedó anulada."
                            )
                            tipo_notificacion = "info"

                        crear_notificacion(
                            jugador,
                            mensaje_notificacion,
                            tipo_notificacion,
                        )

                        cuerpo = (
                            f"Hola {jugador.username},\n\n"
                            f"Te informamos que el torneo "
                            f"\"{torneo.torneo_nombre}\" fue cancelado.\n\n"
                            f"{detalle_pago}\n\n"
                            "Mundo Cartas"
                        )
                        notificaciones.append((jugador.email, asunto, cuerpo))

                    sincronizar_cupos_ocupados(torneo.pk)
                    cambio_realizado = True
                else:
                    messages.error(
                        request,
                        "El torneo cambió de estado. Recarga la página y vuelve a intentarlo.",
                    )

        if cambio_realizado:
            correos_enviados = 0
            correos_sin_enviar = 0

            for correo, asunto, cuerpo in notificaciones:
                if not correo:
                    correos_sin_enviar += 1
                    continue

                try:
                    correo_enviado = send_mail(
                        asunto,
                        cuerpo,
                        settings.DEFAULT_FROM_EMAIL,
                        [correo],
                        fail_silently=False,
                    )
                    if correo_enviado:
                        correos_enviados += 1
                    else:
                        correos_sin_enviar += 1
                except Exception:
                    correos_sin_enviar += 1
                    logger.exception(
                        "No se pudo enviar el aviso de cancelación a %s",
                        correo,
                    )

            messages.success(
                request,
                f"Torneo cancelado. Se cancelaron {len(notificaciones)} "
                f"inscripciones y {pagos_por_devolver} pago(s) quedaron "
                "pendientes de devolución.",
            )

            if (
                notificaciones
                and settings.DEBUG
                and settings.EMAIL_BACKEND.endswith("console.EmailBackend")
            ):
                messages.info(
                    request,
                    "Modo de desarrollo: los avisos aparecen en la consola "
                    "del servidor y no se entregan por correo.",
                )

            if correos_sin_enviar:
                messages.warning(
                    request,
                    f"Se enviaron {correos_enviados} de "
                    f"{len(notificaciones)} avisos. Revisa el correo "
                    "configurado para la aplicación.",
                )
        return redirect("admin_listar_torneos")

    inscripciones_afectadas = Inscripcion.objects.filter(
        inscripcion_torneo=torneo,
        inscripcion_estado__in=["Pendiente", "Confirmada"],
    ).count()

    from pagos.models import Pago

    pagos_por_devolver = Pago.objects.filter(
        pago_venta__detalle__detalle_inscripcion__inscripcion_torneo=torneo,
    ).filter(
        Q(pago_estado="Aprobado")
        |
        Q(
            pago_estado="Incidencia",
            pago_estado_transbank="AUTHORIZED",
            pago_codigo_respuesta=0,
        )
    ).count()

    return render(
        request,
        "torneo/admin/torneos/admin_cancelar.html",
        {
            "torneo": torneo,
            "inscripciones_afectadas": inscripciones_afectadas,
            "pagos_por_devolver": pagos_por_devolver,
        }
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_eliminar_torneo(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    form = ConfirmarEliminarTorneoForm(
        request.POST if request.method == "POST" else None
    )
    estado_respuesta = 200
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                torneo.delete()
        except (ProtectedError, RestrictedError):
            mensaje = "No se puede eliminar porque existen registros relacionados."
            if torneo.puede_cancelarse:
                mensaje += " Puedes cancelar el torneo para conservarlos."
            else:
                mensaje += " Se conserva su historial."
            form.add_error(None, mensaje)
            estado_respuesta = 409
        else:
            messages.success(
                request,
                "Torneo eliminado definitivamente."
            )
            return redirect("admin_listar_torneos")
    elif request.method == "POST":
        estado_respuesta = 400
    return render(
        request,
        "torneo/admin/torneos/admin_eliminar.html",
        {
            "torneo": torneo,
            "form": form,
        },
        status=estado_respuesta
    )
