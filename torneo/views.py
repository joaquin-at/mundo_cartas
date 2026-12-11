import logging
from functools import wraps
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q
from django.db.models.deletion import ProtectedError, RestrictedError
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.views.decorators.http import require_http_methods, require_POST
from django.utils import timezone
from registro.models import Perfil
from .forms import ConfirmarEliminarTorneoForm, JuegoForm, LigaForm, PuntajeLigaForm, TorneoForm, ResultadoTorneoForm, ReglaPuntuacionTorneoForm
from .models import Inscripcion, Juego, Torneo, ResultadoTorneo, ReglaPuntuacionTorneo, Liga, PuntajeLiga
from .presentacion import normalizar_nombre
from .services import (
    confirmar_inscripcion_gratuita,
    obtener_clasificacion_liga,
    sincronizar_cupos_ocupados,
)


logger = logging.getLogger(__name__)


def administrador_requerido(vista):
    @wraps(vista)
    @login_required
    def wrapper(request, *args, **kwargs):
        es_administrador = Perfil.objects.filter(
            user=request.user,
            rol__nombre="Administrador"
        ).exists()

        if not es_administrador:
            raise PermissionDenied(
                "No tienes permisos de administrador."
            )
        return vista(request, *args, **kwargs)
    return wrapper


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


