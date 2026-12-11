from django.db import migrations, models


def normalizar_estados_liga(apps, schema_editor):
    Liga = apps.get_model("torneo", "Liga")

    for liga in Liga.objects.all().only("pk", "liga_estado").iterator():
        estado = (liga.liga_estado or "").strip().casefold()

        if estado in {"activa", "actva"}:
            Liga.objects.filter(pk=liga.pk).update(liga_estado="Activa")
        elif estado == "inactiva":
            Liga.objects.filter(pk=liga.pk).update(liga_estado="Inactiva")


class Migration(migrations.Migration):

    dependencies = [
        ("torneo", "0008_inscripcion_inscripcion_reserva_hasta"),
    ]

    operations = [
        migrations.RunPython(
            normalizar_estados_liga,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="liga",
            name="liga_estado",
            field=models.CharField(
                choices=[("Activa", "Activa"), ("Inactiva", "Inactiva")],
                default="Activa",
                max_length=30,
            ),
        ),
    ]
