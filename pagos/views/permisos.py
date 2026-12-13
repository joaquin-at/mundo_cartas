from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from registro.models import Perfil


def administrador_requerido(vista):
    @wraps(vista)
    @login_required
    def wrapper(request, *args, **kwargs):
        es_administrador = Perfil.objects.filter(
            user=request.user,
            rol__nombre="Administrador",
        ).exists()

        if not es_administrador:
            raise PermissionDenied("No tienes permisos de administrador.")
        return vista(request, *args, **kwargs)
    return wrapper