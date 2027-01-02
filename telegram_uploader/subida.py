"""Conexión con Telegram y subida de archivos (fragmentos en paralelo, reintentos, progreso)."""
import asyncio
import time
from datetime import datetime
import contextlib
import inspect
import mimetypes
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from telethon import TelegramClient, helpers
from telethon.errors import FilePartMissingError, FloodWaitError, RPCError
from telethon.tl.functions.upload import SaveBigFilePartRequest
from telethon.tl.types import DocumentAttributeVideo, InputFileBig

from .consola import log
from .constantes import (
    ESPERA_BASE_REINTENTO,
    EXTENSIONES_VIDEO,
    LIMITE_CAPTION_GRATIS,
    LIMITE_CAPTION_PREMIUM,
    MAX_REINTENTOS_ERROR,
    MAX_REINTENTOS_FLOOD,
    SESSION_NAME,
    TAMANO_PARTE,
    UMBRAL_ARCHIVO_GRANDE,
)
from .errores import ErrorDeUso
from .i18n import t
from .medios import generar_miniatura, obtener_atributos_video, render_plantilla
from .progreso import ReporteProgreso
from .registro import clave_archivo, guardar_registro
from .parciales import borrar_parcial, cargar_parcial, guardar_parcial

_GUARDAR_CADA_PARTES = 10
_GUARDAR_CADA_SEG = 2.0


def resolver_canal(valor: str):
    valor = str(valor).strip()
    if valor.lstrip("-").isdigit():
        return int(valor)
    return valor

def tamano_archivo(ruta: Path) -> int:
    """Tamaño del archivo en bytes (operación bloqueante, se ejecuta en un hilo)."""
    return ruta.stat().st_size


def leer_parte(ruta: Path, desplazamiento: int, tamano: int) -> bytes:
    """Lee un fragmento del archivo (operación bloqueante, se ejecuta en un hilo)."""
    with open(ruta, "rb") as f:
        f.seek(desplazamiento)
        return f.read(tamano)

@dataclass
class EstadoSubida:
    """Avance de la subida por fragmentos de un archivo.

    Se crea una vez por archivo y se reutiliza entre reintentos: así se conserva el
    file_id y no se vuelven a enviar los fragmentos que Telegram ya recibió.
    """

    file_id: int | None = None
    part_count: int = 0
    completadas: set = field(default_factory=set)

    def reiniciar(self, part_count: int) -> None:
        self.file_id = helpers.generate_random_long()
        self.part_count = part_count
        self.completadas = set()


def bytes_subidos(completadas: set, part_size: int, file_size: int) -> int:
    """Bytes que representan las partes ya subidas (la última puede ser más corta)."""
    return sum(min(part_size, file_size - idx * part_size) for idx in completadas)


def preparar_estado(estado: EstadoSubida | None, part_count: int) -> EstadoSubida:
    """Reutiliza el estado si corresponde al mismo archivo; si no, empieza uno nuevo."""
    if estado is None:
        estado = EstadoSubida()
    if estado.file_id is None or estado.part_count != part_count:
        estado.reiniciar(part_count)
    return estado


async def avisar_progreso(callback, subido: int, total: int) -> None:
    """Llama al callback de progreso, sea síncrono o asíncrono."""
    if callback:
        resultado = callback(subido, total)
        if inspect.isawaitable(resultado):
            await resultado


async def esperar_o_cancelar(tareas: list) -> None:
    """Espera todas las tareas; si una falla, cancela las demás para que no sigan en segundo plano."""
    try:
        await asyncio.gather(*tareas)
    # BaseException: limpia y relanza (incluye Ctrl+C).
    except BaseException:
        for tarea in tareas:
            tarea.cancel()
        await asyncio.gather(*tareas, return_exceptions=True)
        raise


