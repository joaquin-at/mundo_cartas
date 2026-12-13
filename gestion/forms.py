from django import forms
from urllib.parse import urlsplit
from .models import ComentarioSugerencia, NoticiaPortada


class NoticiaPortadaForm(forms.ModelForm):
    url_enlace = forms.CharField(
        label="URL del enlace (opcional)",
        max_length=500,
        required=False,
        help_text="Acepta una URL https:// o una ruta interna como /juegos/.",
        widget=forms.TextInput(attrs={"placeholder": "https://... o /juegos/"}),
    )

    class Meta:
        model = NoticiaPortada
        fields = [
            "subtitulo", "titulo", "descripcion", "imagen",
            "texto_enlace", "url_enlace", "orden",
        ]
        labels = {
            "subtitulo": "Subtítulo / categoría",
            "titulo": "Título",
            "descripcion": "Descripción",
            "imagen": "Imagen de portada",
            "texto_enlace": "Texto del enlace (opcional)",
            "url_enlace": "URL del enlace (opcional)",
            "orden": "Posición en el carrusel",
        }
        help_texts = {
            "imagen": "Usa una imagen horizontal para que luzca bien en la portada.",
            "texto_enlace": "Déjalo vacío si no quieres mostrar un botón.",
            "url_enlace": "Completa este campo junto con el texto del enlace.",
        }
        widgets = {
            "orden": forms.Select(choices=[(1, "1"), (2, "2"), (3, "3")]),
        }

    def clean(self):
        datos = super().clean()
        texto = datos.get("texto_enlace", "").strip()
        url = datos.get("url_enlace", "").strip()
        if bool(texto) != bool(url):
            mensaje = "Completa el texto y la URL, o deja ambos vacíos para ocultar el enlace."
            if not texto:
                self.add_error("texto_enlace", mensaje)
            if not url:
                self.add_error("url_enlace", mensaje)
        return datos

    def clean_url_enlace(self):
        url = self.cleaned_data.get("url_enlace", "").strip()
        if not url:
            return url
        partes = urlsplit(url)
        es_ruta_interna = url.startswith("/") and not url.startswith("//") and not partes.scheme
        es_url_segura = partes.scheme in {"http", "https"} and bool(partes.netloc)
        if not (es_ruta_interna or es_url_segura):
            raise forms.ValidationError("Usa una ruta interna que comience con / o una dirección https:// válida.")
        return url

    def clean_orden(self):
        orden = self.cleaned_data["orden"]
        if orden not in (1, 2, 3):
            raise forms.ValidationError("La posición debe estar entre 1 y 3.")
        return orden

class ComentarioSugerenciaForm(forms.ModelForm):
    class Meta:
        model = ComentarioSugerencia
        fields = ["mensaje"]
        labels = {
            "mensaje": "Tu comentario",
        }

        widgets = {
            "mensaje": forms.Textarea(
                attrs={
                    "rows": 4,
                    "id": "mensaje-comentario",
                    "aria-describedby": "contador-comentario",
                    "maxlength": 500,
                    "placeholder": "Escribe tu comentario...",
                }
            ),
        }

    def clean_mensaje(self):
        mensaje = self.cleaned_data["mensaje"].strip()
        if not mensaje:
            raise forms.ValidationError(
                "Debes escribir un comentario."
            )
        return mensaje


class IdentificadoresComentariosField(forms.Field):
    widget = forms.SelectMultiple

    def to_python(self, value):
        valores = value or []
        if len(valores) > 20:
            raise forms.ValidationError("Selecciona como máximo 20 mensajes por operación.")
        campo = forms.IntegerField(min_value=1, max_value=9223372036854775807)
        try:
            return list(dict.fromkeys(campo.clean(valor) for valor in valores))
        except forms.ValidationError:
            raise forms.ValidationError("La selección contiene un identificador inválido.")


class SeleccionComentariosForm(forms.Form):
    ids = IdentificadoresComentariosField(
        error_messages={"required": "Debes seleccionar al menos un mensaje."}
    )


class EliminarComentariosForm(SeleccionComentariosForm):
    confirmar = forms.BooleanField(
        error_messages={"required": "Confirma la eliminación definitiva de los mensajes archivados."}
    )


class RespuestaComentarioForm(forms.ModelForm):
    respuesta = forms.CharField(
        label="Respuesta para el jugador",
        max_length=1000,
        widget=forms.Textarea(attrs={
            "rows": 6, "maxlength": 1000,
            "placeholder": "Escribe una respuesta clara para el jugador…",
        }),
        error_messages={"required": "Escribe una respuesta antes de enviarla."},
    )

    class Meta:
        model = ComentarioSugerencia
        fields = ["respuesta"]


class ConfirmarAccionJugadorForm(forms.Form):
    confirmar = forms.BooleanField(
        label="Confirmo esta acción",
        error_messages={"required": "Debes confirmar la acción para continuar."},
    )


class SolicitudDesactivacionForm(ConfirmarAccionJugadorForm):
    field_order = ["motivo", "confirmar"]
    motivo = forms.CharField(
        label="Motivo (opcional)",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": 500}),
    )