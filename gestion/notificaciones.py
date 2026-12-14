from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Notificacion


LIMITE_NOTIFICACIONES = 20


def crear_notificacion(usuario, mensaje, tipo="info"):
    """Guarda un aviso importante dirigido a una persona."""
    if not usuario or not usuario.is_authenticated:
        return None

    with transaction.atomic():
        notificacion = Notificacion.objects.create(
            usuario=usuario,
            mensaje=str(mensaje),
            tipo=tipo,
        )
        antiguas = list(
            Notificacion.objects.filter(usuario=usuario)
            .values_list("pk", flat=True)[LIMITE_NOTIFICACIONES:]
        )
        if antiguas:
            Notificacion.objects.filter(
                usuario=usuario,
                pk__in=antiguas,
            ).delete()
    return notificacion


def notificaciones_navbar(request):
    notificaciones = []
    if request.user.is_authenticated:
        notificaciones = list(
            Notificacion.objects.filter(usuario=request.user)[:LIMITE_NOTIFICACIONES]
        )
    return {
        "notificaciones_navbar": notificaciones,
        "cantidad_notificaciones": len(notificaciones),
        "limite_notificaciones": LIMITE_NOTIFICACIONES,
    }


@login_required
@require_POST
def vaciar_notificaciones(request):
    Notificacion.objects.filter(usuario=request.user).delete()
    if "application/json" in request.headers.get("Accept", ""):
        return JsonResponse({"cantidad": 0})

    destino = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        destino, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ):
        destino = ""
    return redirect(destino or "inicio")