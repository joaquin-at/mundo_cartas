from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("gestion", "0007_notificacion"),
    ]

    operations = [
        migrations.CreateModel(
            name="NoticiaPortada",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("subtitulo", models.CharField(max_length=100, verbose_name="Subtítulo")),
                ("titulo", models.CharField(max_length=120, verbose_name="Título")),
                ("descripcion", models.CharField(max_length=300, verbose_name="Descripción")),
                ("imagen", models.ImageField(upload_to="noticias/", verbose_name="Imagen")),
                ("texto_enlace", models.CharField(blank=True, max_length=60, verbose_name="Texto del enlace (opcional)")),
                ("url_enlace", models.CharField(blank=True, max_length=500, verbose_name="Dirección del enlace (opcional)")),
                ("orden", models.PositiveSmallIntegerField(default=1, verbose_name="Orden en el carrusel")),
            ],
            options={
                "verbose_name": "noticia de portada",
                "verbose_name_plural": "noticias de portada",
                "ordering": ["orden", "pk"],
            },
        ),
    ]
