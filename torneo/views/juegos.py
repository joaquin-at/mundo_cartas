from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from ..forms import JuegoForm
from ..models import Juego
from ..presentacion import normalizar_nombre
from .permisos import administrador_requerido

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