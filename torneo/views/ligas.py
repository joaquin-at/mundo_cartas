from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError, RestrictedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from ..forms import ConfirmarEliminarLigaForm, LigaForm, PuntajeLigaForm
from ..models import (
    MAX_TORNEOS_POR_LIGA,
    Inscripcion,
    Juego,
    Liga,
    PuntajeLiga,
    Torneo,
)
from ..services import (
    CUPOS_PLAYOFF_LIGA,
    obtener_clasificacion_liga,
    obtener_clasificados_playoff,
)
from .permisos import administrador_requerido

@administrador_requerido
def admin_listar_ligas(request):
    ligas = Liga.objects.select_related("liga_juego").annotate(
        total_torneos=Count("torneos")
    ).order_by("liga_inicio", "liga_nombre", "pk")
    juegos = list(Juego.objects.order_by("juego_nombre"))
    juego_seleccionado = request.GET.get("juego", "")
    if juego_seleccionado in {str(juego.pk) for juego in juegos}:
        ligas = ligas.filter(liga_juego_id=juego_seleccionado)
    else:
        juego_seleccionado = ""

    estado = request.GET.get("estado", "")
    if estado in dict(Liga.ESTADOS):
        ligas = ligas.filter(liga_estado=estado)
    else:
        estado = ""

    busqueda = request.GET.get("q", "").strip()[:100]
    if busqueda:
        ligas = ligas.filter(
            Q(liga_nombre__icontains=busqueda)
            | Q(liga_juego__juego_nombre__icontains=busqueda)
        )

    pagina = Paginator(ligas, 6).get_page(request.GET.get("pagina"))
    filtros = {clave: valor for clave, valor in {
        "q": busqueda, "juego": juego_seleccionado, "estado": estado,
    }.items() if valor}
    return render(
        request,
        "torneo/admin/ligas/admin_ligas.html",
        {
            "ligas": pagina,
            "juegos": juegos,
            "juego_seleccionado": juego_seleccionado,
            "estado": estado,
            "estados": Liga.ESTADOS,
            "busqueda": busqueda,
            "filtros": urlencode(filtros),
            "max_torneos_liga": MAX_TORNEOS_POR_LIGA,
        },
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
@require_http_methods(["GET", "POST"])
def admin_eliminar_liga(request, pk):
    liga = get_object_or_404(
        Liga.objects.annotate(total_torneos=Count("torneos")),
        pk=pk,
    )
    if liga.total_torneos:
        return render(
            request,
            "torneo/admin/ligas/admin_eliminar_liga.html",
            {"liga": liga, "bloqueada": True},
        )

    form = ConfirmarEliminarLigaForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                liga_actualizada = Liga.objects.select_for_update().get(pk=pk)
                if liga_actualizada.torneos.exists():
                    return render(
                        request,
                        "torneo/admin/ligas/admin_eliminar_liga.html",
                        {"liga": liga_actualizada, "bloqueada": True},
                        status=409,
                    )
                liga_actualizada.delete()
        except (ProtectedError, RestrictedError):
            liga = get_object_or_404(
                Liga.objects.annotate(total_torneos=Count("torneos")),
                pk=pk,
            )
            return render(
                request,
                "torneo/admin/ligas/admin_eliminar_liga.html",
                {"liga": liga, "bloqueada": True},
                status=409,
            )

        messages.success(request, "Liga vacía eliminada correctamente.")
        return redirect("admin_listar_ligas")

    return render(
        request,
        "torneo/admin/ligas/admin_eliminar_liga.html",
        {"liga": liga, "form": form, "bloqueada": False},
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

    clasificados = obtener_clasificados_playoff(liga)
    clasificacion = obtener_clasificacion_liga(liga)
    inscripciones_clasificadas = {
        resultado.inscripcion_id for resultado in clasificados
    }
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
            inscripcion.clasificado_playoff = (
                inscripcion.pk in inscripciones_clasificadas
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
            "cupos_playoff": CUPOS_PLAYOFF_LIGA,
            "max_torneos_liga": MAX_TORNEOS_POR_LIGA,
            "total_torneos_liga": len(torneos),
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
