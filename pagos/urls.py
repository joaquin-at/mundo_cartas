
from django.urls import path

from . import views


urlpatterns = [
    path("resumen/<int:inscripcion_id>/", views.resumen_pago, name="resumen_pago",),
    path("iniciar/<int:inscripcion_id>/", views.iniciar_pago_webpay, name="iniciar_pago_webpay",),
    path("retorno/", views.retorno_webpay, name="retorno_webpay",),
    path("administrar/incidencias/", views.admin_incidencias_pagos, name="admin_incidencias_pagos"),
    path("administrar/incidencias/<int:pago_id>/consultar/", views.admin_consultar_incidencia, name="admin_consultar_incidencia"),
    path("administrar/incidencias/<int:pago_id>/cerrar-sin-cobro/", views.admin_cerrar_incidencia_sin_cobro, name="admin_cerrar_incidencia_sin_cobro"),
    path("administrar/incidencias/<int:pago_id>/devolucion/", views.admin_registrar_devolucion, name="admin_registrar_devolucion"),
]
