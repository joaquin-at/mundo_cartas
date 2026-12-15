from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Q
from .models import Juego, Liga, PuntajeLiga, Torneo, ResultadoTorneo, ReglaPuntuacionTorneo
from .presentacion import normalizar_nombre


class TorneoForm(forms.ModelForm):
    class Meta:
        model = Torneo

        fields = [
            "torneo_nombre",
            "torneo_inicio",
            "torneo_precio",
            "torneo_cupoMaximo",
            "torneo_rondas",
            "torneo_estado",
            "torneo_juego",
            "torneo_liga",
        ]

        labels = {
            "torneo_nombre": "Nombre del torneo",
            "torneo_inicio": "Fecha y hora",
            "torneo_precio": "Precio de inscripción",
            "torneo_cupoMaximo": "Cupo máximo",
            "torneo_rondas": "Cantidad de rondas",
            "torneo_estado": "Estado",
            "torneo_juego": "Juego",
            "torneo_liga": "Liga (opcional)",
        }

        help_texts = {
            "torneo_rondas": "Opcional. Si indicas las rondas, se limita la suma de victorias, empates y derrotas a ese número.",
            "torneo_liga": "Al asociarlo a una liga, la fecha del torneo debe estar dentro de las fechas de inicio y fin de esa liga.",
        }

        widgets = {
            "torneo_inicio": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"}
            ),
            "torneo_rondas": forms.NumberInput(attrs={"min": 1, "step": 1}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        estados = self.instance.estados_permitidos
        self.fields["torneo_estado"].choices = [
            (valor, texto) for valor, texto in Torneo.ESTADOS if valor in estados
        ]
        if not self.instance.pk:
            self.fields["torneo_estado"].help_text = "El torneo se crea como Borrador. Después puedes publicarlo desde Actualizar."

        juegos_permitidos = Q(juego_activo=True)
        if self.instance.pk and self.instance.torneo_juego_id:
            juegos_permitidos |= Q(pk=self.instance.torneo_juego_id)
        self.fields["torneo_juego"].queryset = Juego.objects.filter(
            juegos_permitidos
        ).order_by("juego_nombre")

        self.fields["torneo_inicio"].input_formats = [
            "%Y-%m-%dT%H:%M",
        ]

        for campo in self.fields.values():
            campo.widget.attrs["class"] = "torneo-input"


class JuegoForm(forms.ModelForm):
    class Meta:
        model = Juego
        fields = ["juego_nombre", "juego_tipo", "juego_imagen", "juego_activo"]
        labels = {
            "juego_nombre": "Nombre del juego",
            "juego_tipo": "Tipo de juego",
            "juego_imagen": "Imagen del juego",
            "juego_activo": "Juego activo",
        }
        help_texts = {
            "juego_imagen": "Opcional. PNG, JPG o WebP, hasta 5 MB. Si no subes una imagen o quitas la actual, el juego se mostrará sin imagen.",
            "juego_activo": "Los juegos activos aparecen en el catálogo y se pueden seleccionar para nuevos torneos. Al desactivar un juego, sus torneos dejan de aceptar nuevas inscripciones.",
        }
        widgets = {
            "juego_nombre": forms.TextInput(attrs={"class": "torneo-input", "autofocus": True}),
            "juego_tipo": forms.Select(attrs={"class": "torneo-input"}),
            "juego_imagen": forms.ClearableFileInput(attrs={"accept": "image/png,image/jpeg,image/webp", "class": "admin-game-file"}),
        }

    def clean_juego_nombre(self):
        nombre = self.cleaned_data["juego_nombre"].strip()
        nombre_normalizado = normalizar_nombre(nombre)
        juegos = Juego.objects.all()
        if self.instance.pk:
            juegos = juegos.exclude(pk=self.instance.pk)
        for juego in juegos:
            if normalizar_nombre(juego.juego_nombre) == nombre_normalizado:
                raise forms.ValidationError(
                    "Ya existe un juego con ese nombre."
                )
        return nombre


    def clean_juego_imagen(self):
        imagen = self.cleaned_data.get("juego_imagen")
        if isinstance(imagen, UploadedFile):
            if imagen.size > 5 * 1024 * 1024:
                raise forms.ValidationError(
                    "La imagen no puede superar los 5 MB."
                )
            formato = imagen.image.format
            if formato not in ["PNG", "JPEG", "WEBP"]:
                raise forms.ValidationError(
                    "Selecciona una imagen PNG, JPG o WebP."
                )
        return imagen


class LigaForm(forms.ModelForm):
    class Meta:
        model = Liga
        fields = ["liga_nombre", "liga_juego", "liga_inicio", "liga_fin", "liga_estado"]
        labels = {
            "liga_nombre": "Nombre de la liga",
            "liga_juego": "Juego",
            "liga_inicio": "Fecha de inicio",
            "liga_fin": "Fecha de fin",
            "liga_estado": "Estado",
        }
        widgets = {
            "liga_inicio": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "liga_fin": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        juegos_permitidos = Q(juego_activo=True)
        if self.instance.pk and self.instance.liga_juego_id:
            juegos_permitidos |= Q(pk=self.instance.liga_juego_id)
        self.fields["liga_juego"].queryset = Juego.objects.filter(
            juegos_permitidos
        ).order_by("juego_nombre")

        for campo in self.fields.values():
            campo.widget.attrs["class"] = "torneo-input"


class PuntajeLigaForm(forms.ModelForm):
    class Meta:
        model = PuntajeLiga
        fields = ["puntos"]
        labels = {"puntos": "Puntaje de esta fecha"}
        widgets = {
            "puntos": forms.NumberInput(attrs={"min": 0, "step": 1}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs["class"] = "torneo-input"


class ConfirmarEliminarTorneoForm(forms.Form):
    confirmar_eliminacion = forms.BooleanField(
        label="Entiendo que el torneo se eliminará definitivamente y esta acción no se puede deshacer.",
        required=True,
        error_messages={"required": "Debes confirmar la eliminación definitiva del torneo."},
    )


class ConfirmarEliminarLigaForm(forms.Form):
    confirmar_eliminacion = forms.BooleanField(
        label="Confirmo que deseo eliminar definitivamente esta liga vacía.",
        required=True,
        error_messages={"required": "Debes confirmar la eliminación definitiva de la liga."},
    )


class AsistenciaForm(forms.Form):
    asistencia = forms.ChoiceField(choices=[
        ("Presente", "Presente"),
        ("Ausente", "Ausente"),
    ])


class ResultadoTorneoForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        inscripcion_id = getattr(self.instance, "inscripcion_id", None)
        inscripcion = self.instance.inscripcion if inscripcion_id else None
        if inscripcion:
            rondas = inscripcion.inscripcion_torneo.torneo_rondas
            if rondas:
                texto = f"No puedes registrar más de {rondas} resultados en total."
            else:
                texto = "El torneo no tiene límite de resultados por rondas."
            for campo in ("victorias", "empates", "derrotas"):
                self.fields[campo].help_text = texto

    class Meta:
        model = ResultadoTorneo

        fields = [
            "participo",
            "victorias",
            "empates",
            "derrotas",
            "posicion_final",
        ]

        labels = {
            "participo": "¿Participó en el torneo?",
            "victorias": "Victorias",
            "empates": "Empates",
            "derrotas": "Derrotas",
            "posicion_final": "Posición final",
        }

        widgets = {
            "participo": forms.CheckboxInput(),
            "victorias": forms.NumberInput(attrs={"class": "torneo-input", "min": "0"}),
            "empates": forms.NumberInput(attrs={"class": "torneo-input", "min": "0"}),
            "derrotas": forms.NumberInput(attrs={"class": "torneo-input", "min": "0"}),
            "posicion_final": forms.NumberInput(attrs={"class": "torneo-input", "min": "1"}),
        }
    
    def clean(self):
        datos = super().clean()

        participo = datos.get("participo")
        victorias = datos.get("victorias") or 0
        empates = datos.get("empates") or 0
        derrotas = datos.get("derrotas") or 0
        posicion = datos.get("posicion_final")

        if participo:
            if posicion is None or posicion < 1:
                self.add_error(
                    "posicion_final",
                    "Debes indicar una posición válida."
                )
        else:
            if victorias or empates or derrotas or posicion is not None:
                raise forms.ValidationError(
                    "Un jugador que no participó no puede tener "
                    "resultados ni posición final."
                )
        return datos


class ReglaPuntuacionTorneoForm(forms.ModelForm):
    class Meta:
        model = ReglaPuntuacionTorneo

        fields = [
            "puntos_victoria",
            "puntos_empate",
            "puntos_derrota",
        ]

        labels = {
            "puntos_victoria": "Puntos por victoria",
            "puntos_empate": "Puntos por empate",
            "puntos_derrota": "Puntos por derrota",
        }

        widgets = {
            "puntos_victoria": forms.NumberInput(attrs={"class": "torneo-input", "min": "0"}),
            "puntos_empate": forms.NumberInput(attrs={"class": "torneo-input", "min": "0"}),
            "puntos_derrota": forms.NumberInput(attrs={"class": "torneo-input", "min": "0"}),
        }
