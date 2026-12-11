from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("pagos", "0007_alter_pago_pago_estado"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="pago",
            name="pago_estado",
            field=models.CharField(
                choices=[
                    ("Pendiente", "Pendiente"),
                    ("Aprobado", "Aprobado"),
                    ("Devuelto", "Devuelto"),
                    ("Rechazado", "Rechazado"),
                    ("Anulado", "Anulado"),
                    ("Expirado", "Expirado"),
                    ("Revision", "Revisi\u00f3n"),
                    ("Incidencia", "Incidencia de pago"),
                ],
                default="Pendiente",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="pago",
            name="pago_codigo_respuesta",
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="pago",
            name="pago_devolucion_fecha",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="pago",
            name="pago_devolucion_referencia",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="pago",
            name="pago_devolucion_registrada_por",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="pagos_devueltos",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
