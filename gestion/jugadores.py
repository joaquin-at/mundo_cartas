from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.debug import sensitive_post_parameters

from registro.forms import CustomUserCreationForm, PerfilUsuarioForm, RestablecerContrasenaForm
from registro.correos import CORREO_DUPLICADO, es_correo_duplicado
from registro.models import Perfil, Rol
from torneo.models import ResultadoTorneo
from .forms import ConfirmarAccionJugadorForm, SolicitudDesactivacionForm
from .views import _exigir_administrador, _mostrar_perfil


def _jugadores():
    return get_user_model().objects.filter(
        perfil__rol__nombre="Jugador", is_staff=False, is_superuser=False,
    ).select_related("perfil__rol")


def _buscar_jugador(pk, bloquear=False):
    if pk > 9223372036854775807:
        raise Http404
    jugadores = _jugadores()
    if bloquear:
        jugadores = jugadores.select_for_update()
    return get_object_or_404(jugadores, pk=pk)


def _estadisticas_jugadores(jugadores_ids):
    estadisticas = {}
    resultados = ResultadoTorneo.objects.filter(
        inscripcion__inscripcion_usuario_id__in=jugadores_ids,
        inscripcion__inscripcion_estado="Confirmada",
        inscripcion__inscripcion_torneo__torneo_estado="Finalizado",
        participo=True,
    ).values(
        "inscripcion__inscripcion_usuario_id",
        "victorias",
        "empates",
        "derrotas",
        "posicion_final",
        "puntos_torneo_guardados",
    )

    for resultado in resultados:
        jugador_id = resultado["inscripcion__inscripcion_usuario_id"]
        fila = estadisticas.setdefault(jugador_id, {
            "puntos": 0,
            "torneos_jugados": 0,
            "victorias": 0,
            "top4": 0,
            "partidas": 0,
            "win_rate": 0,
        })
        victorias = resultado["victorias"] or 0
        empates = resultado["empates"] or 0
        derrotas = resultado["derrotas"] or 0
        fila["puntos"] += resultado["puntos_torneo_guardados"] or 0
        fila["torneos_jugados"] += 1
        fila["victorias"] += victorias
        fila["partidas"] += victorias + empates + derrotas
        if resultado["posicion_final"] is not None and resultado["posicion_final"] <= 4:
            fila["top4"] += 1

    for fila in estadisticas.values():
        if fila["partidas"]:
            fila["win_rate"] = round(fila["victorias"] * 100 / fila["partidas"], 1)
    return estadisticas


@login_required
def admin_listar_jugadores(request):
    _exigir_administrador(request)
    jugadores = _jugadores()
    busqueda = request.GET.get("q", "").strip()[:100]
    estado = request.GET.get("estado", "todos")
    if estado not in ("todos", "activos", "inactivos", "solicitudes"):
        estado = "todos"
    if busqueda:
        jugadores = jugadores.filter(
            Q(username__icontains=busqueda) | Q(first_name__icontains=busqueda)
            | Q(last_name__icontains=busqueda) | Q(email__icontains=busqueda)
            | Q(perfil__telefono__icontains=busqueda)
            | Q(perfil__ciudad__icontains=busqueda)
        )
    if estado in ("activos", "inactivos"):
        jugadores = jugadores.filter(is_active=estado == "activos")
    elif estado == "solicitudes":
        jugadores = jugadores.filter(is_active=True, perfil__desactivacion_solicitada_el__isnull=False)
    pagina = Paginator(jugadores.order_by("username", "pk"), 20).get_page(request.GET.get("pagina"))
    estadisticas = _estadisticas_jugadores([jugador.pk for jugador in pagina])
    for jugador in pagina:
        jugador.estadisticas = estadisticas.get(jugador.pk, {
            "puntos": 0,
            "torneos_jugados": 0,
            "victorias": 0,
            "top4": 0,
            "partidas": 0,
            "win_rate": 0,
        })
    filtros = urlencode({"q": busqueda, "estado": estado})
    return render(request, "gestion/jugadores/admin_jugadores.html", {
        "jugadores": pagina, "busqueda": busqueda, "estado": estado,
        "filtros": filtros,
    })


