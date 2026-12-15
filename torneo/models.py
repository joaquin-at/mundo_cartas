from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.contrib.auth.models import User
from django.utils import timezone

# Create your models here.
MAX_TORNEOS_POR_LIGA = 8


class Juego(models.Model):
    TIPOS = [
        ("cartas", "Juego de cartas"),
        ("miniaturas", "Juego de miniaturas"),
        ("otro", "Otro juego"),
    ]

    juego_nombre = models.CharField(max_length=100, unique=True)
    juego_tipo = models.CharField(max_length=20, choices=TIPOS, default="cartas")
    juego_activo = models.BooleanField(default=True)
    juego_imagen = models.ImageField(upload_to="juegos/", blank=True)

    def __str__(self):
        return self.juego_nombre


class Liga(models.Model):
    ESTADOS = [
        ("Activa", "Activa"),
        ("Inactiva", "Inactiva"),
    ]

    liga_juego = models.ForeignKey(
        Juego,
        on_delete=models.PROTECT,
        related_name="ligas"
    )
    liga_nombre = models.CharField(max_length=150)
    liga_inicio = models.DateField()
    liga_fin = models.DateField()
    liga_estado = models.CharField(
        max_length=30,
        choices=ESTADOS,
        default="Activa"
    )

    def clean(self):
        super().clean()

        if (
            self.liga_inicio
            and self.liga_fin
            and self.liga_fin < self.liga_inicio
        ):
            raise ValidationError({
                "liga_fin": "La fecha de fin no puede ser anterior a la fecha de inicio.",
            })

        if self.pk:
            torneos = self.torneos.all()
            errores = {}

            if self.liga_juego_id and torneos.exclude(
                torneo_juego_id=self.liga_juego_id,
            ).exists():
                errores["liga_juego"] = (
                    "El juego de la liga debe coincidir con el de todos sus torneos asociados."
                )

            if self.liga_inicio and torneos.filter(
                torneo_inicio__date__lt=self.liga_inicio,
            ).exists():
                errores["liga_inicio"] = (
                    "La fecha de inicio no puede ser posterior a la de un torneo asociado."
                )

            if self.liga_fin and torneos.filter(
                torneo_inicio__date__gt=self.liga_fin,
            ).exists():
                errores["liga_fin"] = (
                    "La fecha de fin no puede ser anterior a la de un torneo asociado."
                )

            if errores:
                raise ValidationError(errores)

    def __str__(self):
        return self.liga_nombre


