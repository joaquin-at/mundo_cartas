import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("torneo", "0012_torneo_rondas"),
    ]

    operations = [
        migrations.AlterField(
            model_name="torneo",
            name="torneo_rondas",
            field=models.PositiveSmallIntegerField(
                blank=True,
                null=True,
                validators=[django.core.validators.MinValueValidator(1)],
            ),
        ),
    ]
