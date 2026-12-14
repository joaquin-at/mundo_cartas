from torneo.presentacion import (
    normalizar_nombre as _nombre_normalizado,
    presentacion_juego as _presentacion_juego,
)
from torneo.services import obtener_ranking_por_juego
from torneo.services import sincronizar_cupos_ocupados
from django.db.models import Count, Q,  F, Sum
from torneo.models import Inscripcion, Juego, ResultadoTorneo, Torneo
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from registro.models import Perfil
from registro.forms import CambiarContrasenaForm, FotoPerfilForm, PerfilUsuarioForm
from registro.correos import CORREO_DUPLICADO, es_correo_duplicado
from django.contrib import messages
from django.views.decorators.http import require_http_methods , require_POST
from django.views.decorators.debug import sensitive_post_parameters
from .forms import ComentarioSugerenciaForm, NoticiaPortadaForm
from django.core.exceptions import PermissionDenied
from .models import ComentarioSugerencia, NoticiaPortada
from datetime import timedelta
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.core.paginator import Paginator
from django.db import IntegrityError, OperationalError, models, transaction
from django.http import Http404, QueryDict
from django.urls import reverse
from django.utils import timezone
from .forms import EliminarComentariosForm, RespuestaComentarioForm, SeleccionComentariosForm
from .forms import ConfirmarAccionJugadorForm, SolicitudDesactivacionForm

def inicioView(request):
    juegos = Juego.objects.filter(juego_activo=True).order_by("juego_nombre")[:9]
    tarjetas = [_presentacion_juego(juego) for juego in juegos]
    noticias = NoticiaPortada.objects.all().order_by("orden", "pk")
    return render(request, "gestion/inicio/index.html", {
        "tarjetas_inicio": tarjetas,
        "noticias_portada": noticias,
    })

@login_required
def panel_administrador(request):
    es_administrador = Perfil.objects.filter(
        user=request.user,
        rol__nombre="Administrador",
    ).exists()

    if not es_administrador:
        return redirect("inicio")

    return render(request, "gestion/administracion/panel_administrador.html")