class Torneo(models.Model):
    ESTADOS = [
        ("Borrador", "Borrador"),
        ("Publicado", "Publicado"),
        ("Cancelado", "Cancelado"),
        ("Finalizado", "Finalizado"),
    ]
    CAMBIOS_ESTADO = {
        "Borrador": ("Publicado", "Cancelado"),
        "Publicado": ("Finalizado", "Cancelado"),
        "Finalizado": (),
        "Cancelado": (),
    }

    torneo_nombre = models.CharField(max_length=150)
    torneo_inicio = models.DateTimeField()
    torneo_precio = models.PositiveIntegerField()
    torneo_cupoMaximo = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )
    torneo_rondas = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
    )
    torneo_cuposOcupados = models.PositiveIntegerField(default=0)
    torneo_estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default="Borrador"
    )
    torneo_juego = models.ForeignKey(
        Juego,
        on_delete=models.PROTECT,
        related_name="torneos",
    )
    torneo_liga = models.ForeignKey(
        Liga,
        on_delete=models.PROTECT,
        related_name="torneos",
        null=True,
        blank=True
    )

    @property
    def cupos_disponibles(self):

        ahora = timezone.now()

        # Contar reservas vigentes o pagos sin resolver
        reservas = Inscripcion.objects.filter(
            inscripcion_torneo=self,
            inscripcion_estado="Pendiente",
            inscripcion_reserva_hasta__isnull=False
        ).filter(
            Q(inscripcion_reserva_hasta__gt=ahora)
            |
            Q(
                detalle_venta__detalle_venta__pagos__pago_estado__in=[
                    "Pendiente",
                    "Revision",
                    "Incidencia",
                ]
            )
        ).exclude(
            Q(
                detalle_venta__detalle_venta__pagos__pago_estado="Incidencia",
            )
            & Q(
                detalle_venta__detalle_venta__pagos__pago_estado_transbank="AUTHORIZED",
            )
        ).distinct().count()

        confirmadas = Inscripcion.objects.filter(
            inscripcion_torneo=self,
            inscripcion_estado="Confirmada",
        ).count()

        disponibles = self.torneo_cupoMaximo - confirmadas - reservas

        return max(disponibles, 0)

    @property
    def puede_cancelarse(self):
        return "Cancelado" in self.CAMBIOS_ESTADO.get(self.torneo_estado, ())

    @property
    def estados_permitidos(self):
        estado_guardado = Torneo.objects.filter(pk=self.pk).values_list(
            "torneo_estado", flat=True,
        ).first() if self.pk else None
        if estado_guardado is None:
            return ("Borrador",)
        return (estado_guardado,) + self.CAMBIOS_ESTADO.get(estado_guardado, ())

    def clean(self):
        super().clean()

        liga_guardada_id = None
        if self.pk:
            liga_guardada_id = Torneo.objects.filter(pk=self.pk).values_list(
                "torneo_liga_id",
                flat=True,
            ).first()
            if (
                liga_guardada_id is not None
                and liga_guardada_id != self.torneo_liga_id
            ):
                raise ValidationError({
                    "torneo_liga": (
                        "Un torneo que ya está asociado a una liga no puede "
                        "cambiarse a otra liga ni quedar sin asociación."
                    ),
                })
        if self.torneo_liga_id and liga_guardada_id is None:
            torneos_asociados = Torneo.objects.filter(
                torneo_liga_id=self.torneo_liga_id,
            ).exclude(pk=self.pk).count()
            if torneos_asociados >= MAX_TORNEOS_POR_LIGA:
                raise ValidationError({
                    "torneo_liga": (
                        "Una liga puede tener como máximo "
                        f"{MAX_TORNEOS_POR_LIGA} torneos asociados."
                    ),
                })

        if self.torneo_estado not in self.estados_permitidos:
            raise ValidationError({
                "torneo_estado": "El estado seleccionado no está permitido para este torneo.",
            })

        if self.pk:
            resultados = ResultadoTorneo.objects.filter(
                inscripcion__inscripcion_torneo_id=self.pk,
                participo=True,
            ).values("victorias", "empates", "derrotas")
            for resultado in resultados:
                total_resultados = (
                    resultado["victorias"]
                    + resultado["empates"]
                    + resultado["derrotas"]
                )
                if total_resultados > self.torneo_rondas:
                    raise ValidationError({
                        "torneo_rondas": (
                            "No puedes reducir las rondas por debajo de los "
                            "resultados que ya están registrados."
                        ),
                    })

        self.torneo_nombre = " ".join((self.torneo_nombre or "").split())
        if not self.torneo_nombre:
            raise ValidationError({
                "torneo_nombre": "Escribe un nombre para el torneo; no puede contener solo espacios.",
            })
        if self.torneo_inicio:
            fecha = timezone.localtime(self.torneo_inicio).date()
            nombres = Torneo.objects.filter(
                torneo_inicio__date=fecha,
            ).exclude(pk=self.pk).values_list("torneo_nombre", flat=True)
            for nombre in nombres:
                if " ".join(nombre.split()).casefold() == self.torneo_nombre.casefold():
                    raise ValidationError({
                        "torneo_nombre": "Ya existe un torneo con ese nombre en la misma fecha.",
                    })

        if self.torneo_inicio and self.torneo_inicio <= timezone.now():
            anterior = Torneo.objects.filter(pk=self.pk).values(
                "torneo_inicio", "torneo_estado",
            ).first() if self.pk else None
            if anterior is None:
                raise ValidationError({
                    "torneo_inicio": "La fecha y hora de un nuevo torneo deben ser futuras.",
                })
            if (
                self.torneo_estado == "Publicado"
                and anterior["torneo_estado"] != "Publicado"
            ):
                raise ValidationError({
                    "torneo_inicio": "No puedes publicar un torneo cuya fecha y hora ya pasaron.",
                })
            fecha_ingresada = self.torneo_inicio.replace(second=0, microsecond=0)
            fecha_guardada = anterior["torneo_inicio"].replace(second=0, microsecond=0)
            if fecha_ingresada != fecha_guardada:
                raise ValidationError({
                    "torneo_inicio": "Si cambias la fecha del torneo, selecciona una fecha y hora futuras.",
                })
            self.torneo_inicio = anterior["torneo_inicio"]

        if (
            self.torneo_estado == "Finalizado"
            and self.torneo_inicio
            and self.torneo_inicio > timezone.now()
        ):
            raise ValidationError({
                "torneo_estado": "No puedes finalizar un torneo antes de su fecha y hora de inicio.",
            })

        if self.pk and self.inscripciones.exists():
            juego_guardado = Torneo.objects.filter(pk=self.pk).values_list(
                "torneo_juego_id", flat=True,
            ).first()
            if self.torneo_juego_id != juego_guardado:
                raise ValidationError({
                    "torneo_juego": "No puedes cambiar el juego de un torneo que ya tiene inscripciones.",
                })

        if self.torneo_liga_id and self.torneo_juego_id:
            if (
                self.torneo_liga.liga_juego_id
                != self.torneo_juego_id
            ):
                raise ValidationError(
                    "La liga debe pertenecer al mismo juego del torneo."
                )

        if self.torneo_liga_id and self.torneo_inicio:
            fecha_torneo = timezone.localtime(self.torneo_inicio).date()
            if not (
                self.torneo_liga.liga_inicio
                <= fecha_torneo
                <= self.torneo_liga.liga_fin
            ):
                raise ValidationError({
                    "torneo_inicio": (
                        "La fecha del torneo debe estar dentro del período de la liga "
                        f"({self.torneo_liga.liga_inicio:%d/%m/%Y} al "
                        f"{self.torneo_liga.liga_fin:%d/%m/%Y})."
                    ),
                })


        if (
            self.torneo_cuposOcupados is not None
            and self.torneo_cupoMaximo is not None
        ):
            reservas = 0
            inscripciones_confirmadas = 0
            if self.pk:
                ahora = timezone.now()
                inscripciones_confirmadas = self.inscripciones.filter(
                    inscripcion_estado="Confirmada",
                ).count()
                # Contar reservas activas y pagos sin resolver
                reservas = self.inscripciones.filter(
                    inscripcion_estado="Pendiente",
                    inscripcion_reserva_hasta__isnull=False
                ).filter(
                    Q(inscripcion_reserva_hasta__gt=ahora)
                    |
                    Q(
                        detalle_venta__detalle_venta__pagos__pago_estado__in=[
                            "Pendiente",
                            "Revision",
                            "Incidencia",
                        ]
                    )
                ).exclude(
                    Q(
                        detalle_venta__detalle_venta__pagos__pago_estado="Incidencia",
                    )
                    & Q(
                        detalle_venta__detalle_venta__pagos__pago_estado_transbank="AUTHORIZED",
                    )
                ).distinct().count()

            # No permitir menos cupos que los comprometidos
            if (
                inscripciones_confirmadas + reservas
                > self.torneo_cupoMaximo
            ):
                raise ValidationError({
                    "torneo_cupoMaximo":
                        "El cupo máximo no puede ser menor "
                        "que los cupos confirmados y reservados."
                })

    def __str__(self):
        return self.torneo_nombre


