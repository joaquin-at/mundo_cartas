from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from ..forms import AsistenciaForm, ResultadoTorneoForm
from ..models import Inscripcion, Juego, Liga, ReglaPuntuacionTorneo, ResultadoTorneo, Torneo
from .permisos import administrador_requerido

@administrador_requerido
def admin_resultados_torneos(request):
    torneos = (
        Torneo.objects
        .select_related("torneo_juego", "torneo_liga")
        .order_by("-torneo_inicio", "-pk")
    )
    ligas = (
        Liga.objects
        .select_related("liga_juego")
        .order_by("liga_nombre", "pk")
    )
    juegos = list(Juego.objects.order_by("juego_nombre"))
    juego_seleccionado = request.GET.get("juego", "")
    if juego_seleccionado in {str(juego.pk) for juego in juegos}:
        torneos = torneos.filter(torneo_juego_id=juego_seleccionado)
        ligas = ligas.filter(liga_juego_id=juego_seleccionado)
    else:
        juego_seleccionado = ""

    busqueda = request.GET.get("q", "").strip()[:100]
    if busqueda:
        torneos = torneos.filter(
            Q(torneo_nombre__icontains=busqueda)
            | Q(torneo_juego__juego_nombre__icontains=busqueda)
            | Q(torneo_liga__liga_nombre__icontains=busqueda)
        )
        ligas = ligas.filter(
            Q(liga_nombre__icontains=busqueda)
            | Q(liga_juego__juego_nombre__icontains=busqueda)
        )

    estado = request.GET.get("estado", "")
    if estado in dict(Torneo.ESTADOS):
        torneos = torneos.filter(torneo_estado=estado)
    else:
        estado = ""

    torneos = Paginator(torneos, 10).get_page(request.GET.get("pagina_torneos"))
    ligas = Paginator(ligas, 10).get_page(request.GET.get("pagina_ligas"))
    filtros = {clave: valor for clave, valor in {
        "q": busqueda, "juego": juego_seleccionado, "estado": estado,
    }.items() if valor}
    return render(request, "torneo/admin/resultados/admin_resultados.html", {
        "torneos": torneos,
        "ligas": ligas,
        "juegos": juegos,
        "juego_seleccionado": juego_seleccionado,
        "busqueda": busqueda,
        "estado": estado,
        "estados": Torneo.ESTADOS,
        "filtros_torneos": urlencode({**filtros, "pagina_ligas": ligas.number}),
        "filtros_ligas": urlencode({**filtros, "pagina_torneos": torneos.number}),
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
        try:
            resultado.save()
        except IntegrityError:
            form.add_error(
                "posicion_final",
                "Esa posición ya está asignada a otro jugador de este torneo.",
            )
        else:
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
@require_POST
def admin_guardar_asistencia(request, pk, inscripcion_id):
    with transaction.atomic():
        torneo = get_object_or_404(
            Torneo.objects.select_for_update(),
            pk=pk,
            torneo_estado="Finalizado",
        )
        inscripcion = get_object_or_404(
            Inscripcion.objects.select_related("inscripcion_usuario"),
            pk=inscripcion_id,
            inscripcion_torneo=torneo,
            inscripcion_estado="Confirmada",
        )
        form = AsistenciaForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Selecciona Presente o Ausente para guardar la asistencia.")
        else:
            asistencia = form.cleaned_data["asistencia"]
            cambios = Inscripcion.objects.filter(pk=inscripcion.pk).exclude(
                asistencia=asistencia,
            ).update(asistencia=asistencia)
            if cambios:
                messages.success(
                    request,
                    f"Asistencia de {inscripcion.inscripcion_usuario.username}: {asistencia.lower()}.",
                )
    return redirect("admin_resultados_detalle", pk=pk)
