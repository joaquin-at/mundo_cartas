import django.core.validators
from django.db import migrations, models


def completar_rondas_anteriores(apps, schema_editor):
    Torneo = apps.get_model("torneo", "Torneo")
    ResultadoTorneo = apps.get_model("torneo", "ResultadoTorneo")
    base_datos = schema_editor.connection.alias

    for torneo in Torneo.objects.using(base_datos).filter(torneo_rondas__isnull=True):
        resultados = ResultadoTorneo.objects.using(base_datos).filter(
            inscripcion__inscripcion_torneo_id=torneo.pk,
            participo=True,
        )
        rondas_registradas = max(
            (
                (resultado.victorias or 0)
                + (resultado.empates or 0)
                + (resultado.derrotas or 0)
                for resultado in resultados
            ),
            default=1,
        )
        torneo.torneo_rondas = max(rondas_registradas, 1)
        torneo.save(using=base_datos, update_fields=["torneo_rondas"])


class Migration(migrations.Migration):

    dependencies = [
        ("torneo", "0014_resultadotorneo_torneo_posicion"),
    ]

    operations = [
        migrations.RunPython(
            completar_rondas_anteriores,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="torneo",
            name="torneo_rondas",
            field=models.PositiveSmallIntegerField(
                validators=[django.core.validators.MinValueValidator(1)],
            ),
        ),
    ]
