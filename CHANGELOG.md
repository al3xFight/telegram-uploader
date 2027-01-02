# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado semántico.

## [No publicado]

### Cambiado
- Al elegir el destino anterior en la ventana se elimina un bloque de código que ya no se ejecutaba (resto de una forma anterior de hacerlo).
- La pantalla de Ajustes deja de usar métodos internos del controlador de destino: esos métodos pasan a ser públicos.


## [1.6.1] - 2026-12-31

### Corregido
- Al redirigir la salida en Windows ya no falla por caracteres que la página de códigos no puede representar: la salida redirigida se escribe en UTF-8. (#24)
- Si la sesión guardada ya no es válida (Telegram deja de reconocerla), la ventana lleva al asistente en lugar de quedarse con un error. (#52)
- Marcar o desmarcar «simulación» y «borrar tras subir» en Ajustes habilita el botón Guardar y el cambio se conserva al guardar.
- El campo del código de inicio de sesión admite los 6 dígitos que usa Telegram.

### Cambiado
- Los avisos de la ventana (mensajes emergentes) ya no ocultan errores inesperados; solo se ignoran los fallos esperables al actualizar la página.
- Se documenta en el código por qué la conexión y la espera de tareas capturan interrupciones para limpiar antes de relanzar.
- El ejecutable de Windows se genera sin ventana de consola.


## [1.6.0] - 2026-12-28

### Añadido
- Carpeta `datos/` para los datos de ejecución: `subidos.json`, `parciales.json` y `cache/destinos.json`. Al arrancar, `migrar_datos()` mueve los archivos antiguos de la raíz a `datos/` sin pisar los que ya existan y avisa si algo no se pudo mover. **Aviso:** si vuelves a la 1.5.0 después de migrar, puede volver a subir archivos que ya estaban en el registro.
- Prueba `test/test_config_antigua.py`: una configuración antigua con claves de opciones retiradas sigue cargando y no se reescribe al guardar.

### Cambiado
- Se retiran de Ajustes, de los valores por defecto (`CONFIG_DEFAULTS`) y de i18n las opciones que aún no tenían efecto: álbumes, programar y hora, al terminar, despertar y espera, batería y resumen al finalizar. Se conservan plantilla, simulación y borrar tras subir, que sí funcionan. El código actual de esas opciones queda en el historial de git y su seguimiento en el Issue #51.
- `construir_pantalla_config` baja de 335 a 280 líneas no vacías (límite de `test_tamano.py`).

### Corregido
- Reparación de `gui_ajustes.py` tras el recorte: se restauran cierres de secciones y el `try/except` de `valor_vel` en `descartar()`; comportamiento idéntico al anterior (las 496 pruebas previas siguen en verde).

## [1.5.0] - 2026-12-01

### Añadido
- Inicio de sesión con código QR en la interfaz gráfica (Issue #29), para cuando Telegram no envía el código de verificación. Se activa con la casilla «Iniciar sesión con código QR» de la pantalla de subida: la ventana muestra el QR, se renueva solo si caduca y, si la cuenta tiene verificación en dos pasos, pide la contraseña. Solo se usa si no hay una sesión guardada.
- `LoginQR` e `iniciar_sesion_qr` en `servicio.py`; `ejecutar_servicio` acepta `CallbacksLogin` (código por mensaje) o `LoginQR`.
- `PuenteQR` y `matriz_qr` en `gui_modelo.py`. La URL del QR y la contraseña de dos pasos no se guardan ni se registran (invariante 11).
- Dependencia `qrcode` 8.2 (BSD) en `requirements-gui.txt`. Solo se usa su matriz de cuadros, sin Pillow.
- 14 pruebas nuevas (116 en total).

### Cambiado
- La subida con `--limite N` pasa de la versión 1.5.0 a la 1.6.0.

## [1.4.1] - 2026-11-26

### Añadido
- Ejecutable de Windows de la interfaz gráfica, construido con `flet pack` (PyInstaller): `python -m herramientas.empaquetar` genera `dist\TelegramUploader\TelegramUploader.exe` y muestra su hash SHA-256.
- `herramientas/empaquetar.py`: comprueba que `flet-cli` sea la versión verificada (1.1.2), corrige un error de esa versión en Windows (abre un archivo en modo binario indicando una codificación), construye el ejecutable y calcula el hash.
- `subir_a_telegram_gui.py`: lanzador de la interfaz gráfica, que además es el punto de entrada del ejecutable.
- `requirements-build.txt` con `flet-cli` 1.1.2 y PyInstaller 6.22.3 fijados.
- `calcular_directorio_base()` en `constantes.py`.
- 8 pruebas nuevas (101 en total).

### Cambiado
- Cuando el programa está empaquetado, `config.json`, la sesión de Telegram y `subidos.json` se guardan junto al `.exe`. En desarrollo no cambia nada: siguen en la carpeta del proyecto.

## [1.4.0] - 2026-11-14

### Añadido
- Interfaz gráfica de escritorio opcional, con Flet: `python -m telegram_uploader.gui`. Pantalla de configuración (validada, con el `api_hash` oculto), pantalla de subida (carpeta, opciones, simulación, progreso por archivo y total, y lista de eventos) e inicio de sesión de Telegram con diálogos de teléfono, código y contraseña de dos pasos.
- Confirmación explícita antes de subir con la opción de borrar los archivos originales.
- `requirements-gui.txt` con Flet fijado en 1.1.2 (Apache-2.0). La línea de comandos no lo necesita.
- Módulos `gui.py` (solo dibujo, con Flet) y `gui_modelo.py` (lógica sin pantalla). Una prueba comprueba que solo `gui.py` importa Flet y que el resto funciona sin él.
- 30 pruebas nuevas (93 en total).

### Cambiado
- `validar_carpeta` y `resolver_ajustes` pasan de `cli.py` a `servicio.py` para compartirlas entre las dos interfaces, sin cambio de comportamiento.

## [1.3.2] - 2026-11-13

### Cambiado
- `rich` sube de 12.6.0 a 15.0.0, porque `flet-desktop` (necesario para la futura interfaz gráfica) exige `rich>=13`. La consola se ve igual y las 63 pruebas pasan.
- Cambian las dependencias transitivas de `rich`: `commonmark` se reemplaza por `markdown-it-py` y `mdurl`. Licencias verificadas con `pip-licenses`.

## [1.3.1] - 2026-11-13

### Añadido
- `ErrorDeUso` (`errores.py`): la lógica lanza excepciones con la clave del texto en lugar de usar `sys.exit`.
- `ReporteProgreso` (`progreso.py`): interfaz con la que la lógica informa el avance de las subidas.
- `servicio.py`: flujo completo de subida (`Solicitud`, `CallbacksLogin`, `ResultadoSubida`), que acepta funciones propias para el inicio de sesión de Telegram.
- 12 pruebas nuevas (63 en total).

### Cambiado
- Separación de la lógica y la consola, sin cambio visible para quien usa la línea de comandos: `subida.py` ya no usa `rich` y `cli.py` pasa a ser un cliente del servicio. Es el requisito previo de la interfaz gráfica (#9).

## [1.3.0] - 2026-11-12

### Añadido
- Reanudación de subidas por fragmentos dentro de la misma ejecución: si un intento falla, el reintento envía solo los fragmentos que faltan, con el mismo identificador de archivo, y la barra de progreso arranca en lo ya subido.
- Mensajes en español e inglés al reanudar y cuando Telegram ya no conserva los fragmentos.
- 6 pruebas nuevas (51 en total), incluida una que comprueba que los fragmentos enviados reproducen el archivo original.

### Cambiado
- Si un fragmento falla, se cancelan los pendientes en lugar de dejarlos subiéndose en segundo plano.
- Si Telegram ya no conserva fragmentos de un archivo, la subida se reinicia desde cero con un identificador nuevo.

## [1.2.1] - 2026-11-10

### Cambiado
- Las operaciones de archivo (tamaño, lectura de fragmentos y borrado local) se ejecutan en hilos con `asyncio.to_thread` y ya no bloquean el bucle asíncrono.
- `subir_archivo` se dividió en funciones de una sola responsabilidad (`preparar_medios`, `crear_callback_progreso`, `simular_subida`, `enviar_con_reintentos` y `finalizar_subida`).
- `menu_configuracion` usa una tabla de opciones (`EDICIONES`) en lugar de ramas encadenadas.
- `ruff` bloquea la integración continua; los hallazgos pasaron de 8 a 0.

### Añadido
- 7 pruebas nuevas (45 en total).

## [1.2.0] - 2026-11-07

### Añadido
- Pruebas automatizadas con `pytest`: 38 pruebas, con un cliente de Telegram simulado.
- Documentación: `README.md`, `ARQUITECTURA.md` y este registro de cambios.
- `herramientas/contexto.py`: genera el contexto del proyecto para pegar a un asistente de IA.
- Ejecución como paquete: `python -m telegram_uploader`.
- `requirements-dev.txt`.
- Integración continua con GitHub Actions (ruff y pytest en Python 3.10 y 3.12).
- Versiones fijas de dependencias; `cryptg` incluido según la versión de Python.
- `PLAN_DEL_PROYECTO.md`: visión, alcance, restricciones, backlog, registro de riesgos y método de trabajo.
- `GUIA_DESARROLLO.md`: guía para agregar funciones, con apoyo de IA.
- Plantilla de solicitud de cambio (`.github/ISSUE_TEMPLATE/`).
- Licencia MIT (`LICENSE`).

### Cambiado
- La documentación indica cómo instalar ffmpeg.

### Seguridad
- `.gitignore` ampliado para excluir también archivos de contexto y de trabajo.

## [1.1.6] - 2026-11-07

### Cambiado
- El código se reorganizó del archivo único al paquete `telegram_uploader` (8 módulos), con reglas de dependencia entre módulos.
- `main()` se dividió en funciones de una sola responsabilidad.
- Advertencias de ruff: de 19 a 8 (la configuración se ajustó en este paso: `E501` ignorado en `i18n.py` y reglas relajadas en pruebas).

## [1.1.5] - 2026-11-07
(incluye la etiqueta `v1.1.4`, que apunta al mismo commit)

### Cambiado
- El idioma se gestiona con la clase `Traductor`; se eliminó la variable global.
- Advertencias de ruff: de 29 a 24.

## [1.1.3] - 2026-11-07

### Cambiado
- `subir_archivo` pasó de 11 parámetros a 3 (`ContextoSubida`, `OpcionesSubida`, `ruta`).
- Advertencias de ruff: de 31 a 29.

## [1.1.2] - 2026-11-07

### Cambiado
- Se atendieron hallazgos de `ruff`: de 53 a 31 advertencias.
- Las excepciones silenciadas se reemplazaron por excepciones específicas y registro de depuración.
- Se dejó de usar una función privada de Telethon (`helpers._maybe_await`).

## [1.1.1] - 2026-11-07

### Corregido
- `--borrar-local` ya no provoca `FileNotFoundError` ni interrumpe la cola: la clave del archivo
  se calcula
