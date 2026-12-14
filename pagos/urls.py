
from django.urls import path

from .views import cliente, incidencias, webpay


urlpatterns = [
    # Pago del jugador.
    path("resumen/<int:inscripcion_id>/", cliente.resumen_pago, name="resumen_pago"),
    path("iniciar/<int:inscripcion_id>/", cliente.iniciar_pago_webpay, name="iniciar_pago_webpay"),
    path("retorno/", webpay.retorno_webpay, name="retorno_webpay"),

    # Revisión y devolución de pagos.
    path("administrar/incidencias/", incidencias.admin_incidencias_pagos, name="admin_incidencias_pagos"),
    path("administrar/incidencias/<int:pago_id>/consultar/", incidencias.admin_consultar_incidencia, name="admin_consultar_incidencia"),
    path("administrar/incidencias/<int:pago_id>/cerrar-sin-cobro/", incidencias.admin_cerrar_incidencia_sin_cobro, name="admin_cerrar_incidencia_sin_cobro"),
    path("administrar/incidencias/<int:pago_id>/devolucion/", incidencias.admin_registrar_devolucion, name="admin_registrar_devolucion"),
]
