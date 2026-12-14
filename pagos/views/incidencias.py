from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from ..conciliacion import consultar_pago_webpay
from ..forms import RegistrarDevolucionForm
from ..models import Pago
from .permisos import administrador_requerido


@administrador_requerido
def admin_incidencias_pagos(request):
    pagos = (
        Pago.objects
        .filter(pago_estado__in=["Incidencia", "Devuelto"])
        .select_related(
            "pago_venta__venta_usuario__perfil",
            "pago_venta__detalle__detalle_inscripcion__inscripcion_torneo",
            "pago_devolucion_registrada_por__perfil",
        )
    )
    nombres_estados = {
        "AUTHORIZED": "Autorizado",
        "FAILED": "Fallido",
        "REVERSED": "Revertido",
        "NULLIFIED": "Anulado",
        "INITIALIZED": "Iniciado",
    }
    estados = [
        (valor or "sin_confirmar", nombres_estados.get(valor, valor) if valor else "Sin confirmar")
        for valor in pagos.order_by("pago_estado_transbank")
        .values_list("pago_estado_transbank", flat=True).distinct()
    ]
    estado = request.GET.get("estado", "")
    if estado in dict(estados):
        pagos = pagos.filter(pago_estado_transbank="" if estado == "sin_confirmar" else estado)
    else:
        estado = ""

    busqueda = request.GET.get("q", "").strip()[:100]
    if busqueda:
        consulta = (
            Q(pago_venta__venta_usuario__username__icontains=busqueda)
            | Q(pago_venta__detalle__detalle_inscripcion__inscripcion_torneo__torneo_nombre__icontains=busqueda)
            | Q(pago_orden_compra__icontains=busqueda)
            | Q(pago_devolucion_referencia__icontains=busqueda)
        )
        numero_pago = busqueda.removeprefix("#")
        if numero_pago.isdecimal() and len(numero_pago) <= 18:
            consulta |= Q(pk=int(numero_pago))
        pagos = pagos.filter(consulta)

    pagos_incidencia = Paginator(
        pagos.filter(pago_estado="Incidencia").order_by("pago_fecha", "pk"), 10,
    ).get_page(request.GET.get("pagina_incidencias"))
    devoluciones = Paginator(
        pagos.filter(pago_estado="Devuelto").order_by("-pago_devolucion_fecha", "-pk"), 10,
    ).get_page(request.GET.get("pagina_devoluciones"))
    filtros = {clave: valor for clave, valor in {
        "q": busqueda, "estado": estado,
    }.items() if valor}

    return render(
        request,
        "pagos/admin/incidencias.html",
        {
            "pagos_incidencia": pagos_incidencia,
            "devoluciones": devoluciones,
            "busqueda": busqueda,
            "estado": estado,
            "estados": estados,
            "filtros_incidencias": urlencode({**filtros, "pagina_devoluciones": devoluciones.number}),
            "filtros_devoluciones": urlencode({**filtros, "pagina_incidencias": pagos_incidencia.number}),
        },
    )


@administrador_requerido
@require_POST
def admin_consultar_incidencia(request, pago_id):
    pago = get_object_or_404(
        Pago,
        pk=pago_id,
        pago_estado="Incidencia",
    )

    resultado = consultar_pago_webpay(pago.pk)
    pago.refresh_from_db()

    messages.info(
        request,
        f"Consulta realizada. Transbank: "
        f"{pago.pago_estado_transbank or 'sin estado'}; "
        f"código de respuesta: "
        f"{pago.pago_codigo_respuesta if pago.pago_codigo_respuesta is not None else 'sin código'}. "
        f"Estado local: {pago.pago_estado}.",
    )

    if resultado.get("resultado") in ("error_consulta", "sin_token"):
        messages.warning(request, resultado["mensaje"])

    return redirect("admin_incidencias_pagos")


