import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q


def completar_torneo_en_resultados(apps, schema_editor):
    ResultadoTorneo = apps.get_model("torneo", "ResultadoTorneo")
    Inscripcion = apps.get_model("torneo", "Inscripcion")
    base_datos = schema_editor.connection.alias

    for resultado in ResultadoTorneo.objects.using(base_datos).iterator():
        torneo_id = Inscripcion.objects.using(base_datos).filter(
            pk=resultado.inscripcion_id,
        ).values_list("inscripcion_torneo_id", flat=True).first()
        ResultadoTorneo.objects.using(base_datos).filter(
            pk=resultado.pk,
        ).update(torneo_id=torneo_id)


class Migration(migrations.Migration):

    dependencies = [
        ("torneo", "0013_alter_torneo_torneo_rondas"),
    ]

    operations = [
        migrations.AddField(
            model_name="resultadotorneo",
            name="torneo",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="resultados",
                to="torneo.torneo",
            ),
        ),
        migrations.RunPython(
            completar_torneo_en_resultados,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="resultadotorneo",
            name="torneo",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="resultados",
                to="torneo.torneo",
            ),
        ),
        migrations.AddConstraint(
            model_name="resultadotorneo",
            constraint=models.UniqueConstraint(
                condition=Q(posicion_final__isnull=False),
                fields=("torneo", "posicion_final"),
                name="unique_torneo_posicion",
            ),
        ),
    ]
