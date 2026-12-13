from django.contrib.auth.decorators import login_required
from django.contrib.messages import constants
from django.contrib.messages.storage.fallback import FallbackStorage
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Notificacion


LIMITE_NOTIFICACIONES = 20


class MensajesConHistorial(FallbackStorage):
    def add(self, level, message, extra_tags=""):
        if not message or int(level) < self.level:
            return
        super().add(level, message, extra_tags)
        if not self.request.user.is_authenticated:
            return

        tipo = {
            constants.SUCCESS: "success",
            constants.ERROR: "error",
            constants.WARNING: "warning",
        }.get(int(level), "info")
        with transaction.atomic():
            Notificacion.objects.create(
                usuario=self.request.user,
                mensaje=str(message),
                tipo=tipo,
            )
            antiguas = list(
                Notificacion.objects.filter(usuario=self.request.user)
                .values_list("pk", flat=True)[LIMITE_NOTIFICACIONES:]
            )
            if antiguas:
                Notificacion.objects.filter(
                    usuario=self.request.user, pk__in=antiguas,
                ).delete()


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