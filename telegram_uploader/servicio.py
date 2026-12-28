"""Flujo completo de subida, sin depender de la consola.

Lo usan tanto la línea de comandos como la interfaz gráfica: cada una prepara
una Solicitud, elige su reportero de progreso y, si quiere, sus funciones de login.
"""
from dataclasses import dataclass, field, replace
from pathlib import Path

from telethon.errors import RPCError

from .consola import log
from .errores import ErrorDeUso
from .i18n import t
from .medios import (
    LIMITE_GRATIS,
    LIMITE_PREMIUM,
    aplicar_limite,
    clasificar_archivos,
    encontrar_archivos,
    obtener_timestamp_orden,
    ordenar_archivos,
    tipo_de_archivo,
)
from .progreso import ReporteProgreso
from .registro import cargar_registro, normalizar_destino, ya_subido
from .servicio_cuenta import Cuenta, cuenta_de_cliente, leer_cuenta  # noqa: F401
from .servicio_destinos import (  # noqa: F401
    Destino,
    OpcionesDestinos,
    TemaForo,
    carpeta_fotos_destinos,
    completar_destino_manual,
    crear_tema,
    listar_destinos,
    listar_temas,
    motivo_sin_permiso,
    temas_de_destino,
    verificar_destino,
)
from .servicio_login import (  # noqa: F401
    ESPERA_REENVIO_DEFECTO,
    INTENTOS_QR,
    CallbacksLogin,
    LoginQR,
    _iniciar_sesion,
    firmar_con_contrasena,
    iniciar_sesion_qr,
    pedir_codigo,
    pista_contrasena,
    sesion_es_de,
    verificar_codigo,
    verificar_credenciales,
)
from .subida import OpcionesSubida, crear_cliente, ejecutar_subidas, resolver_destino


@dataclass(frozen=True)
class Solicitud:
    """Qué se va a subir y con qué cuenta."""

    api_id: int
    api_hash: str
    canal: str
    carpeta: Path
    solo_videos: bool
    opciones: OpcionesSubida
    tipos: frozenset | None = None  # si se indica, tiene prioridad sobre solo_videos
    orden: str = "fecha"
    descendente: bool = False
    limite: int | None = None
    archivos: tuple[Path, ...] | None = None


@dataclass(frozen=True)
class ResultadoSubida:
    encontrados: int = 0
    pendientes: int = 0
    subidos: int = 0
    omitidos: list = field(default_factory=list)
    premium: bool = False


def buscar_pendientes(  # noqa: PLR0913, PLR0917
    carpeta: Path, solo_videos: bool, registro: dict, destino="", tipos=None,
    orden: str = "fecha", descendente: bool = False, limite=None,
):
    """Devuelve (todos_los_archivos, pendientes para ese destino), ordenados según el criterio."""
    archivos = list(encontrar_archivos(carpeta, solo_videos=solo_videos, tipos=tipos))
    archivos = ordenar_archivos(archivos, orden, descendente)
    pendientes = [a for a in archivos if not ya_subido(registro, a, destino)]
    return archivos, aplicar_limite(pendientes, limite)