@administrador_requerido
@require_POST
def admin_cerrar_incidencia_sin_cobro(request, pago_id):
    with transaction.atomic():
        pago = get_object_or_404(
            Pago.objects
            .select_for_update()
            .select_related("pago_venta__detalle__detalle_inscripcion"),
            pk=pago_id,
            pago_estado="Incidencia",
        )

        estados_sin_cobro = ("FAILED", "REVERSED", "NULLIFIED")
        if pago.pago_estado_transbank not in estados_sin_cobro:
            messages.error(
                request,
                "Transbank no confirma un resultado sin cobro para este pago.",
            )
            return redirect("admin_incidencias_pagos")

        pago.pago_estado = "Rechazado"
        pago.save(update_fields=["pago_estado"])

        otros_pagos_pendientes = Pago.objects.filter(
            pago_venta=pago.pago_venta,
            pago_estado__in=["Pendiente", "Revision", "Incidencia"],
        ).exclude(pk=pago.pk).exists()

        if not otros_pagos_pendientes:
            inscripcion = pago.pago_venta.detalle.detalle_inscripcion
            if inscripcion.inscripcion_estado == "Pendiente":
                inscripcion.inscripcion_reserva_hasta = None
                inscripcion.save(
                    update_fields=["inscripcion_reserva_hasta"]
                )

    messages.success(
        request,
        f"La incidencia del pago #{pago.pk} se cerró como rechazado. "
        "Transbank confirmó que no hubo cobro.",
    )
    return redirect("admin_incidencias_pagos")


@administrador_requerido
@require_http_methods(["GET", "POST"])
def admin_registrar_devolucion(request, pago_id):
    pago = get_object_or_404(
        Pago.objects.select_related(
            "pago_venta__venta_usuario",
            "pago_venta__detalle__detalle_inscripcion__inscripcion_torneo",
        ),
        pk=pago_id,
    )

    puede_devolver = (
        pago.pago_estado == "Incidencia"
        and pago.pago_estado_transbank == "AUTHORIZED"
        and pago.pago_codigo_respuesta == 0
    )

    form = RegistrarDevolucionForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            pago = (
                Pago.objects
                .select_for_update()
                .select_related("pago_venta__detalle__detalle_inscripcion")
                .get(pk=pago_id)
            )

            puede_devolver = (
                pago.pago_estado == "Incidencia"
                and pago.pago_estado_transbank == "AUTHORIZED"
                and pago.pago_codigo_respuesta == 0
            )

            if not puede_devolver:
                messages.error(
                    request,
                    "El pago ya no está pendiente o no hay una autorización "
                    "confirmada para devolver.",
                )
                return redirect("admin_incidencias_pagos")

            pago.pago_estado = "Devuelto"
            pago.pago_devolucion_fecha = timezone.now()
            pago.pago_devolucion_referencia = form.cleaned_data["referencia"]
            pago.pago_devolucion_registrada_por = request.user
            pago.save(
                update_fields=[
                    "pago_estado",
                    "pago_devolucion_fecha",
                    "pago_devolucion_referencia",
                    "pago_devolucion_registrada_por",
                ]
            )

            venta = pago.pago_venta
            inscripcion = venta.detalle.detalle_inscripcion
            torneo = inscripcion.inscripcion_torneo

            if (
                torneo.torneo_estado == "Cancelado"
                or inscripcion.inscripcion_estado == "Cancelada"
            ):

                if venta.venta_estado in ("Pendiente", "Pagada"):
                    venta.venta_estado = "Cancelada"
                    venta.save(update_fields=["venta_estado"])

                inscripcion.inscripcion_estado = "Cancelada"
                inscripcion.inscripcion_reserva_hasta = None
                inscripcion.save(
                    update_fields=[
                        "inscripcion_estado",
                        "inscripcion_reserva_hasta",
                    ]
                )
            elif (
                venta.venta_estado == "Pendiente"
                and inscripcion.inscripcion_estado == "Pendiente"
            ):
                venta.venta_estado = "Cancelada"
                venta.save(update_fields=["venta_estado"])

                inscripcion.inscripcion_estado = "Cancelada"
                inscripcion.inscripcion_reserva_hasta = None
                inscripcion.save(
                    update_fields=[
                        "inscripcion_estado",
                        "inscripcion_reserva_hasta",
                    ]
                )

            from gestion.notificaciones import crear_notificacion

            monto_formateado = f"${pago.pago_monto:,}".replace(",", ".")
            crear_notificacion(
                venta.venta_usuario,
                f"Se registró la devolución de {monto_formateado} para el torneo «{torneo.torneo_nombre}».",
                "success",
            )

        messages.success(
            request,
            f"Se registró la devolución de ${pago.pago_monto:,} "
            f"para el pago #{pago.pk}.",
        )
        return redirect("admin_incidencias_pagos")

    return render(
        request,
        "pagos/admin/registrar_devolucion.html",
        {
            "pago": pago,
            "form": form,
            "puede_devolver": puede_devolver,
        },
    )