async def upload_file_paralelo(client, ruta: Path, chunks_paralelos: int,  # noqa: C901, PLR0913, PLR0917
                               progress_callback=None, estado: EstadoSubida | None = None,
                               al_cambiar_estado=None, pausa=None):
    file_size = await asyncio.to_thread(tamano_archivo, ruta)
    if file_size <= UMBRAL_ARCHIVO_GRANDE or chunks_paralelos <= 1:
        return await client.upload_file(str(ruta), part_size_kb=512, progress_callback=progress_callback)

    part_size = TAMANO_PARTE
    part_count = (file_size + part_size - 1) // part_size
    estado = preparar_estado(estado, part_count)

    pendientes = [i for i in range(part_count) if i not in estado.completadas]
    subido = bytes_subidos(estado.completadas, part_size, file_size)

    semaforo = asyncio.Semaphore(max(1, chunks_paralelos))
    lock = asyncio.Lock()

    async def subir_parte(idx):
        nonlocal subido
        async with semaforo:
            parte = await asyncio.to_thread(leer_parte, ruta, idx * part_size, part_size)

            ok = await client(SaveBigFilePartRequest(estado.file_id, idx, part_count, parte))
            if not ok:
                raise RuntimeError(f"Telegram rechazó la parte {idx}/{part_count}")

            estado.completadas.add(idx)
            async with lock:
                subido += len(parte)
                await avisar_progreso(progress_callback, subido, file_size)
            if al_cambiar_estado is not None:
                al_cambiar_estado(estado)

    if subido:
        log.info(
            t("log_resuming", nombre=ruta.name,
              hechas=len(estado.completadas), total=part_count),
            extra={"tipo": "subiendo"},
        )
        # Al reanudar, la barra de progreso arranca en lo que ya estaba subido.
        await avisar_progreso(progress_callback, subido, file_size)


    cola: asyncio.Queue = asyncio.Queue()
    for idx in pendientes:
        cola.put_nowait(idx)

    async def trabajador() -> None:
        while True:
            try:
                idx = cola.get_nowait()
            except asyncio.QueueEmpty:
                return
            await _esperar_pausa(pausa)
            await subir_parte(idx)

    tareas = [asyncio.ensure_future(trabajador())
              for _ in range(max(1, min(chunks_paralelos, len(pendientes) or 1)))]
    await esperar_o_cancelar(tareas)
    return InputFileBig(estado.file_id, part_count, ruta.name)


@dataclass(frozen=True)
class OpcionesSubida:
    """Ajustes de comportamiento de una subida (no cambian entre archivos)."""

    borrar_local: bool = False
    dry_run: bool = False
    pausa_min: float = 3.0
    pausa_max: float = 6.0
    chunks_paralelos: int = 8
    archivos_simultaneos: int = 1
    tema_id: int | None = None  # tema de un grupo con foros; None = General
    plantilla: str = ""  # plantilla de descripción; vacía = sin caption
    premium: bool = False


@dataclass
class ContextoSubida:
    """Recursos compartidos por todas las subidas de una ejecución."""

    client: Any
    destino: Any
    semaforo: asyncio.Semaphore
    reporte: ReporteProgreso
    al_evento_archivo: object = None
    clave_destino: str = ""
    pausa: object = None
    ultimo_mensaje: int | None = None


@dataclass(frozen=True)
class EventoArchivo:
    """Estado de un archivo concreto para la lista de la GUI."""

    clave: str
    estado: str  # en_cola | subiendo | listo | error | cancelado
    bytes_hechos: int = 0
    bytes_total: int = 0
    detalle: str | None = None

@dataclass(frozen=True)
class MetadatosArchivo:
    """Datos que se envían junto con el archivo (solo los videos los tienen)."""

    es_video: bool = False
    atributos: list | None = None
    mime_type: str | None = None
    miniatura: Path | None = None


