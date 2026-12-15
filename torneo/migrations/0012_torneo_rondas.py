import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("torneo", "0011_inscripcion_asistencia"),
    ]

    operations = [
        migrations.AddField(
            model_name="torneo",
            name="torneo_rondas",
            field=models.PositiveSmallIntegerField(
                null=True,
                validators=[django.core.validators.MinValueValidator(1)],
            ),
        ),
    ]