async def ejecutar_servicio(solicitud: Solicitud, reporte: ReporteProgreso,  # noqa: C901, PLR0912, PLR0915
                            login: CallbacksLogin | LoginQR | None = None,
                            *, al_evento_archivo=None, pausa=None) -> ResultadoSubida:
    """Busca los pendientes, inicia sesión, sube y devuelve cuántos se subieron.

    Sin `login`, Telethon pide teléfono y código por consola, como siempre. Con
    `LoginQR` se inicia sesión escaneando un QR, solo si no hay una sesión guardada.
    """
    registro = cargar_registro()
    clave_destino = clave_destino_de(solicitud.canal, solicitud.opciones.tema_id)
    if solicitud.archivos is not None:
        archivos = list(solicitud.archivos)
        pendientes = []
        for ruta in archivos:
            if ya_subido(registro, ruta, clave_destino):
                log.warning(t("log_skip_uploaded", nombre=ruta.name), extra={"tipo": "warn"})
            else:
                pendientes.append(ruta)
    else:
        archivos, pendientes = buscar_pendientes(
            solicitud.carpeta, solicitud.solo_videos, registro, clave_destino, solicitud.tipos,
            solicitud.orden, solicitud.descendente, solicitud.limite)
    log.info(t("log_found_files", n=len(archivos)), extra={"tipo": "info"})
    log.info(t("log_pending_files", n=len(pendientes)), extra={"tipo": "info"})
    omitidos = []
    _premium = False
    if not pendientes:
        log.info(t("log_nothing_new"), extra={"tipo": "info"})
        return ResultadoSubida(len(archivos), 0, 0, omitidos, _premium)

    client = crear_cliente(solicitud.api_id, solicitud.api_hash)
    subidos = 0
    try:
        await _iniciar_sesion(client, login)
        _me = None
        _get_me = getattr(client, "get_me", None)
        if callable(_get_me):
            try:
                _me = await _get_me()
            except (RPCError, OSError, AttributeError, TypeError, ValueError):
                _me = None
        _premium = bool(getattr(_me, "premium", False))
        _limite = LIMITE_PREMIUM if _premium else LIMITE_GRATIS
        if pendientes:
            _clas = clasificar_archivos(pendientes, _limite)
            omitidos = ([(r, "vacio") for r in _clas["vacios"]]
                        + [(r, "sin_permiso") for r in _clas["sin_permiso"]]
                        + [(r, "grande") for r in _clas["grandes"]])
            pendientes = _clas["ok"]
            if omitidos:
                log.warning(t("gui_revision_omitidos", n=len(omitidos)), extra={"tipo": "warn"})
        if not pendientes:
            log.info(t("log_nothing_new"), extra={"tipo": "info"})
            return ResultadoSubida(len(archivos), 0, 0, omitidos, _premium)
        opciones = replace(solicitud.opciones, premium=_premium)
        destino = await resolver_destino(client, solicitud.canal)
        if solicitud.opciones.dry_run:
            log.info(t("dry_run_start"), extra={"tipo": "info"})
        ya_subidos = sum(1 for r in archivos if ya_subido(registro, r, clave_destino))
        subidos = await ejecutar_subidas(
            client, destino, pendientes, registro, opciones, reporte,
            clave_destino=clave_destino, al_evento_archivo=al_evento_archivo, pausa=pausa,
            ya_subidos=ya_subidos)
        if solicitud.opciones.dry_run:
            log.info(t("log_dry_finished", total=len(pendientes)), extra={"tipo": "fin"})
        else:
            log.info(t("log_finished", ok=subidos, total=len(pendientes)), extra={"tipo": "fin"})
    except KeyboardInterrupt:
        log.warning(t("log_interrupted"), extra={"tipo": "warn"})
    finally:
        await client.disconnect()
    return ResultadoSubida(len(archivos), len(pendientes), subidos, omitidos, _premium)


def validar_carpeta(ruta) -> Path:
    """Comprueba que la carpeta exista; lanza ErrorDeUso si no."""
    carpeta = Path(ruta).expanduser()
    if not carpeta.is_dir():
        raise ErrorDeUso("err_carpeta_not_found", carpeta=carpeta)
    return carpeta


def tema_desde_config(valor, canal="") -> int | None:
    """ID de tema válido (entero positivo) o None. Se ignora en Mensajes guardados."""
    if normalizar_destino(canal) == "me":
        return None
    try:
        tema = int(str(valor).strip())
    except ValueError:
        return None
    return tema if tema > 0 else None


def clave_destino_de(canal, tema_id=None) -> str:
    """Destino normalizado para el registro; con tema, «destino#tema»."""
    base = normalizar_destino(canal)
    return f"{base}#{tema_id}" if tema_id and base != "me" else base


