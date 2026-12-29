# Arquitectura de Telegram Uploader

> Guía para quien vaya a **modificar o ampliar** el programa, sea una persona o un asistente de IA.
> Para usarlo, ver `README.md`. Para generar un archivo listo para pegar a una IA:
> `python herramientas/contexto.py` (ver la sección 7).

## 1. Qué hace

Sube videos y archivos grandes a un canal privado de Telegram usando la cuenta personal del usuario
(Telethon, no un bot). Sube fragmentos en paralelo, genera miniaturas, ordena por fecha, recuerda lo
ya subido y funciona en español e inglés.

## 2. Estructura

| Archivo | Responsabilidad (una sola) |
|---|---|
| `subir_a_telegram.py` | Lanzador de 15 líneas. Solo llama a `cli.ejecutar()`. |
| `subir_a_telegram_gui.py` | Lanzador de la interfaz gráfica y punto de entrada del ejecutable. Solo llama a `telegram_uploader.gui.ejecutar()`. |
| `herramientas/empaquetar.py` | Construye el ejecutable de Windows con `flet pack`: comprueba la versión de `flet-cli`, corrige un error conocido de esa versión, construye y calcula el SHA-256. Se ejecuta con `python -m herramientas.empaquetar` y necesita `requirements-build.txt`. |
| `telegram_uploader/constantes.py` | Valores fijos, rutas y `CONFIG_DEFAULTS`. `calcular_directorio_base()` decide dónde viven `config.json`, la sesión y el registro: la carpeta del proyecto, o la del `.exe` si el programa está empaquetado. No importa nada del paquete. |
| `telegram_uploader/consola.py` | `console` (rich) y `log`. No importa nada del paquete. |
| `telegram_uploader/errores.py` | `ErrorDeUso`: excepción con la clave del texto, sus datos y claves de pistas de ayuda, que la lógica lanza en lugar de usar `sys.exit`; cada interfaz decide cómo mostrarla. No importa nada del paquete. |
| `telegram_uploader/progreso.py` | `ReporteProgreso`: interfaz con la que la lógica informa el avance (total, inicio, avance y fin de cada archivo). No hace nada por defecto; la consola, la GUI o las pruebas la implementan. No importa nada del paquete. |
| `telegram_uploader/i18n.py` | Textos `STRINGS` (es/en), clase `Traductor`, función `t()`. |
| `telegram_uploader/config.py` | Leer/guardar `config.json`, asistente, menú `--config`, enmascarar secretos. |
| `telegram_uploader/registro.py` | `subidos.json` (evita duplicados) y `clave_archivo()`. |
- `parciales.py`: estado parcial de subidas por partes (file_id, partes completadas) para reanudar entre sesiones; usa `parciales.json`.
| `telegram_uploader/sesion.py` | `SesionCompartida`: un solo cliente de Telethon por pantalla, conectado una vez y prestado de uno en uno, para que la lista, los permisos y los temas no abran el mismo archivo de sesión a la vez. Cierre limpio con `cerrar()`. |
| `telegram_uploader/cache_destinos.py` | Caché en disco (`cache/destinos.json`) de la lista de canales y grupos, para mostrarla al instante. Solo guarda id, título, tipo y marcas; nunca credenciales. Escritura atómica; si el archivo es de otra cuenta o versión, se ignora. |
| `telegram_uploader/medios.py` | Buscar archivos, orden cronológico, ffprobe/ffmpeg, miniaturas. |
| `telegram_uploader/subida.py` | Cliente de Telegram, subida por fragmentos con reanudación entre reintentos, reintentos, avance mediante ReporteProgreso, Incluye ReporteRich, la barra de progreso de la consola. |
| `telegram_uploader/servicio.py` | Flujo completo de subida (`ejecutar_servicio`): busca pendientes, inicia sesión, sube y devuelve un `ResultadoSubida`. Recibe una `Solicitud`, un `ReporteProgreso` y, opcionalmente, `CallbacksLogin` (teléfono, código y contraseña de 2FA) o `LoginQR` (inicio de sesión escaneando un QR, solo si no hay sesión guardada; `iniciar_sesion_qr` lo renueva si caduca y pide la 2FA). Lo usan la línea de comandos y la interfaz gráfica. |
| `telegram_uploader/servicio_login.py` | Inicio de sesión: QR, código, 2FA y verificación de credenciales. |
| `telegram_uploader/servicio_destinos.py` | Destinos: lista, permisos, verificación y temas de foro. |
| `telegram_uploader/servicio_cuenta.py` | Datos de la cuenta que tiene la sesión iniciada. |
| `telegram_uploader/gui_modelo.py` | Lógica de la interfaz gráfica que no necesita pantalla: `ReporteEstado` (estado del progreso), `PuenteLogin` y `PuenteQR` (entregan teléfono, código, 2FA o la URL del QR a Telethon sin conservarlos), `matriz_qr` (convierte la URL en los cuadros del QR), `validar_formulario`, `crear_solicitud` y `ManejadorEventos` (mensajes del registro). No importa Flet, por eso se prueba con pytest y en la integración continua. |
| `telegram_uploader/modelo_asistente.py` | Lógica del asistente: pasos, países, teléfono, código e idioma, sin Flet. |
| `telegram_uploader/modelo_destinos.py` | Lógica de destinos, temas y carpetas recordadas, sin Flet. |
| `telegram_uploader/modelo_archivos.py` | Lógica de la tabla de archivos: tamaños, filtros, orden y velocidad, sin Flet. |
| `telegram_uploader/gui.py` | Ventana de escritorio con Flet: pantallas de configuración y de subida, diálogos de inicio de sesión y diálogo con el QR. Solo dibuja; la lógica está en `gui_modelo.py`. Es el único módulo que importa Flet y necesita `requirements-gui.txt`. Se abre con `python -m telegram_uploader.gui`. |
| `telegram_uploader/gui_subida.py` | Pantalla de subida: carpeta, tabla de archivos, progreso y eventos. |
| `telegram_uploader/gui_ajustes.py` | Pantalla de ajustes. |
| `telegram_uploader/gui_cuenta_destino.py` | Secciones de cuenta y destino de la pantalla de ajustes. |
| `telegram_uploader/gui_asistente.py` | Asistente de primer uso y sus pasos. |
| `telegram_uploader/gui_destino.py` | Selector de destino: lista, filtros, temas de foro y destino manual. |
| `telegram_uploader/gui_login.py` | Paso de inicio de sesión del asistente: teléfono, código, 2FA y QR. |
| `telegram_uploader/gui_sesion.py` | Verificación de credenciales e inicio de sesión desde el asistente. |
| `telegram_uploader/gui_tarjetas.py` | Avatares, insignias y tarjetas de destino. |
| `telegram_uploader/gui_dialogos.py` | Diálogos de historial, datos de inicio de sesión y código QR. |
| `telegram_uploader/gui_comun.py` | Constantes, estado compartido y piezas visuales comunes de la ventana. |
| `telegram_uploader/cli.py` | Argumentos, validación y preparación de la `Solicitud`; llama a `servicio.ejecutar_servicio`. Captura `ErrorDeUso` y lo convierte en mensaje y código de salida 1. Incluye `ReporteRich`, la barra de progreso de la consola. Es el único que conoce a todos. |
| `test/` | Pruebas con `pytest` (cliente de Telegram simulado, nunca se conecta). Incluye `test_config_antigua.py`: una configuración con claves de opciones retiradas sigue cargando y no se reescribe al guardar. |
| `herramientas/contexto.py` | Genera el contexto para pegar a una IA. |

