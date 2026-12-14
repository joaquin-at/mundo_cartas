from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.shortcuts import redirect
from .correos import CORREO_DUPLICADO, es_correo_duplicado
from .forms import CrearUsuarioAdminForm, EditarUsuarioAdminForm
from .models import Perfil, Rol


admin.site.unregister(User)


@admin.register(User)
class UsuarioAdmin(UserAdmin):
    form = EditarUsuarioAdminForm
    add_form = CrearUsuarioAdminForm
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Datos de contacto", {"fields": ("email",)}),
    )

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except IntegrityError as error:
            if not es_correo_duplicado(error):
                raise
            messages.error(request, CORREO_DUPLICADO)
            return redirect(request.get_full_path())


admin.site.register(Rol)
admin.site.register(Perfil)