def resolver_ajustes(args, config: dict):
    """Combina la configuración guardada y los ajustes de la ejecución; valida.

    `args` es cualquier objeto con chunks_paralelos, pausa_min y pausa_max (None para usar
    la configuración), borrar_local, dry_run y paralelo: los argumentos de la consola o los
    de la ventana. Lanza ErrorDeUso si algo es inválido.
    Devuelve (api_id, api_hash, canal, opciones).
    """
    try:
        api_id = int(config["api_id"])
    except (TypeError, ValueError):
        raise ErrorDeUso("err_api_id_invalid_saved") from None

    chunks_paralelos = args.chunks_paralelos if args.chunks_paralelos is not None else int(config["chunks_paralelos"])
    pausa_min = args.pausa_min if args.pausa_min is not None else float(config["pausa_min"])
    pausa_max = args.pausa_max if args.pausa_max is not None else float(config["pausa_max"])

    if chunks_paralelos < 1:
        raise ErrorDeUso("err_chunks_min1")
    if pausa_min < 0 or pausa_max < 0:
        raise ErrorDeUso("err_pausas_negative")
    if pausa_max > 0 and pausa_min > pausa_max:
        pausa_min, pausa_max = pausa_max, pausa_min

    opciones = OpcionesSubida(
        borrar_local=args.borrar_local, dry_run=args.dry_run,
        pausa_min=pausa_min, pausa_max=pausa_max, chunks_paralelos=chunks_paralelos,
        archivos_simultaneos=args.paralelo,
        tema_id=(args.tema_id if getattr(args, "tema_id", None) is not None
                 else tema_desde_config(config.get("tema_id"), config["canal"])),
        plantilla=str(config.get("plantilla") or ""),
    )
    return api_id, str(config["api_hash"]), config["canal"], opciones


def contar_pendientes(carpeta: Path, solo_videos: bool, registro: dict, destino="", tipos=None):
    """Como buscar_pendientes, pero sin ordenar: no consulta ffprobe, así que es rápido para mostrar conteos."""
    archivos = list(encontrar_archivos(carpeta, solo_videos=solo_videos, tipos=tipos))
    return archivos, [a for a in archivos if not ya_subido(registro, a, destino)]


def filas_tabla(archivos, registro: dict, destino="", raiz=None, fechas=None) -> list[dict]:
    """Filas para la tabla de selección: ruta, tipo, tamaño, fecha, ya_subido.

    `seleccionable` es False cuando el archivo ya está en el registro para ese
    destino; la GUI deshabilita su casilla. `subtitulo` es la carpeta relativa a
    `raiz` (si se pasa).
    """
    base = Path(raiz).expanduser().resolve() if raiz else None
    filas = []
    for ruta in archivos:
        ruta_path = Path(ruta)
        subido = ya_subido(registro, ruta_path, destino)
        try:
            tamano = ruta_path.stat().st_size
        except OSError:
            tamano = 0
        subtitulo = ""
        if base is not None:
            try:
                rel = ruta_path.resolve().relative_to(base)
                subtitulo = str(rel.parent) if str(rel.parent) != "." else ""
            except (OSError, ValueError):
                subtitulo = ""
        filas.append({
            "ruta": ruta_path,
            "nombre": ruta_path.name,
            "tipo": tipo_de_archivo(ruta_path),
            "tamano": tamano,
            "fecha": (fechas.get(ruta_path) if fechas is not None else None) or obtener_timestamp_orden(ruta_path),
            "ya_subido": subido,
            "seleccionable": not subido,
            "subtitulo": subtitulo,
        })
    return filas


def rutas_seleccionadas(filas, seleccionadas) -> tuple[Path, ...]:
    """Rutas en el orden de `filas` cuyos índices están en `seleccionadas`."""
    indices = set(seleccionadas)
    return tuple(fila["ruta"] for i, fila in enumerate(filas) if i in indices)
