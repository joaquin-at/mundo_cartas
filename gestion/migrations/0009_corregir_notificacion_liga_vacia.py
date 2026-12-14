from django.db import migrations

MENSAJE_ANTIGUO = "Liga vac" + chr(0x00C3) + chr(0x00AD) + "a eliminada correctamente."
MENSAJE_CORREGIDO = "Liga vacía eliminada correctamente."


def corregir_notificacion(apps, schema_editor):
    Notificacion = apps.get_model("gestion", "Notificacion")
    Notificacion.objects.using(schema_editor.connection.alias).filter(
        mensaje=MENSAJE_ANTIGUO,
    ).update(mensaje=MENSAJE_CORREGIDO)


class Migration(migrations.Migration):
    dependencies = [
        ("gestion", "0008_noticia_portada"),
    ]

    operations = [
        migrations.RunPython(corregir_notificacion, migrations.RunPython.noop),
    ]