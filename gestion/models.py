from django.contrib.auth.models import User
from django.db import models


# Create your models here.

class ComentarioSugerencia(models.Model):

    TIPOS = [
        ("comentario", "Comentario"),
        ("sugerencia", "Sugerencia"),
    ]

    usuario = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="comentarios_sugerencias",
    )

    tipo = models.CharField(
        max_length=20,
        choices=TIPOS,
    )

    mensaje = models.TextField(
        max_length=500,
    )

    fecha_envio = models.DateTimeField(
        auto_now_add=True,
    )

    revisado = models.BooleanField(
        default=False,
    )

    archivado = models.BooleanField(default=False, db_index=True)

    respuesta = models.TextField(max_length=1000, blank=True, default="")
    fecha_respuesta = models.DateTimeField(null=True, blank=True)
    respondido_por = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="respuestas_comentarios",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-fecha_envio"]

    def __str__(self):
        return f"Comentario de {self.usuario.username}"


class NoticiaPortada(models.Model):
    subtitulo = models.CharField(max_length=100, verbose_name="Subtítulo")
    titulo = models.CharField(max_length=120, verbose_name="Título")
    descripcion = models.CharField(max_length=300, verbose_name="Descripción")
    imagen = models.ImageField(upload_to="noticias/", verbose_name="Imagen")
    texto_enlace = models.CharField(
        max_length=60, blank=True, verbose_name="Texto del enlace (opcional)"
    )
    url_enlace = models.CharField(
        max_length=500, blank=True, verbose_name="Dirección del enlace (opcional)"
    )
    orden = models.PositiveSmallIntegerField(default=1, verbose_name="Orden en el carrusel")

    class Meta:
        ordering = ["orden", "pk"]
        verbose_name = "noticia de portada"
        verbose_name_plural = "noticias de portada"

    def __str__(self):
        return self.titulo


class Notificacion(models.Model):
    TIPOS = [
        ("success", "Correcto"),
        ("error", "Error"),
        ("warning", "Aviso"),
        ("info", "Información"),
    ]

    usuario = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notificaciones",
    )
    mensaje = models.TextField()
    tipo = models.CharField(max_length=10, choices=TIPOS, default="info")
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_creacion", "-pk"]

    def __str__(self):
        return f"Notificación de {self.usuario.username}: {self.mensaje[:60]}"