@administrador_requerido
def admin_listar_ligas(request):
    ligas = Liga.objects.select_related("liga_juego").annotate(
        total_torneos=Count("torneos")
    ).order_by("liga_inicio", "liga_nombre")
    return render(
        request,
        "torneo/admin/ligas/admin_ligas.html",
        {"ligas": ligas},
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_crear_liga(request):
    form = LigaForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Liga creada correctamente.")
        return redirect("admin_listar_ligas")
    return render(
        request,
        "torneo/admin/ligas/admin_liga_formulario.html",
        {
            "form": form,
            "titulo": "Crear liga",
            "texto_boton": "Crear liga",
        },
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_editar_liga(request, pk):
    liga = get_object_or_404(Liga, pk=pk)
    form = LigaForm(
        request.POST if request.method == "POST" else None,
        instance=liga,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Liga actualizada correctamente.")
        return redirect("admin_listar_ligas")
    return render(
        request,
        "torneo/admin/ligas/admin_liga_formulario.html",
        {
            "form": form,
            "liga": liga,
            "titulo": "Editar liga",
            "texto_boton": "Guardar cambios",
        },
    )


@administrador_requerido
def admin_detalle_liga(request, pk):
    liga = get_object_or_404(
        Liga.objects.select_related("liga_juego"),
        pk=pk,
    )
    torneos = list(
        liga.torneos.select_related("torneo_juego").order_by(
            "torneo_inicio",
            "pk",
        )
    )

    clasificados = list(
        ResultadoTorneo.objects.filter(
            inscripcion__inscripcion_torneo__torneo_liga=liga,
            inscripcion__inscripcion_torneo__torneo_estado="Finalizado",
            inscripcion__inscripcion_estado="Confirmada",
            participo=True,
            posicion_final=1,
        ).select_related(
            "inscripcion__inscripcion_usuario__perfil",
            "inscripcion__inscripcion_torneo",
        ).order_by("inscripcion__inscripcion_torneo__torneo_inicio")
    )
    clasificacion = obtener_clasificacion_liga(liga)
    clasificados_por_torneo = {
        resultado.inscripcion.inscripcion_torneo_id: resultado.inscripcion.inscripcion_usuario
        for resultado in clasificados
    }
    for torneo in torneos:
        torneo.clasificado_playoff = clasificados_por_torneo.get(torneo.pk)

    torneo_seleccionado = None
    torneo_id = request.GET.get("torneo", "")
    if torneo_id.isdigit():
        torneo_seleccionado = next(
            (torneo for torneo in torneos if torneo.pk == int(torneo_id)),
            None,
        )
    if torneo_seleccionado is None:
        torneo_seleccionado = next(
            (
                torneo for torneo in reversed(torneos)
                if torneo.torneo_estado == "Finalizado"
            ),
            None,
        )

    participantes = []
    podio = []
    if torneo_seleccionado and torneo_seleccionado.torneo_estado == "Finalizado":
        inscripciones = (
            Inscripcion.objects.filter(
                inscripcion_torneo=torneo_seleccionado,
                inscripcion_estado="Confirmada",
            ).select_related(
                "inscripcion_usuario__perfil",
                "resultado_torneo_nuevo",
            )
        )
        for inscripcion in inscripciones:
            inscripcion.resultado = getattr(
                inscripcion,
                "resultado_torneo_nuevo",
                None,
            )
            participantes.append(inscripcion)
        participantes.sort(
            key=lambda inscripcion: (
                inscripcion.resultado is None
                or inscripcion.resultado.posicion_final is None,
                inscripcion.resultado.posicion_final
                if inscripcion.resultado and inscripcion.resultado.posicion_final
                else 999999,
                inscripcion.inscripcion_usuario.username.casefold(),
            )
        )
        podio = [
            inscripcion for inscripcion in participantes
            if inscripcion.resultado
            and inscripcion.resultado.participo
            and inscripcion.resultado.posicion_final in (1, 2, 3)
        ]

    resto_participantes = [
        inscripcion for inscripcion in participantes
        if inscripcion not in podio
    ]

    return render(
        request,
        "torneo/admin/ligas/admin_detalle_liga.html",
        {
            "liga": liga,
            "torneos": torneos,
            "torneo_seleccionado": torneo_seleccionado,
            "clasificados": clasificados,
            "clasificados_count": len(clasificados),
            "clasificacion": clasificacion,
            "torneos_finalizados_count": sum(
                torneo.torneo_estado == "Finalizado" for torneo in torneos
            ),
            "podio": podio,
            "resto_participantes": resto_participantes,
        },
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_puntajes_liga(request, liga_id, torneo_id):
    liga = get_object_or_404(Liga, pk=liga_id)
    torneo = get_object_or_404(
        Torneo.objects.select_related("torneo_juego"),
        pk=torneo_id,
        torneo_liga=liga,
    )
    inscripciones = (
        Inscripcion.objects
        .filter(
            inscripcion_torneo=torneo,
            inscripcion_estado="Confirmada",
        )
        .select_related("inscripcion_usuario__perfil")
        .order_by("inscripcion_usuario__username")
    )

    participantes = []
    for inscripcion in inscripciones:
        resultado = PuntajeLiga.objects.filter(
            inscripcion=inscripcion,
        ).first()
        if resultado is None:
            resultado = PuntajeLiga(inscripcion=inscripcion)

        form = PuntajeLigaForm(
            request.POST
            if request.method == "POST"
            and request.POST.get("inscripcion_id") == str(inscripcion.pk)
            else None,
            instance=resultado,
        )

        if (
            request.method == "POST"
            and request.POST.get("inscripcion_id") == str(inscripcion.pk)
            and form.is_valid()
        ):
            resultado = form.save(commit=False)
            resultado.inscripcion = inscripcion
            resultado.save()
            messages.success(
                request,
                f"Puntaje guardado para {inscripcion.inscripcion_usuario.username}.",
            )
            return redirect(
                "admin_puntajes_liga",
                liga_id=liga.pk,
                torneo_id=torneo.pk,
            )

        participantes.append({
            "inscripcion": inscripcion,
            "form": form,
            "puntaje_guardado": resultado.pk is not None,
        })

    return render(
        request,
        "torneo/admin/ligas/admin_puntajes_liga.html",
        {
            "liga": liga,
            "torneo": torneo,
            "participantes": participantes,
        },
    )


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

    return render(
        request,
        "torneo/admin/torneos/admin_listar.html",
        {
            "torneos": torneos,
            "liga_filtro": liga_filtro,
            "liga_objetivo": liga_objetivo,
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
        initial["torneo_liga"] = get_object_or_404(Liga, pk=int(liga_id))
    form = TorneoForm(instance=torneo, initial=initial)
    if request.method == "POST":
        form = TorneoForm(request.POST, instance=torneo)
        if form.is_valid():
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


@administrador_requerido
@require_http_methods(["GET"])
def admin_listar_juegos(request):
    juegos = Juego.objects.annotate(
        total_torneos=Count("torneos", distinct=True),
        total_ligas=Count("ligas", distinct=True),
    ).order_by("juego_nombre")
    busqueda = request.GET.get("q", "").strip()[:100]
    estado = request.GET.get("estado", "todos")
    if estado not in {"todos", "activos", "inactivos"}:
        estado = "todos"
    if estado != "todos":
        juegos = juegos.filter(
            juego_activo=(estado == "activos")
        )
    filtro = normalizar_nombre(busqueda)

    juegos = [
        juego for juego in juegos
        if not filtro
        or filtro in normalizar_nombre(juego.juego_nombre)
    ]

    return render(
        request,
        "torneo/admin/juegos/admin_juegos.html",
        {
            "juegos": juegos,
            "busqueda": busqueda,
            "estado": estado,
            "total": len(juegos),
        }
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_crear_juego(request):
    form = JuegoForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Juego creado correctamente."
        )
        return redirect("admin_listar_juegos")
    return render(
        request,
        "torneo/admin/juegos/admin_juego_formulario.html",
        {
            "form": form,
            "titulo": "Crear juego",
            "texto_boton": "Crear juego",
        }
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_actualizar_juego(request, pk):
    juego = get_object_or_404(Juego, pk=pk)

    form = JuegoForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=juego
    )

    if request.method == "POST" and form.is_valid():
        form.save()

        messages.success(
            request,
            "Juego actualizado correctamente."
        )
        return redirect("admin_listar_juegos")
    return render(
        request,
        "torneo/admin/juegos/admin_juego_formulario.html",
        {
            "form": form,
            "juego": juego,
            "titulo": "Editar juego",
            "texto_boton": "Guardar cambios",
        }
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_desactivar_juego(request, pk):
    juego = get_object_or_404(Juego, pk=pk)

    if request.method == "POST":
        if juego.juego_activo:
            juego.juego_activo = False
            juego.save(update_fields=["juego_activo"])

            messages.success(
                request,
                "Juego desactivado. Sus torneos y ligas se conservan."
            )
        return redirect("admin_listar_juegos")
    return render(
        request,
        "torneo/admin/juegos/admin_juego_desactivar.html",
        {"juego": juego}
    )


@administrador_requerido
def admin_resultados_torneos(request):
    torneos = (
        Torneo.objects
        .select_related("torneo_juego", "torneo_liga")
        .order_by("-torneo_inicio")
    )
    ligas = (
        Liga.objects
        .select_related("liga_juego")
        .order_by("liga_nombre")
    )
    return render(request, "torneo/admin/resultados/admin_resultados.html", {
        "torneos": torneos,
        "ligas": ligas,
    })


@administrador_requerido
def admin_resultados_detalle(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)

    inscripciones = (
        Inscripcion.objects
        .filter(
            inscripcion_torneo=torneo,
            inscripcion_estado="Confirmada",
        )
        .select_related("inscripcion_usuario__perfil", "resultado_torneo_nuevo")
        .order_by("inscripcion_usuario__username")
    )

    for inscripcion in inscripciones:
        inscripcion.puntos_torneo = None

        resultado = getattr(
            inscripcion,
            "resultado_torneo_nuevo",
            None
        )

        if resultado is not None and resultado.participo:
            inscripcion.puntos_torneo = resultado.puntos_torneo_guardados
    return render(request, "torneo/admin/resultados/admin_resultados_detalle.html", {
        "torneo": torneo,
        "inscripciones": inscripciones,
    })


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_registrar_resultado(request, pk, inscripcion_id):
    torneo = get_object_or_404(
        Torneo,
        pk=pk,
        torneo_estado="Finalizado",
    )

    inscripcion = get_object_or_404(
        Inscripcion,
        pk=inscripcion_id,
        inscripcion_torneo=torneo,
        inscripcion_estado="Confirmada",
    )

    resultado = ResultadoTorneo.objects.filter(
        inscripcion=inscripcion
    ).first()
    if resultado is None:
        resultado = ResultadoTorneo(inscripcion=inscripcion)

    form = ResultadoTorneoForm(
        request.POST if request.method == "POST" else None,
        instance=resultado,
    )

    if request.method == "POST" and form.is_valid():
        resultado = form.save(commit=False)
        resultado.inscripcion = inscripcion
        if resultado.participo:
            if (
                resultado.puntos_victoria_aplicados is None
                or resultado.puntos_empate_aplicados is None
                or resultado.puntos_derrota_aplicados is None
            ):
                regla, _ = ReglaPuntuacionTorneo.objects.get_or_create(
                    nombre="Puntuación estándar",
                )

                resultado.puntos_victoria_aplicados = regla.puntos_victoria
                resultado.puntos_empate_aplicados = regla.puntos_empate
                resultado.puntos_derrota_aplicados = regla.puntos_derrota

            resultado.puntos_torneo_guardados = (
                resultado.victorias * resultado.puntos_victoria_aplicados
                + resultado.empates * resultado.puntos_empate_aplicados
                + resultado.derrotas * resultado.puntos_derrota_aplicados
            )
        else:
            resultado.puntos_torneo_guardados = None
        resultado.save()

        messages.success(
            request,
            "Resultado guardado correctamente.",
        )
        return redirect("admin_resultados_detalle", pk=torneo.pk)
    return render(request, "torneo/admin/resultados/admin_resultado_form.html", {
        "torneo": torneo,
        "inscripcion": inscripcion,
        "form": form,
    })


@administrador_requerido
def admin_clasificacion_liga(request, pk):
    liga = get_object_or_404(Liga, pk=pk)
    clasificacion = obtener_clasificacion_liga(liga)
    return render(
        request,
        "torneo/admin/ligas/admin_clasificacion_liga.html",
        {
            "liga": liga,
            "clasificacion": clasificacion,
        }
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_configurar_puntuacion(request):
    regla, _ = ReglaPuntuacionTorneo.objects.get_or_create(
        nombre="Puntuación estándar",
    )
    form = ReglaPuntuacionTorneoForm(
        request.POST if request.method == "POST" else None,
        instance=regla,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Reglas de puntuación actualizadas correctamente.",
        )
        return redirect("admin_configurar_puntuacion")
    return render(
        request,
        "torneo/admin/puntuacion/admin_configurar_puntuacion.html",
        {
            "form": form,
            "regla": regla,
        },
    )