@login_required
@require_http_methods(["GET", "POST"])
def mi_perfil(request):
    form = PerfilUsuarioForm(
        request.POST if request.method == "POST" else None,
        instance=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except IntegrityError as error:
            if not es_correo_duplicado(error):
                raise
            form.add_error("email", CORREO_DUPLICADO)
        else:
            messages.success(request, "Perfil actualizado correctamente.")
            return redirect("mi_perfil")
    return _mostrar_perfil(request, form_perfil=form)


@login_required
@require_POST
@sensitive_post_parameters("old_password", "new_password1", "new_password2")
def cambiar_contrasena(request):
    form = CambiarContrasenaForm(user=request.user, data=request.POST)
    if form.is_valid():
        usuario = form.save()
        update_session_auth_hash(request, usuario)
        messages.success(request, "Tu contraseña se actualizó correctamente.")
        return redirect(reverse("mi_perfil") + "#cambiar-contrasena")
    return _mostrar_perfil(request, form_contrasena=form)


def _mostrar_perfil(request, form_perfil=None, form_comentario=None, form_foto=None, form_desactivacion=None, form_contrasena=None):
    from pagos.conciliacion import expirar_inscripciones_pendientes

    expirar_inscripciones_pendientes()
    if form_perfil is None:
        form_perfil = PerfilUsuarioForm(instance=request.user)
    es_jugador = Perfil.objects.filter(user=request.user, rol__nombre="Jugador").exists()
    comentarios_usuario = None
    if es_jugador:
        if form_foto is None:
            form_foto = FotoPerfilForm(instance=request.user.perfil)
        if form_comentario is None:
            form_comentario = ComentarioSugerenciaForm()
        comentarios_usuario = Paginator(
            ComentarioSugerencia.objects.filter(usuario=request.user).order_by("-fecha_envio", "-pk"), 5
        ).get_page(request.GET.get("mensajes_pagina"))

    inscripciones = (
        Inscripcion.objects
        .filter(
            inscripcion_usuario=request.user,
            inscripcion_estado__in=["Pendiente", "Confirmada", "Cancelada"],
        )
        .select_related("inscripcion_torneo__torneo_juego")
    )

    torneos_inscritos = (
        inscripciones
        .filter(inscripcion_torneo__torneo_estado="Publicado")
        .order_by("inscripcion_torneo__torneo_inicio")
    )

    historial_reciente = (
        inscripciones
        .filter(
            inscripcion_torneo__torneo_estado__in=[
                "Finalizado",
                "Cancelado",
            ]
        )
        .order_by("-inscripcion_torneo__torneo_inicio")[:3]
    )

    puntos_totales = [
        fila
        for fila in obtener_ranking_por_juego()
        if fila["jugador_id"] == request.user.pk
    ]
    juegos_puntos_por_id = {
        fila["juego_id"]: fila["juego"]
        for fila in puntos_totales
    }
    juegos_puntos = [
        {"id": juego_id, "nombre": nombre}
        for juego_id, nombre in sorted(
            juegos_puntos_por_id.items(),
            key=lambda item: _nombre_normalizado(item[1]),
        )
    ]
    juego_puntos_seleccionado = request.GET.get("juego_puntos", "").strip()
    if juego_puntos_seleccionado not in {str(juego["id"]) for juego in juegos_puntos}:
        juego_puntos_seleccionado = ""
    busqueda_puntos = request.GET.get("buscar_puntos", "").strip()[:100]
    filtro_puntos = _nombre_normalizado(busqueda_puntos)
    puntos_por_juego = [
        fila for fila in puntos_totales
        if (not juego_puntos_seleccionado or str(fila["juego_id"]) == juego_puntos_seleccionado)
        and (not filtro_puntos or filtro_puntos in _nombre_normalizado(fila["juego"]))
    ]

    return render(request, "gestion/perfil/mi_perfil.html", {
        "form": form_perfil,
        "editar_perfil": form_perfil.is_bound or request.GET.get("editar") == "1",
        "torneos_inscritos": torneos_inscritos,
        "ahora": timezone.now(),
        "historial_reciente": historial_reciente,
        "puntos_por_juego": puntos_por_juego,
        "juegos_puntos": juegos_puntos,
        "juego_puntos_seleccionado": juego_puntos_seleccionado,
        "busqueda_puntos": busqueda_puntos,
        "es_jugador": es_jugador,
        "puede_solicitar_desactivacion": es_jugador and not request.user.is_staff and not request.user.is_superuser,
        "form_comentario": form_comentario,
        "comentarios_usuario": comentarios_usuario,
        "form_foto": form_foto,
        "form_desactivacion": form_desactivacion if form_desactivacion is not None else SolicitudDesactivacionForm(),
        "editar_foto": form_foto is not None and (form_foto.is_bound or request.GET.get("foto") == "1"),
        "form_contrasena": form_contrasena if form_contrasena is not None else CambiarContrasenaForm(user=request.user),
        "editar_contrasena": form_contrasena is not None and form_contrasena.is_bound,
    })


@login_required
@require_POST
def cancelar_inscripcion(request, inscripcion_id):
    if not Perfil.objects.filter(user=request.user, rol__nombre="Jugador").exists():
        raise PermissionDenied

    with transaction.atomic():
        inscripcion = get_object_or_404(
            Inscripcion.objects.select_for_update().select_related("inscripcion_torneo"),
            pk=inscripcion_id,
            inscripcion_usuario=request.user,
        )
        torneo = inscripcion.inscripcion_torneo

        if inscripcion.inscripcion_estado == "Cancelada":
            messages.info(request, "Esta inscripción ya estaba cancelada.")
            return redirect("mi_perfil")

        if (
            torneo.torneo_estado != "Publicado"
            or torneo.torneo_inicio <= timezone.now()
        ):
            messages.error(request, "Solo puedes cancelar antes del inicio de un torneo publicado.")
            return redirect("mi_perfil")

        # Serializa cambios de cupos y evita descontar dos veces una inscripción confirmada.
        Torneo.objects.filter(pk=torneo.pk).update(
            torneo_cuposOcupados=F("torneo_cuposOcupados")
        )
        inscripcion = Inscripcion.objects.select_for_update().get(pk=inscripcion.pk)
        if inscripcion.inscripcion_estado == "Cancelada":
            messages.info(request, "Esta inscripción ya estaba cancelada.")
            return redirect("mi_perfil")

        from pagos.models import Pago, Venta

        venta = Venta.objects.filter(detalle__detalle_inscripcion=inscripcion).first()
        hay_pago_aprobado = False
        if venta:
            pagos_aprobados = Pago.objects.filter(
                pago_venta=venta,
                pago_estado="Aprobado",
            )
            hay_pago_aprobado = pagos_aprobados.exists()
            pagos_aprobados.update(pago_estado="Incidencia")

            if not hay_pago_aprobado and venta.venta_estado == "Pendiente":
                venta.venta_estado = "Cancelada"
                venta.save(update_fields=["venta_estado"])

        inscripcion.inscripcion_estado = "Cancelada"
        inscripcion.inscripcion_reserva_hasta = None
        inscripcion.save(update_fields=["inscripcion_estado", "inscripcion_reserva_hasta"])
        sincronizar_cupos_ocupados(torneo.pk)

        from .notificaciones import crear_notificacion

        if hay_pago_aprobado:
            crear_notificacion(
                request.user,
                f"Cancelaste tu inscripción a «{torneo.torneo_nombre}». El pago quedó pendiente de devolución por administración.",
                "warning",
            )
        else:
            crear_notificacion(
                request.user,
                f"Cancelaste tu inscripción a «{torneo.torneo_nombre}».",
                "info",
            )

    if hay_pago_aprobado:
        messages.warning(
            request,
            "Inscripción cancelada. El pago quedó en Incidencias para que administración registre la devolución procesada.",
        )
    else:
        messages.success(request, "Tu inscripción fue cancelada correctamente.")
    return redirect("mi_perfil")


@login_required
@require_POST
def actualizar_foto_perfil(request):
    perfil = get_object_or_404(Perfil.objects.select_related("rol"), user=request.user)
    if perfil.rol.nombre != "Jugador":
        raise PermissionDenied
    foto_anterior = perfil.foto.name
    almacenamiento = perfil.foto.storage
    form = FotoPerfilForm(request.POST, request.FILES, instance=perfil)
    if form.is_valid():
        with transaction.atomic():
            perfil = form.save(commit=False)
            if form.cleaned_data["quitar_foto"]:
                perfil.foto = ""
            perfil.save(update_fields=["foto"])
            if foto_anterior and foto_anterior != perfil.foto.name:
                transaction.on_commit(lambda: almacenamiento.delete(foto_anterior))
        messages.success(request, "Tu foto de perfil se actualizó correctamente.")
        return redirect(reverse("mi_perfil") + "#mis-datos")
    return _mostrar_perfil(request, form_foto=form)

def clasificacion(request):
    if not request.user.is_authenticated:
        return render(
            request,
            "gestion/clasificacion/clasificacion.html",
            {"requiere_login": True},
        )

    ranking_completo = obtener_ranking_por_juego()
    juegos_por_id = {
        fila["juego_id"]: fila["juego"]
        for fila in ranking_completo
    }
    juegos_ranking = [
        {"id": juego_id, "nombre": nombre}
        for juego_id, nombre in sorted(
            juegos_por_id.items(),
            key=lambda item: _nombre_normalizado(item[1]),
        )
    ]
    juego_seleccionado = request.GET.get("juego", "").strip()
    if juego_seleccionado not in {str(juego["id"]) for juego in juegos_ranking}:
        juego_seleccionado = ""
    busqueda = request.GET.get("q", "").strip()[:100]
    filtro_busqueda = _nombre_normalizado(busqueda)
    ranking = [
        fila for fila in ranking_completo
        if (not juego_seleccionado or str(fila["juego_id"]) == juego_seleccionado)
        and (
            not filtro_busqueda
            or filtro_busqueda in _nombre_normalizado(fila["jugador"])
            or filtro_busqueda in _nombre_normalizado(fila["usuario"].get_full_name())
        )
    ]

    return render(
        request,
        "gestion/clasificacion/clasificacion.html",
        {
            "ranking": ranking,
            "juegos_ranking": juegos_ranking,
            "juego_seleccionado": juego_seleccionado,
            "busqueda": busqueda,
            "requiere_login": False,
        },
    )



def listar_juegos(request):
    ahora = timezone.now()
    juegos = Juego.objects.filter(juego_activo=True).annotate(
        torneos_publicados=Count(
            "torneos",
            filter=Q(
                torneos__torneo_estado="Publicado",
                torneos__torneo_inicio__gt=ahora,
            ),
        )
    ).order_by("juego_nombre")
    busqueda = request.GET.get("q", "").strip()[:100]
    filtro = _nombre_normalizado(busqueda)
    tarjetas = [
        _presentacion_juego(juego) for juego in juegos
        if not filtro or filtro in _nombre_normalizado(juego.juego_nombre)
    ]
    return render(request, "gestion/juegos/juegos.html", {"tarjetas": tarjetas, "busqueda": busqueda})


def detalle_juego(request, pk):
    juego = get_object_or_404(Juego, pk=pk, juego_activo=True)
    torneos = juego.torneos.filter(
        torneo_estado="Publicado",
        torneo_inicio__gt=timezone.now(),
    ).select_related("torneo_juego").order_by("torneo_inicio")
    return render(request, "gestion/juegos/detalle_juego.html", {
        "tarjeta": _presentacion_juego(juego), "juego": juego, "torneos": torneos,
    })

@login_required
def historial_torneos(request):
    
    historial = (
        Inscripcion.objects
        .filter(
            inscripcion_usuario=request.user,
            inscripcion_estado="Confirmada",
            inscripcion_torneo__torneo_estado__in=[
                "Finalizado",
                "Cancelado",
            ],
        )
        .select_related("inscripcion_torneo__torneo_juego")
        .order_by("-inscripcion_torneo__torneo_inicio")
    )

    return render(request, "gestion/perfil/historial_torneos.html", {
        "historial": historial,
    })


@login_required
@require_POST
def enviar_comentario_sugerencia(request):
    if not Perfil.objects.filter(user=request.user, rol__nombre="Jugador").exists():
        raise PermissionDenied

    form = ComentarioSugerenciaForm(request.POST)
    if form.is_valid():
        ahora = timezone.now()
        try:
            with transaction.atomic():
                # Serializa los envíos del mismo usuario en bases que admiten bloqueo de filas.
                get_user_model().objects.select_for_update().get(pk=request.user.pk)
                anteriores = ComentarioSugerencia.objects.filter(usuario=request.user)
                duplicado = anteriores.filter(
                    mensaje=form.cleaned_data["mensaje"],
                    fecha_envio__gte=ahora - timedelta(minutes=5),
                ).exists()
                if duplicado:
                    form.add_error(None, "Ya enviaste este mensaje. Puedes consultarlo en tus mensajes enviados.")
                elif anteriores.filter(fecha_envio__gte=ahora - timedelta(seconds=30)).exists():
                    form.add_error(None, "Espera 30 segundos entre envíos antes de enviar otro mensaje.")
                else:
                    comentario = form.save(commit=False)
                    comentario.usuario = request.user
                    comentario.tipo = "comentario"
                    comentario.save()
        except OperationalError as error:
            if "locked" not in str(error).lower():
                raise
            form.add_error(None, "Hay otro envío en curso. Espera unos segundos y vuelve a intentarlo.")
        if not form.errors:
            messages.success(request, "Tu comentario se envió correctamente.")
            return redirect(reverse("mi_perfil") + "#comentarios-sugerencias")

    return _mostrar_perfil(request, form_comentario=form)


@login_required
@require_POST
def eliminar_comentario_propio(request, pk):
    if not Perfil.objects.filter(user=request.user, rol__nombre="Jugador").exists():
        raise PermissionDenied

    form = ConfirmarAccionJugadorForm(request.POST)
    with transaction.atomic():
        comentario = get_object_or_404(
            ComentarioSugerencia.objects.select_for_update(),
            pk=pk,
            usuario=request.user,
        )
        if form.is_valid():
            comentario.delete()

    if form.errors:
        messages.error(request, "Confirma que deseas eliminar el comentario.")
    else:
        messages.success(request, "Tu comentario se eliminó correctamente.")

    comentarios = ComentarioSugerencia.objects.filter(usuario=request.user).order_by("-fecha_envio", "-pk")
    pagina = Paginator(comentarios, 5).get_page(request.POST.get("mensajes_pagina")).number
    return redirect(f"{reverse('mi_perfil')}?mensajes_pagina={pagina}#comentarios-sugerencias")


@login_required
def admin_noticias_portada(request):
    _exigir_administrador(request)
    noticias = NoticiaPortada.objects.all().order_by("orden", "pk")
    return render(request, "gestion/noticias/admin_listar.html", {
        "noticias": noticias,
        "limite_noticias": 3,
    })


@login_required
@require_http_methods(["GET", "POST"])
def admin_crear_noticia_portada(request):
    _exigir_administrador(request)
    form = NoticiaPortadaForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if NoticiaPortada.objects.count() >= 3:
            form.add_error(None, "El carrusel admite un máximo de 3 noticias. Elimina una antes de crear otra.")
        elif form.is_valid():
            form.save()
            messages.success(request, "La noticia se agregó al carrusel de portada.")
            return redirect("admin_noticias_portada")

    return render(request, "gestion/noticias/admin_formulario.html", {
        "form": form,
        "titulo": "Agregar noticia",
        "boton": "Agregar noticia",
    })


@login_required
@require_http_methods(["GET", "POST"])
def admin_editar_noticia_portada(request, pk):
    _exigir_administrador(request)
    noticia = get_object_or_404(NoticiaPortada, pk=pk)
    form = NoticiaPortadaForm(
        request.POST or None,
        request.FILES or None,
        instance=noticia,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "La noticia se actualizó correctamente.")
        return redirect("admin_noticias_portada")

    return render(request, "gestion/noticias/admin_formulario.html", {
        "form": form,
        "noticia": noticia,
        "titulo": "Editar noticia",
        "boton": "Guardar cambios",
    })


@login_required
@require_POST
def admin_eliminar_noticia_portada(request, pk):
    _exigir_administrador(request)
    noticia = get_object_or_404(NoticiaPortada, pk=pk)
    imagen = noticia.imagen
    noticia.delete()
    if imagen:
        imagen.delete(save=False)
    messages.success(request, "La noticia se eliminó del carrusel.")
    return redirect("admin_noticias_portada")


def _exigir_administrador(request):
    if not Perfil.objects.filter(user=request.user, rol__nombre="Administrador").exists():
        raise PermissionDenied


def _filtros_comentarios(datos):
    filtros = QueryDict(mutable=True)
    for clave, opciones in (
        ("estado", ("pendiente", "respondido", "revisado")),
        ("archivo", ("activos", "archivados", "todos")),
    ):
        valor = datos.get(clave, "")
        if valor in opciones:
            filtros[clave] = valor
    if filtros.get("estado") == "revisado":
        filtros["estado"] = "respondido"
    usuario = datos.get("usuario", "").strip()[:100]
    if usuario:
        filtros["usuario"] = usuario
    return filtros


def _volver_comentarios(request):
    datos = QueryDict(request.POST.get("filtros", ""))
    filtros = _filtros_comentarios(datos)
    pagina = datos.get("pagina", "")
    if pagina.isascii() and pagina.isdigit() and len(pagina) <= 10:
        filtros["pagina"] = pagina
    destino = reverse("admin_comentarios_sugerencias")
    return redirect(destino + ("?" + filtros.urlencode() if filtros else ""))


@login_required
def admin_comentarios_sugerencias(request):
    _exigir_administrador(request)
    filtros = _filtros_comentarios(request.GET)
    archivo = filtros.get("archivo", "activos")
    comentarios = ComentarioSugerencia.objects.select_related("usuario__perfil")
    if archivo != "todos":
        comentarios = comentarios.filter(archivado=archivo == "archivados")
    if filtros.get("estado") == "pendiente":
        comentarios = comentarios.filter(respuesta="")
    elif filtros.get("estado") == "respondido":
        comentarios = comentarios.exclude(respuesta="")
    if filtros.get("usuario"):
        comentarios = comentarios.filter(usuario__username__icontains=filtros["usuario"])
    comentarios = comentarios.annotate(
        orden_respuesta=models.Case(
            models.When(respuesta="", then=models.Value(0)),
            default=models.Value(1), output_field=models.IntegerField(),
        )
    )
    pagina = Paginator(comentarios.order_by("orden_respuesta", "-fecha_envio", "-pk"), 20).get_page(
        request.GET.get("pagina")
    )
    filtros_accion = filtros.copy()
    filtros_accion["pagina"] = pagina.number
    return render(request, "gestion/comentarios/admin_comentarios.html", {
        "comentarios": pagina, "archivo": archivo,
        "estado": filtros.get("estado", ""),
        "usuario": filtros.get("usuario", ""),
        "filtros": filtros.urlencode(), "filtros_accion": filtros_accion.urlencode(),
    })


def _seleccion_comentarios(request, eliminar=False):
    form = (EliminarComentariosForm if eliminar else SeleccionComentariosForm)(request.POST)
    if not form.is_valid():
        for errores in form.errors.values():
            for error in errores:
                messages.error(request, error)
        return None
    return ComentarioSugerencia.objects.filter(pk__in=form.cleaned_data["ids"])


@login_required
@require_POST
def admin_eliminar_comentarios(request):
    _exigir_administrador(request)
    comentarios = _seleccion_comentarios(request, eliminar=True)
    if comentarios is not None:
        with transaction.atomic():
            seleccion = list(comentarios.select_for_update())
            if not seleccion:
                messages.error(request, "Los mensajes seleccionados ya no existen.")
            elif any(not comentario.archivado for comentario in seleccion):
                messages.error(request, "Archiva los mensajes antes de eliminarlos definitivamente.")
            else:
                cantidad, _ = comentarios.delete()
                messages.success(request, f"Se eliminaron definitivamente {cantidad} mensaje(s).")
    return _volver_comentarios(request)


def _actualizar_archivo_comentarios(request, archivado):
    comentarios = _seleccion_comentarios(request)
    if comentarios is not None:
        cantidad = comentarios.filter(archivado=not archivado).update(archivado=archivado)
        if cantidad:
            accion = "archivaron" if archivado else "restauraron"
            messages.success(request, f"Se {accion} {cantidad} mensaje(s).")
        else:
            messages.info(request, "No había mensajes disponibles para realizar esa acción.")
    return _volver_comentarios(request)


@login_required
@require_POST
def admin_archivar_comentarios(request):
    _exigir_administrador(request)
    return _actualizar_archivo_comentarios(request, True)


@login_required
@require_POST
def admin_restaurar_comentarios(request):
    _exigir_administrador(request)
    return _actualizar_archivo_comentarios(request, False)


@login_required
@require_POST
def admin_cambiar_estado_comentario(request, pk):
    _exigir_administrador(request)
    if pk > 9223372036854775807:
        raise Http404
    get_object_or_404(ComentarioSugerencia, pk=pk)
    filtros = QueryDict(mutable=True)
    filtros["filtros"] = request.POST.get("filtros", "")
    return redirect(reverse("admin_responder_comentario", args=[pk]) + "?" + filtros.urlencode())


@login_required
@require_http_methods(["GET", "POST"])
def admin_responder_comentario(request, pk):
    _exigir_administrador(request)
    if pk > 9223372036854775807:
        raise Http404
    comentario = get_object_or_404(
        ComentarioSugerencia.objects.select_related("usuario__perfil", "respondido_por"), pk=pk,
    )
    tenia_respuesta = bool(comentario.respuesta)
    form = RespuestaComentarioForm(
        request.POST if request.method == "POST" else None, instance=comentario,
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            get_object_or_404(ComentarioSugerencia.objects.select_for_update(), pk=comentario.pk)
            comentario = form.save(commit=False)
            comentario.respondido_por = request.user
            comentario.fecha_respuesta = timezone.now()
            comentario.revisado = True
            comentario.save(update_fields=["respuesta", "respondido_por", "fecha_respuesta", "revisado"])
            if not tenia_respuesta:
                from .notificaciones import crear_notificacion

                crear_notificacion(
                    comentario.usuario,
                    "El equipo de Mundo Cartas respondió tu comentario.",
                    "info",
                )
        messages.success(
            request,
            "Respuesta actualizada correctamente." if tenia_respuesta else "Respuesta enviada al jugador.",
        )
        return _volver_comentarios(request)
    filtros = request.POST.get("filtros", "") if request.method == "POST" else request.GET.get("filtros", "")
    return render(request, "gestion/comentarios/admin_responder_comentario.html", {
        "comentario": comentario, "form": form, "filtros_accion": filtros,
    })