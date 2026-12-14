import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("gestion", "0006_respuestas_comentarios"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Notificacion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("mensaje", models.TextField()),
                ("tipo", models.CharField(choices=[("success", "Correcto"), ("error", "Error"), ("warning", "Aviso"), ("info", "Información")], default="info", max_length=10)),
                ("fecha_creacion", models.DateTimeField(auto_now_add=True)),
                ("usuario", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notificaciones", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-fecha_creacion", "-pk"]},
        ),
    ]