def preparar_medios(ruta: Path) -> MetadatosArchivo:
    """Obtiene atributos, tipo MIME y miniatura si el archivo es un video."""
    if ruta.suffix.lower() not in EXTENSIONES_VIDEO:
        return MetadatosArchivo()

    atributos = None
    duracion_video = 0.0
    dims = obtener_atributos_video(ruta)
    if dims:
        ancho, alto, duracion_video = dims
        atributos = [DocumentAttributeVideo(
            duration=int(duracion_video), w=ancho, h=alto, supports_streaming=True,
        )]
    mime_type = mimetypes.guess_type(ruta.name)[0] or "video/mp4"
    miniatura = generar_miniatura(ruta, duracion_video)
    return MetadatosArchivo(True, atributos, mime_type, miniatura)




async def _esperar_pausa(pausa) -> None:
    """Si la subida está en pausa, espera hasta que se reanude."""
    if pausa is not None:
        await pausa.wait()

def _emitir_evento(ctx: ContextoSubida, evento: EventoArchivo) -> None:
    callback = getattr(ctx, "al_evento_archivo", None)
    if callback is not None:
        callback(evento)


def crear_callback_progreso(ctx: ContextoSubida, task_id):
    """Devuelve la función que actualiza la barra de progreso de un archivo."""
    ultimo_progreso = 0

    def progreso(actual, total):
        nonlocal ultimo_progreso
        if actual - ultimo_progreso > 0:
            ctx.reporte.actualizar_archivo(task_id, actual)
            ultimo_progreso = actual

    return progreso


def simular_subida(ctx: ContextoSubida) -> bool:
    """Modo --dry-run: no sube nada, solo avanza la barra global."""
    # La nota de simulación se emite una sola vez en servicio.ejecutar_servicio.
    ctx.reporte.avanzar_total()
    return True


async def enviar_con_reintentos(ctx: ContextoSubida, opciones: OpcionesSubida, ruta: Path,  # noqa: PLR0913, PLR0917
                                meta: MetadatosArchivo, progreso,
                                estado: EstadoSubida | None = None,
                                al_cambiar_estado=None) -> bool:
    """Sube y envía el archivo reintentando ante FloodWait y errores de red.

    Devuelve True si se envió y False si se agotaron los reintentos o hubo un error inesperado.
    """
    intentos_flood = 0
    intentos_error = 0
    # estado se pasa desde subir_archivo (reutiliza parciales entre sesiones)
    if estado is None:
        estado = EstadoSubida()
    while True:
        await _esperar_pausa(ctx.pausa)
        try:
            handle = await upload_file_paralelo(
                ctx.client, ruta, opciones.chunks_paralelos, progreso, estado,
                al_cambiar_estado=al_cambiar_estado, pausa=getattr(ctx, "pausa", None))
            _fecha = datetime.now().strftime("%d %b %Y")
            _caption = render_plantilla(
                opciones.plantilla, ruta.name, ruta.parent.name, _fecha,
                limite=LIMITE_CAPTION_PREMIUM if opciones.premium else LIMITE_CAPTION_GRATIS)
            _msg = await ctx.client.send_file(
                ctx.destino,
                file=handle,
                caption=_caption,
                attributes=meta.atributos,
                mime_type=meta.mime_type,
                supports_streaming=meta.es_video,
                thumb=str(meta.miniatura) if meta.miniatura else None,
                **({"reply_to": opciones.tema_id} if opciones.tema_id else {}),
            )
            ctx.ultimo_mensaje = getattr(_msg, "id", None)
            return True
        except FloodWaitError as e:
            intentos_flood += 1
            if intentos_flood > MAX_REINTENTOS_FLOOD:
                log.error(t("err_flood_too_many", nombre=ruta.name))
                return False
            log.warning(t("warn_flood_wait", segundos=e.seconds))
            _emitir_evento(ctx, EventoArchivo(str(ruta), "reintento", 0, 0,
                                           detalle=f"FloodWait {e.seconds}s"))
            await asyncio.sleep(e.seconds + 1)
        except (RPCError, ConnectionError, OSError) as e:
            if isinstance(e, FilePartMissingError):
                borrar_parcial(ruta)
                estado = EstadoSubida()  # los fragmentos caducaron en Telegram: se empieza de cero
                log.warning(t("warn_parts_expired", nombre=ruta.name, parte=e.which))
            intentos_error += 1
            if intentos_error > MAX_REINTENTOS_ERROR:
                log.error(t("err_persistent", nombre=ruta.name, error=e))
                return False
            espera = ESPERA_BASE_REINTENTO * intentos_error
            log.warning(t("warn_retry", nombre=ruta.name, error=e,
                          intento=intentos_error, maximo=MAX_REINTENTOS_ERROR, espera=espera))
            _emitir_evento(ctx, EventoArchivo(str(ruta), "reintento", 0, 0,
                                           detalle=f"{e} ({espera}s)"))
            await asyncio.sleep(espera)
        except Exception as e:  # noqa: BLE001 - último recurso: se registra y no aborta la cola
            log.error(t("err_unexpected", nombre=ruta.name, error=e))
            return False


