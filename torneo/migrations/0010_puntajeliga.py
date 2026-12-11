import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("torneo", "0009_alter_liga_liga_estado"),
    ]

    operations = [
        migrations.CreateModel(
            name="PuntajeLiga",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("puntos", models.PositiveIntegerField(default=0)),
                (
                    "inscripcion",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="puntaje_liga",
                        to="torneo.inscripcion",
                    ),
                ),
            ],
        ),
    ]