@login_required
def admin_detalle_jugador(request, pk):
    _exigir_administrador(request)
    jugador = _buscar_jugador(pk)
    estadisticas = _estadisticas_jugadores([jugador.pk]).get(jugador.pk, {
        "puntos": 0,
        "torneos_jugados": 0,
        "victorias": 0,
        "top4": 0,
        "partidas": 0,
        "win_rate": 0,
    })
    historial = (
        ResultadoTorneo.objects.filter(
            inscripcion__inscripcion_usuario=jugador,
            inscripcion__inscripcion_estado="Confirmada",
            inscripcion__inscripcion_torneo__torneo_estado="Finalizado",
            participo=True,
        ).select_related(
            "inscripcion__inscripcion_torneo__torneo_juego",
            "inscripcion__inscripcion_torneo__torneo_liga",
        ).order_by(
            "-inscripcion__inscripcion_torneo__torneo_inicio",
            "-pk",
        )
    )
    return render(request, "gestion/jugadores/admin_jugador_detalle.html", {
        "jugador": jugador,
        "estadisticas": estadisticas,
        "historial": historial,
        "historial_asistencia": jugador.inscripciones.filter(
            inscripcion_estado="Confirmada",
            inscripcion_torneo__torneo_estado="Finalizado",
        ).select_related("inscripcion_torneo__torneo_juego").order_by(
            "-inscripcion_torneo__torneo_inicio", "-pk",
        ),
    })


@login_required
@require_http_methods(["GET", "POST"])
def admin_crear_jugador(request):
    _exigir_administrador(request)
    form = CustomUserCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                usuario = form.save()
                rol, _ = Rol.objects.get_or_create(nombre="Jugador")
                Perfil.objects.create(
                    user=usuario,
                    rol=rol,
                    telefono=form.cleaned_data["telefono"],
                    ciudad=form.cleaned_data["ciudad"],
                )
        except IntegrityError as error:
            if es_correo_duplicado(error):
                form.add_error("email", CORREO_DUPLICADO)
            else:
                form.add_error(None, "No se pudo crear la cuenta. Comprueba el nombre de usuario y vuelve a intentarlo.")
        else:
            messages.success(request, "Jugador creado correctamente.")
            return redirect("admin_listar_jugadores")
    return render(request, "gestion/jugadores/admin_jugador_formulario.html", {
        "form": form, "titulo": "Crear jugador", "texto_boton": "Crear jugador",
        "descripcion": "La cuenta se creará activa y con el rol Jugador. Todos los campos marcados con * son obligatorios.",
    })


@login_required
@require_http_methods(["GET", "POST"])
def admin_editar_jugador(request, pk):
    _exigir_administrador(request)
    jugador = _buscar_jugador(pk)
    form = PerfilUsuarioForm(request.POST if request.method == "POST" else None, instance=jugador)
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except IntegrityError as error:
            if not es_correo_duplicado(error):
                raise
            form.add_error("email", CORREO_DUPLICADO)
        else:
            messages.success(request, "Datos del jugador actualizados correctamente.")
            return redirect("admin_listar_jugadores")
    return render(request, "gestion/jugadores/admin_jugador_formulario.html", {
        "form": form, "jugador": jugador, "titulo": "Editar jugador", "texto_boton": "Guardar cambios",
        "descripcion": "Actualiza sus datos personales. La contraseña, el rol y el historial se conservan.",
        "mostrar_cambio_contrasena": True,
    })