async def finalizar_subida(ctx: ContextoSubida, opciones: OpcionesSubida, ruta: Path):
    """Tras una subida confirmada: avanza la barra, borra el local si se pidió y espera."""
    ctx.reporte.avanzar_total()

    log.info(t("log_done", nombre=ruta.name), extra={"tipo": "ok"})

    if opciones.borrar_local:
        await asyncio.to_thread(ruta.unlink)
        log.info(t("log_deleted_local", nombre=ruta.name), extra={"tipo": "info"})

    if opciones.pausa_max > 0:
        espera = random.uniform(opciones.pausa_min, opciones.pausa_max)  # noqa: S311 - pausa anti-spam, no es criptografía
        log.info(t("log_pause", segundos=espera), extra={"tipo": "pausa"})
        await asyncio.sleep(espera)


async def subir_archivo(ctx: ContextoSubida, opciones: OpcionesSubida, ruta: Path):
    async with ctx.semaforo:
        await _esperar_pausa(ctx.pausa)
        tamano_bytes = await asyncio.to_thread(tamano_archivo, ruta)
        tamano_mb = tamano_bytes / (1024 * 1024)
        log.info(t("log_uploading", nombre=ruta.name, mb=tamano_mb), extra={"tipo": "subiendo"})

        if opciones.dry_run:
            return simular_subida(ctx)

        task_id = ctx.reporte.iniciar_archivo(ruta.name, tamano_bytes)
        meta = preparar_medios(ruta)
        progreso_base = crear_callback_progreso(ctx, task_id)
        clave = str(ruta)
        ultimo_pct = [-1]
        try:
            mtime = int(await asyncio.to_thread(ruta.stat) and await asyncio.to_thread(lambda: ruta.stat().st_mtime))
        except OSError:
            mtime = 0
        parcial = cargar_parcial(ruta, ctx.clave_destino, tamano_bytes, mtime)
        estado = EstadoSubida(
            file_id=parcial["file_id"],
            part_count=parcial["part_count"],
            completadas=set(parcial["completadas"]),
        ) if parcial else EstadoSubida()
        _ult_guardado = [0.0, 0]

        def _guardar_estado(est) -> None:
            ahora = time.monotonic()
            n = len(getattr(est, "completadas", ()) or ())
            if (n - _ult_guardado[1] >= _GUARDAR_CADA_PARTES
                    or ahora - _ult_guardado[0] >= _GUARDAR_CADA_SEG):
                _ult_guardado[0] = ahora
                _ult_guardado[1] = n
                guardar_parcial(ruta, ctx.clave_destino, est, tamano_bytes, mtime)

        def progreso(hechos: int, total: int) -> None:
            progreso_base(hechos, total)
            pct = int(hechos * 100 / total) if total else 0
            if pct != ultimo_pct[0]:
                ultimo_pct[0] = pct
                _emitir_evento(ctx, EventoArchivo(clave, "subiendo", hechos, total))

        _emitir_evento(ctx, EventoArchivo(clave, "subiendo", 0, tamano_bytes))
        try:
            exito = await enviar_con_reintentos(ctx, opciones, ruta, meta, progreso, estado, _guardar_estado)
        except asyncio.CancelledError:
            guardar_parcial(ruta, ctx.clave_destino, estado, tamano_bytes, mtime)
            _emitir_evento(ctx, EventoArchivo(clave, "cancelado", 0, tamano_bytes))
            raise
        finally:
            ctx.reporte.terminar_archivo(task_id)
            if meta.miniatura:
                with contextlib.suppress(OSError):
                    meta.miniatura.unlink(missing_ok=True)

        if not exito:
            guardar_parcial(ruta, ctx.clave_destino, estado, tamano_bytes, mtime)
            _emitir_evento(ctx, EventoArchivo(clave, "error", 0, tamano_bytes))
            return False

        await finalizar_subida(ctx, opciones, ruta)
        borrar_parcial(ruta)
        _emitir_evento(ctx, EventoArchivo(clave, "listo", tamano_bytes, tamano_bytes))
        return True


