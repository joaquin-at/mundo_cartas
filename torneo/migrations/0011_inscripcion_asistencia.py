from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("torneo", "0010_puntajeliga")]

    operations = [
        migrations.AddField(
            model_name="inscripcion",
            name="asistencia",
            field=models.CharField(
                blank=True,
                choices=[("", "Sin registrar"), ("Presente", "Presente"), ("Ausente", "Ausente")],
                default="",
                max_length=10,
            ),
        ),
    ]