**Regla de dependencias:** solo hacia abajo, nunca en círculo.

```mermaid
flowchart TD
    cli --> config
    cli --> servicio
    cli --> medios
    cli --> progreso
    cli --> errores
    cli --> i18n
    cli --> consola
    cli --> constantes
    gui --> gui_modelo
    gui --> servicio
    gui --> config
    gui --> registro
    gui --> errores
    gui --> i18n
    gui --> consola
    gui --> constantes
    gui_modelo --> servicio
    gui_modelo --> config
    gui_modelo --> progreso
    gui_modelo --> errores
    servicio --> subida
    servicio --> medios
    servicio --> registro
    servicio --> progreso
    servicio --> errores
    servicio --> i18n
    servicio --> consola
    subida --> medios
    subida --> registro
    subida --> progreso
    subida --> errores
    subida --> i18n
    subida --> consola
    subida --> constantes
    config --> i18n
    config --> consola
    config --> constantes
    i18n --> consola
    registro --> consola
    registro --> constantes
    medios --> consola
    medios --> constantes
```

## 3. Flujo de ejecución

```mermaid
flowchart TD
    A[cargar_config] --> B[configurar_idioma]
    B --> C{¿--config?}
    C -- Sí --> M[ejecutar_modo_config y salir]
    C -- No --> D[asegurar_configuracion]
    D --> E[resolver_ajustes: valida y crea OpcionesSubida]
    E --> F[obtener_carpeta]
    F --> S[servicio.ejecutar_servicio]
    S --> G[buscar_pendientes: filtra con el registro]
    G --> H{¿hay pendientes?}
    H -- No --> Z[fin]
    H -- Sí --> I[crear_cliente e iniciar sesión]
    I --> J[resolver_destino]
    J --> K[ejecutar_subidas]
    K --> L[subir_archivo por cada pendiente]
    L --> N[guardar en registro]
```