def crear_cliente(api_id: int, api_hash: str, flood_sleep_threshold: int = 60):
    return TelegramClient(
        SESSION_NAME, api_id, api_hash,
        connection_retries=5,
        retry_delay=1,
        request_retries=5,
        timeout=60,
        flood_sleep_threshold=flood_sleep_threshold,
    )


async def resolver_destino(client, canal):
    """Busca el canal de destino; lanza ErrorDeUso si no existe."""
    try:
        return await client.get_entity(resolver_canal(canal))
    except (ValueError, RPCError) as e:
        raise ErrorDeUso("err_channel_not_found", canal=canal, error=e,
                         pistas=("hint_check_channel", "hint_fix_config")) from e





async def ejecutar_subidas(client, destino, pendientes: list, registro: dict,  # noqa: PLR0913, PLR0917
                           opciones: OpcionesSubida, reporte: ReporteProgreso,
                           *, clave_destino: str = "", al_evento_archivo=None, pausa=None,
                           ya_subidos: int = 0) -> int:
    """Sube todos los pendientes y registra los exitosos. Devuelve cuántos se subieron."""
    semaforo = asyncio.Semaphore(max(1, opciones.archivos_simultaneos))
    lock_registro = asyncio.Lock()
    subidos_ok = 0

    with reporte:
        reporte.iniciar_total(ya_subidos + len(pendientes), ya_subidos)
        ctx = ContextoSubida(
            client, destino, semaforo, reporte,
            al_evento_archivo=al_evento_archivo,
            clave_destino=clave_destino,
            pausa=pausa,
        )

        async def procesar(ruta):
            nonlocal subidos_ok
            # La clave se calcula ANTES de subir: con --borrar-local el
            # archivo ya no existirá después y ruta.stat() fallaría.
            clave = clave_archivo(ruta, clave_destino)
            exito = await subir_archivo(ctx, opciones, ruta)
            if not exito and opciones.dry_run:
                _emitir_evento(ctx, EventoArchivo(str(ruta), "listo"))
            if exito and not opciones.dry_run:
                async with lock_registro:
                    registro[clave] = {"nombre": ruta.name, "ruta_original": str(ruta),
                                       "destino": clave_destino}
                    guardar_registro(registro)
                    from datetime import datetime
                    from .registro import agregar_historial
                    agregar_historial({
                        "archivo": ruta.name,
                        "ruta": str(ruta),
                        "destino": clave_destino,
                        "tema": str(opciones.tema_id or ""),
                        "fecha": datetime.now().isoformat(timespec="seconds"),
                        "mensaje": ctx.ultimo_mensaje,
                        "resultado": "ok",
                    })
                    subidos_ok += 1

        for ruta in pendientes:
            try:
                tam = await asyncio.to_thread(tamano_archivo, ruta)
            except OSError:
                tam = 0
            _emitir_evento(ctx, EventoArchivo(str(ruta), "en_cola", 0, tam))
        await asyncio.gather(*(procesar(ruta) for ruta in pendientes))

    return subidos_ok
