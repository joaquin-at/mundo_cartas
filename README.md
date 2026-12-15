# Mundo Cartas

Plataforma desarrollada con Django para administrar juegos de cartas, torneos, ligas, jugadores e inscripciones. Usa SQLite para desarrollo local y guarda imágenes cargadas en la carpeta `media/`.

## Funcionalidades

### Clasificación, resultados y ligas

- Inscripción gratuita o pagada y cancelación de inscripciones desde la cuenta del jugador.
- Historial del jugador con torneos, posiciones y puntos; clasificación general por juego.
- Gestión de jugadores con ciudad, avatar, puntos, torneos jugados, victorias, Top 4, porcentaje de victorias e historial.
- Administración de ligas con temporadas, fechas asociadas a torneos, puntajes por fecha, cronología, podios y clasificación acumulada.
- Cada liga admite hasta ocho torneos asociados y se seleccionan hasta ocho jugadores distintos para el playoff.
- Registro de asistencia, resultados, rondas opcionales y validación del orden de posiciones por puntos.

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
git clone --branch feature/jalarcon --single-branch https://github.com/joaquin-at/mundo_cartas.git
cd mundo_cartas
pipenv sync
```

**Importante:** la rama por defecto del repositorio es `main`, que conserva el commit inicial. La aplicación documentada aquí está en `feature/jalarcon`. Si ya clonaste el repositorio en otra rama, cámbiate a la rama de la aplicación con:

```powershell
git fetch origin
git switch --track origin/feature/jalarcon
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
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=tu-cuenta@gmail.com
EMAIL_HOST_PASSWORD=clave-de-aplicacion-de-google
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=Mundo Cartas <tu-cuenta@gmail.com>
```

En Gmail, activa la verificación en dos pasos y crea una contraseña de aplicación para Mundo Cartas. Usa esa clave de 16 caracteres en `EMAIL_HOST_PASSWORD`, sin espacios; no uses la contraseña normal de Gmail. Google puede ocultar esta opción en algunas cuentas de trabajo, educativas o con Protección Avanzada. Consulta la [ayuda de Google sobre contraseñas de aplicación](https://support.google.com/accounts/answer/185833?hl=es) y la [configuración SMTP de Gmail](https://support.google.com/mail/answer/7104828?hl=es).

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

## Recorrido de pago de prueba Webpay

La integración actual usa Webpay Plus en ambiente de integración mediante las credenciales de prueba incluidas en el SDK de Transbank (`IntegrationType.TEST`). **No realiza cobros reales.**

1. Desde la cuenta administradora, crea un torneo con precio mayor que cero y publícalo con fecha futura.
2. Registra o inicia sesión con una cuenta Jugador, inscríbete en ese torneo y abre el resumen de pago.
3. Pulsa **Pagar**. Mundo Cartas crea una venta y un intento, reserva el cupo y redirige al formulario de prueba de Transbank.
4. En el formulario usa una tarjeta de integración de Transbank. Para una prueba de aprobación, la documentación oficial indica la Visa `4051885600446623`, RUT `11.111.111-1` y clave `123`. Consulta la [documentación de tarjetas de prueba de Webpay](https://transbankdevelopers.com/documentacion/como_empezar) por si los datos cambian.
5. Al volver a Mundo Cartas, una respuesta aprobada confirma la inscripción. Revisa el resultado en el perfil del jugador y en Administración → Incidencias de pagos.

Las inscripciones gratuitas se confirman directamente y no pasan por Webpay. En desarrollo, el retorno de Webpay vuelve a la URL local del servidor que inició el pago.

### Límites del flujo de pagos

- La reserva para pagar vence a los cinco minutos (`WEBPAY_MINUTOS_PARA_EXPIRAR`). Un pago pendiente, en revisión o con incidencia no se libera automáticamente mientras Transbank no resuelva su estado.
- La conciliación se puede ejecutar manualmente con `pipenv run python manage.py conciliar_pagos_webpay`. No hay un proceso programado en segundo plano; algunas pantallas también disparan la limpieza de inscripciones vencidas.
- Al cancelar un torneo, los pagos aprobados pasan a Incidencias. La devolución se procesa en Transbank y luego se registra en el panel; Mundo Cartas no la ejecuta automáticamente.
- El envío SMTP del aviso de cancelación requiere configurar credenciales reales en `.env`. Los correos que fallan no se reintentan automáticamente.

## Respaldo y recuperación

La base SQLite `db.sqlite3` contiene las cuentas, inscripciones, torneos y pagos. `media/` contiene archivos subidos, como imágenes. `.env` contiene claves privadas. Respalda los tres archivos/carpetas fuera del repositorio y restringe el acceso al respaldo porque incluye credenciales.

### Crear un respaldo en Windows

Detén el servidor con `Ctrl + C` antes de copiar SQLite. Ejecuta desde la carpeta que contiene `manage.py`:

```powershell
$fechaRespaldo = Get-Date -Format "yyyyMMdd-HHmmss"
$rutaRespaldo = Join-Path "$env:USERPROFILE\Desktop\respaldos-mundo-cartas" $fechaRespaldo
New-Item -ItemType Directory -Force -Path $rutaRespaldo
Copy-Item .\db.sqlite3 (Join-Path $rutaRespaldo "db.sqlite3")
if (Test-Path .\media) { Copy-Item .\media (Join-Path $rutaRespaldo "media") -Recurse }
Copy-Item .\.env (Join-Path $rutaRespaldo ".env")
```

Guarda el respaldo en un lugar separado del proyecto. No subas `db.sqlite3`, `media/` ni `.env` a Git.

### Recuperar un respaldo

Detén el servidor. Conserva una copia del estado actual y reemplaza `C:\ruta\al\respaldo\fecha` por la carpeta del respaldo. El ejemplo conserva la carpeta `media/` actual con otro nombre antes de restaurar:

```powershell
$rutaRespaldo = "C:\ruta\al\respaldo\fecha"
$marcaRestauracion = Get-Date -Format "yyyyMMdd-HHmmss"
Copy-Item (Join-Path $rutaRespaldo "db.sqlite3") .\db.sqlite3 -Force
Copy-Item (Join-Path $rutaRespaldo ".env") .\.env -Force
if (Test-Path .\media) { Move-Item .\media ".\media-antes-restauracion-$marcaRestauracion" }
if (Test-Path (Join-Path $rutaRespaldo "media")) { Copy-Item (Join-Path $rutaRespaldo "media") .\media -Recurse }
```

Con la rama de código compatible, instala dependencias y aplica las migraciones pendientes:

```powershell
pipenv sync
pipenv run python manage.py migrate
pipenv run python manage.py runserver
```

Si restauras `.env`, verifica que corresponda al entorno y mantén sus claves privadas fuera del repositorio.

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

### App `pagos`

`pagos/models.py` guarda ventas, detalles y cada intento de pago. `pagos/webpay.py` crea y confirma transacciones Webpay Plus; `pagos/views/cliente.py` inicia el pago del jugador y `pagos/views/webpay.py` procesa el retorno de Transbank. `pagos/views/incidencias.py` ofrece al administrador la revisión, cierre sin cobro y registro de devoluciones ya procesadas. `pagos/conciliacion.py` consulta estados y vence inscripciones; el comando `conciliar_pagos_webpay` permite ejecutarlo manualmente.

## Limitaciones actuales

- Webpay está configurado con credenciales de integración de pruebas; no procesa cobros reales.
- La plataforma identifica hasta ocho clasificados distintos para la liga, pero todavía no administra los partidos ni los resultados del cuadro de eliminación directa.
- Los resultados validan posiciones y su orden según puntos. La cantidad de rondas es opcional; cuando se indica, la suma de victorias, empates y derrotas no puede superarla.
- El límite cuenta todos los torneos asociados a la liga, incluidos los cancelados.
- El envío real de correos requiere configurar un servidor SMTP en `.env`.

La base de datos, las imágenes y las claves locales no se comparten entre integrantes. Git excluye `.env`, `db.sqlite3`, `media/`, `__pycache__/` y `*.pyc`.