class Inscripcion(models.Model):
    ASISTENCIA = [
        ("", "Sin registrar"),
        ("Presente", "Presente"),
        ("Ausente", "Ausente"),
    ]
    ESTADOS = [
        ("Pendiente", "Pendiente"),
        ("Confirmada", "Confirmada"),
        ("Cancelada", "Cancelada"),
    ]

    inscripcion_usuario = models.ForeignKey(
        User,
        on_delete=models.RESTRICT,
        related_name = "inscripciones",
    )

    inscripcion_torneo = models.ForeignKey(
        Torneo,
        on_delete=models.RESTRICT,
        related_name="inscripciones",
    )

    inscripcion_estado = models.CharField(
        max_length=20,
        choices = ESTADOS,
        default = "Pendiente"
    )

    inscripcion_precio = models.PositiveIntegerField()

    inscripcion_fecha = models.DateTimeField(
        auto_now_add=True
    )
    inscripcion_reserva_hasta = models.DateTimeField(
        null=True,
        blank=True
    )
    asistencia = models.CharField(
        max_length=10,
        choices=ASISTENCIA,
        default="",
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields = [
                    "inscripcion_usuario",
                    "inscripcion_torneo",
                ],
                name = "unique_inscripcion_usuario_torneo",
            )
        ]
        def __str__(self):
            return (
                f"{self.inscripcion_usuario.username} - "
                f"{self.inscripcion_torneo.torneo_nombre}"
            )