## 4. Conceptos clave

- **`OpcionesSubida`** (`subida.py`): ajustes que no cambian entre archivos (números e interruptores:
  `borrar_local`, `dry_run`, pausas, fragmentos, archivos simultáneos).
  *Si es un número o un interruptor, va aquí.*
- **`ContextoSubida`** (`subida.py`): recursos vivos compartidos (cliente, destino, semáforo, reportero de progreso).
  *Si es un objeto que "hace cosas", va aquí.*
- **`EstadoSubida`** (`subida.py`): avance de la subida por fragmentos de un archivo (`file_id` y fragmentos completados). Se crea una vez por archivo y se reutiliza entre reintentos, de modo que solo se reenvían los fragmentos que faltan.
- **`Traductor` / `t(clave, **valores)`**: devuelve el texto en el idioma activo. El idioma se fija en
  `cli.configurar_idioma`. No hay variable global de idioma.
- **Datos del usuario** (`config.json`, `sesion_telegram.session`, `subidos.json`) viven junto a
  `subir_a_telegram.py` (`DIRECTORIO_BASE`), nunca dentro del paquete.

## 5. Reglas que NO se pueden romper (invariantes)

1. **`--borrar-local` solo borra tras una subida confirmada.** En `subir_archivo`, el `return False` por
   fallo ocurre antes de `ruta.unlink()`.
2. **`clave_archivo(ruta)` se calcula ANTES de subir** (en `ejecutar_subidas`), porque con `--borrar-local`
   el archivo ya no existirá después.
3. **Nunca poner credenciales en el código, los logs ni el repositorio.** `config.json` y `*.session`
   están en `.gitignore`. `api_hash` se muestra siempre con `enmascarar()`.
4. **Configuración y registro se escriben de forma atómica** (archivo `.tmp` + `os.replace`).
5. **Todo texto visible al usuario va en `STRINGS` con la misma clave en `es` y en `en`.**
Una prueba comprueba que ambos idiomas tengan las mismas claves.

6. **Dependencias solo hacia abajo.** `constantes`, `consola`, `errores` y `progreso` no importan nada del paquete.
7. **No usar funciones privadas de Telethon** (las que empiezan con `_`): pueden romperse al actualizar.
8. **No `except Exception: pass`.** Capturar excepciones concretas. La única excepción general está en
   `subir_archivo` y lleva un `# noqa` con su justificación.
9. **Reanudar no cambia lo que se envía.** El `file_id` solo se reutiliza mientras el archivo tenga el mismo número de fragmentos; si Telegram ya no conserva alguno, la subida se reinicia desde cero con un identificador nuevo.
10. **Solo `gui.py` importa Flet.** El resto del programa funciona sin él; una prueba lo comprueba.
11. **El código de Telegram, la contraseña de 2FA y la URL del QR nunca se guardan ni se registran.** `PuenteLogin` y `PuenteQR` solo los entregan a Telethon; pruebas lo comprueban.


## 6. Recetas: cómo agregar algo tocando lo mínimo

| Quiero agregar... | Tocar |
|---|---|
| Una **opción de línea de comandos** | `cli.py` (`construir_parser` y, si hace falta, `resolver_ajustes`), `i18n.py` (texto de ayuda en es y en), `constantes.py` si tiene valor por defecto |
| Un **ajuste guardado en la configuración** | `constantes.py` (`CONFIG_DEFAULTS`), `config.py` (asistente y menú), `i18n.py` (etiquetas), `cli.resolver_ajustes` (usarlo) |
| Un **cambio en cómo se sube** un archivo | `subida.py`; si es un ajuste nuevo, un campo en `OpcionesSubida` |
| Un **criterio de filtro u orden** nuevo | `medios.py` y `servicio.buscar_pendientes` |
| Un **mensaje o idioma** nuevo | `i18n.py` |
| Algo que se **recuerde entre ejecuciones** | `registro.py` |
- `parciales.py`: estado parcial de subidas por partes (file_id, partes completadas) para reanudar entre sesiones; usa `parciales.json`.

