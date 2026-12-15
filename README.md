# Mundo Cartas

Plataforma desarrollada con Django para administrar juegos de cartas, torneos, ligas, jugadores e inscripciones. Usa SQLite para desarrollo local y guarda imágenes cargadas en la carpeta `media/`.

## Funcionalidades

### Público y jugadores

- Registro e inicio de sesión con roles de Jugador y Administrador.
- Catálogo de juegos y lista de torneos publicados.
- Inscripción gratuita con confirmación directa e inscripción pagada mediante Webpay.
- Perfil con nombre, correo, teléfono, ciudad y foto; historial de torneos, resultados y puntos.
- Solicitudes para cancelar una inscripción o desactivar una cuenta.
- Comentarios y sugerencias para Mundo Cartas.
- Notificaciones guardadas en la cuenta y avisos temporales en pantalla.

### Administración

- Gestión de juegos, jugadores, ligas y noticias de portada.
- Creación, publicación, edición y cancelación de torneos.
- Revisión de pagos con incidencias y registro de devoluciones.
- Registro de asistencia, victorias, empates, derrotas, posición final y puntaje de cada jugador.
- Clasificación general por juego y clasificación acumulada de liga.
- Historial de torneos de liga con podios y selección de hasta ocho clasificados distintos para el playoff. Si un ganador ya clasificó, se considera el siguiente puesto elegible de ese torneo.
- Gestión de comentarios: responder, archivar, restaurar y eliminar mensajes archivados.

## Requisitos

- Python 3.12
- Git
- Pipenv

Instala Pipenv si todavía no está disponible:

```powershell
py -m pip install pipenv
```

## Instalación en Windows

Ejecuta los comandos desde la carpeta que contiene `manage.py`.

### 1. Descargar el proyecto e instalar dependencias

```powershell
git clone https://github.com/joaquin-at/mundo_cartas.git
cd mundo_cartas
pipenv sync
```

`pipenv sync` instala las versiones registradas en `Pipfile.lock`, incluyendo `python-dotenv` y `transbank-sdk`. Para ejecutar Django, usa `pipenv run python ...`; así se asegura que se use el entorno donde están instaladas esas dependencias.

En Visual Studio Code, selecciona el intérprete de Pipenv del proyecto. Puedes encontrar su carpeta con:

```powershell
pipenv --venv
```

Selecciona el archivo `Scripts\python.exe` dentro de la ruta que muestra ese comando.

### 2. Configurar las variables locales

```powershell
Copy-Item .env.example .env
pipenv run python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Abre `.env`, pega la clave generada y conserva `DEBUG=True` para desarrollo local. El backend de correo de consola muestra los correos en la terminal.

### Envío real de correos

Para que los avisos de cancelación de torneos lleguen a los jugadores, configura en `.env` los datos SMTP de una cuenta o proveedor de correo:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.del-proveedor.cl
EMAIL_PORT=587
EMAIL_HOST_USER=cuenta-que-envia
EMAIL_HOST_PASSWORD=clave-o-clave-de-aplicacion
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=Mundo Cartas <cuenta-que-envia>
```

Con `DEBUG=True`, el proyecto elige el envío SMTP cuando encuentra host, usuario y clave; si no, muestra los mensajes en la consola. Si tu `.env` ya tiene `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend`, reemplázalo por la línea SMTP del ejemplo o elimina esa línea para que el proyecto detecte las credenciales.

El jugador debe tener su dirección correcta en su cuenta. La clave SMTP va solo en `.env`; no la publiques ni la agregues a Git. Al cancelar un torneo, el sistema intenta enviar un correo a cada jugador afectado. Si falta una dirección o falla el servidor de correo, muestra un aviso al administrador y conserva la notificación dentro de la plataforma; no reintenta automáticamente el correo fallido.

### 3. Crear la base de datos y el usuario administrador

```powershell
pipenv run python manage.py migrate
pipenv run python manage.py createsuperuser
```

El superusuario puede entrar al administrador de Django en `/admin/`. Para acceder también al panel de Mundo Cartas, asígnale el rol `Administrador`:

```powershell
pipenv run python manage.py shell
```

En la consola de Python, reemplaza `TU_USUARIO` por el nombre que creaste:

```python
from django.contrib.auth import get_user_model
from registro.models import Perfil, Rol

usuario = get_user_model().objects.get(username="TU_USUARIO")
rol, _ = Rol.objects.get_or_create(nombre="Administrador")
Perfil.objects.update_or_create(user=usuario, defaults={"rol": rol})
exit()
```

Las cuentas creadas desde el registro público reciben el rol `Jugador`.

### 4. Iniciar el servidor

```powershell
pipenv run python manage.py check
pipenv run python manage.py runserver
```

Abre `http://127.0.0.1:8000/`. Detén el servidor con `Ctrl + C`.

## Conciliación de pagos

El estado de los pagos se puede revisar desde el panel de incidencias. Para conciliar los pagos que requieren verificación y expirar inscripciones vencidas, ejecuta:

```powershell
pipenv run python manage.py conciliar_pagos_webpay
```

Para consultar un pago específico, usa su identificador:

```powershell
pipenv run python manage.py conciliar_pagos_webpay --pago ID_DEL_PAGO
```

El proyecto no configura un proceso automático para ejecutar este comando periódicamente. La expiración de inscripciones también se revisa durante algunos flujos de la aplicación.

## Rutas principales

- `/`: inicio y noticias de portada.
- `/cuentas/registro/` y `/cuentas/iniciar_sesion/`: registro y acceso.
- `/torneos/`: torneos publicados e inscripciones.
- `/mi-perfil/`: perfil, historial y actividad del jugador.
- `/gestion/panel/`: panel de administración de Mundo Cartas.
- `/admin/`: administrador estándar de Django.

## Estructura del proyecto

- `mundoCartas/`: configuración, `settings.py` y rutas principales.
- `gestion/`: inicio, panel, perfiles, jugadores, comentarios, noticias y notificaciones.
- `registro/`: perfiles, roles, formularios y autenticación.
- `torneo/`: juegos, ligas, torneos, inscripciones, resultados y clasificaciones.
- `pagos/`: integración Webpay, ventas, pagos, incidencias y conciliación.
- `media/`: imágenes cargadas localmente.

## Limitaciones actuales

- Webpay está configurado con credenciales de integración de pruebas; no procesa cobros reales.
- La plataforma identifica hasta ocho clasificados distintos para la liga, pero todavía no administra los partidos ni los resultados del cuadro de eliminación directa.
- Los resultados validan posiciones y su orden según puntos. La cantidad de rondas es opcional; cuando se indica, la suma de victorias, empates y derrotas no puede superarla.
- El progreso de la liga muestra el objetivo de ocho torneos, pero el sistema todavía no impide asociar más de ocho.
- El envío real de correos requiere configurar un servidor SMTP en `.env`.

La base de datos, las imágenes y las claves locales no se comparten entre integrantes. Git excluye `.env`, `db.sqlite3`, `media/`, `__pycache__/` y `*.pyc`.