class ResultadoTorneo(models.Model):
    torneo = models.ForeignKey(
        "torneo.Torneo",
        on_delete=models.PROTECT,
        related_name="resultados",
    )
    inscripcion = models.OneToOneField(
        "torneo.Inscripcion",
        on_delete=models.PROTECT,
        related_name="resultado_torneo_nuevo",
    )

    participo = models.BooleanField(default=False)

    victorias = models.PositiveIntegerField(default=0)
    empates = models.PositiveIntegerField(default=0)
    derrotas = models.PositiveIntegerField(default=0)

    posicion_final = models.PositiveIntegerField(
        null=True,
        blank=True,
    )
    puntos_torneo_guardados = models.PositiveIntegerField(
        null=True,
        blank=True,
    )
    puntos_victoria_aplicados = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    puntos_empate_aplicados = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    puntos_derrota_aplicados = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["torneo", "posicion_final"],
                condition=Q(posicion_final__isnull=False),
                name="unique_torneo_posicion",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.inscripcion_id:
            self.torneo_id = Inscripcion.objects.filter(
                pk=self.inscripcion_id,
            ).values_list("inscripcion_torneo_id", flat=True).first()
        super().save(*args, **kwargs)

    def _puntos_para_validar_posicion(self):
        puntos_victoria = self.puntos_victoria_aplicados
        puntos_empate = self.puntos_empate_aplicados
        puntos_derrota = self.puntos_derrota_aplicados

        if (
            puntos_victoria is None
            or puntos_empate is None
            or puntos_derrota is None
        ):
            regla = ReglaPuntuacionTorneo.objects.filter(
                nombre="Puntuación estándar",
            ).first()
            puntos_victoria = regla.puntos_victoria if regla else 3
            puntos_empate = regla.puntos_empate if regla else 1
            puntos_derrota = regla.puntos_derrota if regla else 0

        return (
            self.victorias * puntos_victoria
            + self.empates * puntos_empate
            + self.derrotas * puntos_derrota
        )


    def clean(self):
        super().clean()
        inscripcion = None
        if self.inscripcion_id:
            inscripcion = Inscripcion.objects.select_related(
                "inscripcion_torneo",
            ).filter(pk=self.inscripcion_id).first()

            if inscripcion:
                if self.torneo_id is None:
                    self.torneo_id = inscripcion.inscripcion_torneo_id
                elif self.torneo_id != inscripcion.inscripcion_torneo_id:
                    raise ValidationError({
                        "torneo": "El torneo debe coincidir con el torneo de la inscripción.",
                    })

            if self.participo and inscripcion:
                rondas = inscripcion.inscripcion_torneo.torneo_rondas
                resultados_registrados = (
                    (self.victorias or 0)
                    + (self.empates or 0)
                    + (self.derrotas or 0)
                )
                if resultados_registrados > rondas:
                    raise ValidationError({
                        "victorias": (
                            "La suma de victorias, empates y derrotas no puede "
                            f"superar las {rondas} rondas de este torneo."
                        ),
                    })

        if self.posicion_final is None:
            return
        if self.posicion_final < 1:
            raise ValidationError({
                "posicion_final": "La posición final debe ser mayor que cero.",
            })
        if inscripcion is None:
            inscripcion = Inscripcion.objects.filter(pk=self.inscripcion_id).first()
        if inscripcion is None:
            return
        jugadores_confirmados = Inscripcion.objects.filter(
            inscripcion_torneo_id=inscripcion.inscripcion_torneo_id,
            inscripcion_estado="Confirmada",
        ).count()
        if self.posicion_final > jugadores_confirmados:
            raise ValidationError({
                "posicion_final": (
                    "La posición final no puede superar la cantidad de jugadores "
                    f"confirmados de este torneo ({jugadores_confirmados})."
                ),
            })

        posicion_ocupada = ResultadoTorneo.objects.filter(
            inscripcion__inscripcion_torneo_id=inscripcion.inscripcion_torneo_id,
            posicion_final=self.posicion_final,
        ).exclude(pk=self.pk).exists()
        if posicion_ocupada:
            raise ValidationError({
                "posicion_final": (
                    f"El puesto {self.posicion_final} ya está asignado "
                    "a otro jugador de este torneo."
                ),
            })

        if self.participo:
            puntos_jugador = self._puntos_para_validar_posicion()
            otros_resultados = ResultadoTorneo.objects.filter(
                inscripcion__inscripcion_torneo_id=inscripcion.inscripcion_torneo_id,
                participo=True,
                posicion_final__isnull=False,
            ).exclude(pk=self.pk)

            for otro_resultado in otros_resultados:
                otros_puntos = otro_resultado.puntos_torneo_guardados
                if otros_puntos is None:
                    otros_puntos = otro_resultado._puntos_para_validar_posicion()

                if (
                    puntos_jugador > otros_puntos
                    and self.posicion_final > otro_resultado.posicion_final
                ):
                    raise ValidationError({
                        "posicion_final": (
                            "Un jugador con más puntos no puede quedar "
                            "en una posición inferior."
                        ),
                    })

                if (
                    puntos_jugador < otros_puntos
                    and self.posicion_final < otro_resultado.posicion_final
                ):
                    raise ValidationError({
                        "posicion_final": (
                            "Un jugador con menos puntos no puede quedar "
                            "en una posición superior."
                        ),
                    })

    def calcular_puntos_torneo(self, regla):
        return (
            self.victorias * regla.puntos_victoria
            + self.empates * regla.puntos_empate
            + self.derrotas * regla.puntos_derrota
        )

    def calcular_puntos_liga(self):
        if not self.participo or self.posicion_final is None:
            return None

        posicion = self.posicion_final

        if posicion == 1:
            return 5
        elif posicion == 2:
            return 4
        elif posicion <= 4:
            return 3
        elif posicion <= 8:
            return 2
        else:
            return 1

    def __str__(self):
        return f"Resultado de {self.inscripcion}"


class PuntajeLiga(models.Model):
    inscripcion = models.OneToOneField(
        Inscripcion,
        on_delete=models.PROTECT,
        related_name="puntaje_liga",
    )
    puntos = models.PositiveIntegerField(default=0)

    def clean(self):
        super().clean()
        if self.inscripcion_id:
            torneo_liga_id = Inscripcion.objects.filter(
                pk=self.inscripcion_id,
            ).values_list("inscripcion_torneo__torneo_liga_id", flat=True).first()
            if torneo_liga_id is None:
                raise ValidationError({
                    "inscripcion": "Solo puedes asignar puntos a jugadores de un torneo asociado a una liga.",
                })

    def __str__(self):
        return f"Puntaje de liga de {self.inscripcion}"


class ReglaPuntuacionTorneo(models.Model):
    nombre = models.CharField(
        max_length=100,
        unique=True,
    )

    puntos_victoria = models.PositiveIntegerField(default=3)
    puntos_empate = models.PositiveIntegerField(default=1)
    puntos_derrota = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.nombre