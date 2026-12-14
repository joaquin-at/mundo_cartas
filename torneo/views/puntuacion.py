from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from ..forms import ReglaPuntuacionTorneoForm
from ..models import ReglaPuntuacionTorneo
from .permisos import administrador_requerido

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