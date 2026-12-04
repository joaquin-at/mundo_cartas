from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("torneo", "0006_resultadotorneo_puntos_derrota_aplicados_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="juego",
            name="juego_tipo",
            field=models.CharField(
                choices=[
                    ("cartas", "Juego de cartas"),
                    ("miniaturas", "Juego de miniaturas"),
                    ("otro", "Otro juego"),
                ],
                default="cartas",
                max_length=20,
            ),
        ),
    ]