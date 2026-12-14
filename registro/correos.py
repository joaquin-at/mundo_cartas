from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db.models.functions import Lower, Trim


CORREO_DUPLICADO = "Ya existe una cuenta con este correo electrónico."


def validar_correo_unico(correo, usuario_id=None):
    correo = correo.strip().lower()
    if correo:
        usuarios = User.objects.annotate(
            correo_normalizado=Lower(Trim("email")),
        ).filter(correo_normalizado=correo).exclude(pk=usuario_id)
        if usuarios.exists():
            raise ValidationError(CORREO_DUPLICADO)
    return correo


def es_correo_duplicado(error):
    return "usuario_email_unico" in str(error)