Después de cualquier cambio:

```bash
python -m pytest -q                       # todas las pruebas deben pasar
ruff check telegram_uploader subir_a_telegram.py herramientas
```

Si agregas comportamiento nuevo, agrega también su prueba en `test/`.

## 7. Cómo pedirle un cambio a una IA

Genera el contexto y pégalo completo:

```bash
python herramientas/contexto.py                          # todo el proyecto (unos 15 mil tokens)
python herramientas/contexto.py --modulos subida         # solo subida y lo que necesita
python herramientas/contexto.py --mapa                   # solo la guía y el mapa
python herramientas/contexto.py --modulos cli --con-pruebas
```

Plantilla sugerida:

> Te paso el contexto de mi proyecto (guía, mapa y código). Quiero: **[describe el cambio]**.
> Respeta las reglas de la sección 5. Dime qué archivos cambias, dame el código completo de cada función
> modificada y escribe las pruebas nuevas. No cambies nada que no esté relacionado con esto.

Luego: copia los cambios, ejecuta `pytest` y `ruff`, y revisa el resultado antes de aceptarlo.

## 8. Limitaciones conocidas (trabajo futuro)

- Las llamadas a `ffmpeg` (atributos y miniaturas de video) son síncronas y detienen el bucle asíncrono mientras se ejecutan. Las operaciones de archivo (tamaño, lectura de fragmentos y borrado local) ya se ejecutan en hilos con `asyncio.to_thread`.
- `ruff` corre en la integración continua y hace fallar la ejecución si hay hallazgos. La fusión solo se impide si se activa la protección de rama en GitHub, que no está activada.
- Las subidas solo se reanudan dentro de la misma ejecución. Si se cierra el programa, el archivo se sube desde cero: Telegram conserva los fragmentos subidos solo entre varios minutos y varias horas, por lo que reanudar entre ejecuciones únicamente serviría si se retoma pronto.
- La capa visual (`gui.py`) no se prueba automáticamente: se verifica a mano con una lista de comprobaciones. La lógica que está detrás sí tiene pruebas.
- Telethon escribe por consola, no por la ventana, sus avisos de dato incorrecto durante el inicio de sesión; la ventana solo vuelve a pedir el dato.
- El ejecutable de Windows no está firmado: SmartScreen o el antivirus pueden avisar al abrirlo. Solo se ha construido y probado en Windows con Python 3.13 y `flet pack` 1.1.2.
- Telegram envía el código de inicio de sesión a las aplicaciones de terceros solo por la app, sin SMS; si no llega, el programa no ofrece otra vía todavía (el inicio por QR está pospuesto, Issue #29).
- El repositorio de Telethon en GitHub está archivado desde el 21 de febrero de 2026 y se mudó a Codeberg.
- El diálogo del QR se cierra cuando empieza el progreso de la subida, no en el instante exacto del escaneo, y «Cancelar» surte efecto cuando se renueva el QR (hasta 25 segundos). El inicio de sesión por QR solo existe en la ventana; la terminal sigue usando el código por mensaje.

## Estructura de la raíz y datos

- `telegram_uploader/`: código de la aplicación.
- `test/`: pruebas pytest.
- `herramientas/`: scripts auxiliares (`contexto.py`, `migrar_destinos_carpeta.py`).
- `docs/`: documentación adicional.
- `datos/`: datos de ejecución generados (`subidos.json`, `parciales.json`, `cache/destinos.json`, `backups/`). Se crea/migra automáticamente al arrancar (`migrar_datos()`).
- En la raíz quedan `config.json` y `sesion_telegram.session`, más `README.md`, `CHANGELOG.md`, `ARQUITECTURA.md`, `LICENSE`, `requirements*.txt`, `ruff.toml` y los lanzadores `subir_a_telegram*.py`.
- No se deben crear JSON nuevos en la raíz: los datos van en `datos/`.
