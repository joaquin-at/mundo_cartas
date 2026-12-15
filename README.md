# Mundo Cartas

Aplicación web para administrar juegos, torneos, ligas y jugadores. Desarrollada con Django, SQLite, HTML, CSS y JavaScript, con integración de Webpay en ambiente de pruebas.

## Funciones principales

- Registro e inicio de sesión con roles Jugador y Administrador.
- Edición de perfil, fotografía y contraseña; gestión de cuentas de jugadores.
- Catálogo de juegos, administración de torneos y ligas e inscripciones gratuitas o pagadas.
- Registro de asistencia, resultados y puntos; consulta de clasificaciones e historial.
- Revisión de incidencias de pagos, comentarios con respuesta, notificaciones y noticias de portada.

## Instalación

Requiere Python 3.12, Git y Pipenv. Los comandos siguientes son para PowerShell en Windows.

### 1. Descargar e instalar dependencias

```powershell
git clone --branch develop https://github.com/joaquin-at/mundo_cartas.git
cd mundo_cartas
py -m pip install pipenv
pipenv sync
```

Usa la rama `develop`, que contiene la aplicación. Ejecuta los comandos desde la carpeta donde está `manage.py`.

### 2. Configurar el entorno

```powershell
Copy-Item .env.example .env
pipenv run python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Pega la clave generada en `SECRET_KEY` dentro de `.env` y conserva `DEBUG=True` para desarrollo local.

### 3. Crear la base de datos y el administrador

```powershell
pipenv run python manage.py migrate
pipenv run python manage.py createsuperuser
pipenv run python manage.py shell
```

En la consola de Python, asigna el rol del panel al usuario creado. Reemplaza `TU_USUARIO`:

```python
from django.contrib.auth import get_user_model
from registro.models import Perfil, Rol

usuario = get_user_model().objects.get(username="TU_USUARIO")
rol, _ = Rol.objects.get_or_create(nombre="Administrador")
Perfil.objects.update_or_create(user=usuario, defaults={"rol": rol})
exit()
```

El superusuario permite entrar a `/admin/`; el rol `Administrador` habilita el panel propio en `/gestion/panel/`. El registro público crea cuentas con rol `Jugador`.

### 4. Iniciar la aplicación

```powershell
pipenv run python manage.py check
pipenv run python manage.py runserver
```

Abre `http://127.0.0.1:8000/`. Detén el servidor con `Ctrl + C`.

## Estructura

- `gestion/`: inicio, perfiles, jugadores, comentarios, noticias y notificaciones.
- `registro/`: autenticación, roles y formularios de usuario.
- `torneo/`: juegos, torneos, ligas, inscripciones y resultados.
- `pagos/`: Webpay, ventas, pagos, incidencias y conciliación.
- `mundoCartas/`: configuración y rutas generales del proyecto.

## Pagos y correos

Webpay está configurado en ambiente de pruebas y no realiza cobros reales. Las inscripciones gratuitas se confirman sin pasar por Webpay. Las devoluciones se realizan en Transbank y después se registran en el panel.

Para revisar pagos pendientes y procesar la expiración de inscripciones:

```powershell
pipenv run python manage.py conciliar_pagos_webpay
```

Este comando no tiene una ejecución periódica configurada. Para enviar correos reales, completa las opciones SMTP de `.env.example` en tu `.env`. En desarrollo, sin SMTP configurado, los correos aparecen en la consola.

## Respaldo y límites actuales

Con el servidor detenido, respalda `db.sqlite3`, `media/` y `.env` en una ubicación privada fuera del repositorio. Para recuperar un respaldo, conserva primero una copia del estado actual, restaura esos archivos y usa una versión compatible del código. Luego instala las dependencias y aplica las migraciones pendientes.

Las ligas admiten hasta ocho torneos, incluidos los cancelados. Las rondas de cada torneo son obligatorias. El sistema selecciona hasta ocho clasificados distintos para el playoff, pero todavía no administra sus partidos de eliminación directa.

Git excluye la base de datos, las imágenes subidas, `.env` y los archivos generados por Python. Cada integrante mantiene sus datos y configuración local.