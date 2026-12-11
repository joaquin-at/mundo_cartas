from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("registro", "0004_solicitud_desactivacion"),
    ]

    operations = [
        migrations.AddField(
            model_name="perfil",
            name="ciudad",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
    ]
