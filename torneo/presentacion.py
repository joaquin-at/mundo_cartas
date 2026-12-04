import unicodedata

def normalizar_nombre(nombre):
    texto = unicodedata.normalize("NFKD", str(nombre or "")).casefold()
    return "".join(letra for letra in texto if letra.isalnum())

def presentacion_juego(juego):
    imagen = getattr(juego, "juego_imagen", None)
    return {
        "juego": juego,
        "imagen_url": imagen.url if imagen else "",
        "tipo": juego.get_juego_tipo_display() if juego else "Juego",
    }