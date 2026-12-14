from django.db import migrations
from django.db.models import Count
from django.db.models.functions import Lower, Trim


def verificar_correos(apps, schema_editor):
    usuario = apps.get_model("auth", "User")
    duplicados = (
        usuario.objects.using(schema_editor.connection.alias)
        .annotate(correo_normalizado=Lower(Trim("email")))
        .exclude(correo_normalizado="")
        .values("correo_normalizado")
        .annotate(total=Count("pk"))
        .filter(total__gt=1)
    )
    if duplicados.exists():
        raise RuntimeError(
            "Hay cuentas con correos duplicados. Corrige los correos antes de "
            "aplicar esta migración; no se ha eliminado ni modificado ninguna cuenta."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("registro", "0004_solicitud_desactivacion"),
    ]

    operations = [
        migrations.RunPython(verificar_correos, migrations.RunPython.noop),
        # El usuario sigue siendo el User de Django, guardado en auth_user.
        migrations.RunSQL(
            sql=(
                'CREATE UNIQUE INDEX "usuario_email_unico" '
                'ON "auth_user" (LOWER(TRIM("email"))) '
                'WHERE TRIM("email") <> \'\';'
            ),
            reverse_sql='DROP INDEX "usuario_email_unico";',
        ),
    ]
