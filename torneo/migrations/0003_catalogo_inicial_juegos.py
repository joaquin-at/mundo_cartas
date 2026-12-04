from django.db import migrations


class Migration(migrations.Migration):
    # Se conserva la etapa del historial, sin precargar juegos.
    dependencies = [("torneo", "0002_juego_imagen")]
    operations = []