@login_required
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("new_password1", "new_password2")
def admin_cambiar_contrasena_jugador(request, pk):
    _exigir_administrador(request)
    jugador = _buscar_jugador(pk)
    form = RestablecerContrasenaForm(
        user=jugador, data=request.POST if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Contraseña del jugador restablecida correctamente.")
        return redirect("admin_listar_jugadores")
    return render(request, "gestion/jugadores/admin_jugador_formulario.html", {
        "form": form, "jugador": jugador, "titulo": "Restablecer contraseña",
        "texto_boton": "Guardar nueva contraseña",
        "descripcion": "Establece una nueva contraseña para este jugador. Sus sesiones anteriores dejarán de ser válidas. Su historial y el estado de su cuenta se conservan.",
    })


@login_required
@require_http_methods(["GET", "POST"])
def admin_estado_jugador(request, pk, accion):
    _exigir_administrador(request)
    opciones = {
        "desactivar": ("Desactivar jugador", "La cuenta perderá el acceso, pero conservará su perfil, torneos, pagos y comentarios."),
        "activar": ("Reactivar jugador", "El jugador podrá volver a iniciar sesión con su cuenta y contraseña actuales."),
        "rechazar": ("Rechazar solicitud", "La cuenta seguirá activa y el jugador podrá continuar utilizando la plataforma."),
    }
    if accion not in opciones:
        raise Http404
    jugador = _buscar_jugador(pk)
    form = ConfirmarAccionJugadorForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            jugador = _buscar_jugador(pk, bloquear=True)
            perfil = Perfil.objects.select_for_update().get(user=jugador)
            if accion == "rechazar" and not perfil.desactivacion_solicitada_el:
                messages.info(request, "El jugador ya no tiene una solicitud pendiente.")
                return redirect("admin_listar_jugadores")
            if accion != "rechazar":
                jugador.is_active = accion == "activar"
                jugador.save(update_fields=["is_active"])
            perfil.desactivacion_solicitada_el = None
            perfil.motivo_desactivacion = ""
            perfil.save(update_fields=["desactivacion_solicitada_el", "motivo_desactivacion"])
            from .notificaciones import crear_notificacion

            mensajes_jugador = {
                "desactivar": (
                    "El administrador desactivó tu cuenta. Si crees que es un error, contacta a Mundo Cartas."
                ),
                "activar": "Tu cuenta fue reactivada y ya puedes volver a iniciar sesión.",
                "rechazar": "El administrador rechazó tu solicitud de desactivación. Tu cuenta sigue activa.",
            }
            crear_notificacion(jugador, mensajes_jugador[accion], "info")
        mensajes = {
            "desactivar": "Cuenta desactivada. Su historial se conserva.",
            "activar": "Cuenta reactivada correctamente.",
            "rechazar": "Solicitud rechazada. La cuenta continúa activa.",
        }
        messages.success(request, mensajes[accion])
        return redirect("admin_listar_jugadores")
    titulo, descripcion = opciones[accion]
    return render(request, "gestion/jugadores/admin_jugador_formulario.html", {
        "form": form, "jugador": jugador, "titulo": titulo,
        "texto_boton": titulo, "descripcion": descripcion,
    })


@login_required
@require_POST
def solicitar_desactivacion(request):
    if not _jugadores().filter(pk=request.user.pk).exists():
        raise PermissionDenied
    form = SolicitudDesactivacionForm(request.POST)
    if not form.is_valid():
        return _mostrar_perfil(request, form_desactivacion=form)
    with transaction.atomic():
        perfil = Perfil.objects.select_for_update().get(user=request.user)
        if perfil.desactivacion_solicitada_el:
            messages.info(request, "Ya tienes una solicitud pendiente de revisión.")
        else:
            perfil.desactivacion_solicitada_el = timezone.now()
            perfil.motivo_desactivacion = form.cleaned_data["motivo"]
            perfil.save(update_fields=["desactivacion_solicitada_el", "motivo_desactivacion"])
            from .notificaciones import crear_notificacion

            crear_notificacion(
                request.user,
                "Tu solicitud para desactivar la cuenta fue enviada al administrador.",
                "info",
            )
            administradores = get_user_model().objects.filter(
                perfil__rol__nombre="Administrador",
                is_active=True,
            )
            for administrador in administradores.iterator():
                crear_notificacion(
                    administrador,
                    f"{request.user.username} solicitó desactivar su cuenta.",
                    "info",
                )
            messages.success(request, "Solicitud enviada. Tu cuenta seguirá activa hasta que el administrador la revise.")
    return redirect("mi_perfil")


@login_required
@require_POST
def cancelar_desactivacion(request):
    if not _jugadores().filter(pk=request.user.pk).exists():
        raise PermissionDenied
    Perfil.objects.filter(user=request.user).update(desactivacion_solicitada_el=None, motivo_desactivacion="")
    messages.success(request, "Solicitud cancelada. Tu cuenta continúa activa.")
    return redirect("mi_perfil")