"""Búsqueda de archivos, orden cronológico y utilidades de video (ffprobe/ffmpeg)."""
import contextlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from .consola import log
from .constantes import EXTENSIONES_POR_TIPO, EXTENSIONES_VIDEO


def tipo_de_archivo(ruta: Path) -> str:
    """«video», «foto», «audio», «documento» u «otro», según la extensión."""
    extension = ruta.suffix.lower()
    for tipo, extensiones in EXTENSIONES_POR_TIPO.items():
        if extension in extensiones:
            return tipo
    return "otro"


def encontrar_archivos(carpeta: Path, solo_videos: bool = False, tipos=None):
    """Archivos de la carpeta. `tipos` (conjunto de tipos) tiene prioridad sobre `solo_videos`."""
    if tipos is None and solo_videos:
        tipos = {"video"}
    for ruta in carpeta.rglob("*"):
        if ruta.is_file():
            if tipos is not None and tipo_de_archivo(ruta) not in tipos:
                continue
            yield ruta


FILENAME_DATE_PATTERN = re.compile(r"(\d{4})-(\d{2})-(\d{2})[_-](\d{2})-(\d{2})-(\d{2})")


FFPROBE_DISPONIBLE = shutil.which("ffprobe") is not None


FFMPEG_DISPONIBLE = shutil.which("ffmpeg") is not None


def _get_video_creation_time(ruta: Path):
    if not FFPROBE_DISPONIBLE:
        return None
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format_tags=creation_time",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(ruta),
    ]
    try:
        result = subprocess.run(  # noqa: S603 - lista fija, sin shell
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15, check=False,
    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        value = result.stdout.strip()
        if not value:
            return None
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (subprocess.SubprocessError, OSError, ValueError):
        return None


def obtener_timestamp_orden(ruta: Path) -> float:
    if ruta.suffix.lower() in EXTENSIONES_VIDEO:
        ts = _get_video_creation_time(ruta)
        if ts is not None:
            return ts

    match = FILENAME_DATE_PATTERN.search(ruta.name)
    if match:
        year, month, day, hour, minute, second = map(int, match.groups())
        try:
            return datetime(year, month, day, hour, minute, second).timestamp()
        except ValueError:
            pass

    return ruta.stat().st_mtime


def obtener_atributos_video(ruta: Path):
    if not FFPROBE_DISPONIBLE:
        return None
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration",
        "-of", "json",
        str(ruta),
    ]
    try:
        result = subprocess.run(  # noqa: S603 - lista fija, sin shell
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15, check=False,
    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = json.loads(result.stdout)
        stream = (data.get("streams") or [{}])[0]
        width = int(stream.get("width", 0) or 0)
        height = int(stream.get("height", 0) or 0)
        duration = float((data.get("format") or {}).get("duration", 0) or 0)
        if width and height:
            return width, height, duration
    except (subprocess.SubprocessError, OSError, ValueError) as e:
        log.debug("ffprobe no pudo leer %s: %s", ruta.name, e)
    return None


def generar_miniatura(ruta: Path, duracion: float = 0.0):
    if not FFMPEG_DISPONIBLE:
        return None

    momento = min(1.0, duracion / 2) if duracion > 0 else 0.5
    fd, destino_str = tempfile.mkstemp(suffix=".jpg", prefix="thumb_")
    os.close(fd)
    destino = Path(destino_str)

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(momento),
        "-i", str(ruta),
        "-frames:v", "1",
        "-vf", "scale=320:-2",
        "-q:v", "4",
        str(destino),
    ]
    try:
        result = subprocess.run(  # noqa: S603 - lista fija, sin shell
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20, check=False,
    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode == 0 and destino.exists() and destino.stat().st_size > 0:
            return destino
    except (subprocess.SubprocessError, OSError) as e:
        log.debug("ffmpeg no pudo generar miniatura de %s: %s", ruta.name, e)

    with contextlib.suppress(OSError):
        destino.unlink(missing_ok=True)
    return None

CRITERIOS_ORDEN = ("fecha", "nombre", "tamano", "tipo")
_ORDEN_TIPO = {"video": 0, "foto": 1, "audio": 2, "documento": 3, "otro": 4}


def clave_natural(nombre: str) -> list:
    """Clave para ordenar «video2» antes que «video10» (orden natural)."""
    partes = re.split(r"(\d+)", str(nombre).lower())
    return [(0, int(p)) if p.isdigit() else (1, p) for p in partes if p != ""]


def _tamano(ruta: Path) -> int:
    try:
        return ruta.stat().st_size
    except OSError:
        return 0


def ordenar_archivos(rutas, criterio: str = "fecha", descendente: bool = False) -> list:
    """Ordena rutas según `criterio` («fecha», «nombre», «tamano» o «tipo»).

    `tipo` ordena por tipo fijo (video, foto, audio, documento, otro) y, dentro
    de cada tipo, por nombre natural. El orden es estable.
    """
    criterio = str(criterio or "fecha").lower()
    if criterio not in CRITERIOS_ORDEN:
        criterio = "fecha"
    if criterio == "fecha":
        clave = obtener_timestamp_orden
    elif criterio == "nombre":
        clave = lambda r: clave_natural(r.name)  # noqa: E731
    elif criterio == "tamano":
        clave = _tamano
    else:  # tipo
        clave = lambda r: (_ORDEN_TIPO.get(tipo_de_archivo(r), 4), clave_natural(r.name))  # noqa: E731
    return sorted(rutas, key=clave, reverse=bool(descendente))


def aplicar_limite(rutas, limite) -> list:
    """Devuelve las primeras `limite` rutas; sin límite (None o <= 0), todas."""
    lista = list(rutas)
    if limite is None:
        return lista
    try:
        n = int(limite)
    except (TypeError, ValueError):
        return lista
    if n <= 0:
        return lista
    return lista[:n]
def _hashtag_carpeta(carpeta) -> str:
    """Hashtag limpio a partir del nombre de la carpeta (sin espacios ni símbolos); vacío si no queda nada."""
    import unicodedata
    texto = str(carpeta or "").strip()
    if not texto:
        return ""
    normal = unicodedata.normalize("NFKD", texto)
    normal = "".join(ch for ch in normal if not unicodedata.combining(ch))
    limpio = "".join(ch for ch in normal if ch.isalnum() or ch == "_")
    if not limpio:
        return ""
    return "#" + limpio


def render_plantilla(plantilla, nombre, carpeta, fecha, limite: int = 1024) -> str:
    """Sustituye {nombre}, {carpeta}, {fecha} y #{carpeta} en la plantilla.

    Vacía o sin contenido -> cadena vacía (sin descripción). Respeta `limite` (1024 por defecto).
    """
    texto = str(plantilla or "")
    if not texto.strip():
        return ""
    tag = _hashtag_carpeta(carpeta)
    texto = texto.replace("#{carpeta}", tag)
    reemplazos = {
        "{nombre}": str(nombre or ""),
        "{carpeta}": str(carpeta or ""),
        "{fecha}": str(fecha or ""),
    }
    for clave, valor in reemplazos.items():
        texto = texto.replace(clave, valor)
    texto = texto.strip()
    if not texto:
        return ""
    if limite and len(texto) > limite:
        texto = texto[: max(0, limite - 1)] + "…"
    return texto

LIMITE_GRATIS = 2 * 1024 ** 3
LIMITE_PREMIUM = 4 * 1024 ** 3


def clasificar_archivos(rutas, limite_bytes) -> dict:
    """Clasifica rutas en ok/vacios/sin_permiso/grandes según tamaño y lectura."""
    res = {"ok": [], "vacios": [], "sin_permiso": [], "grandes": []}
    for r in rutas:
        ruta = Path(r)
        try:
            tam = ruta.stat().st_size
        except OSError:
            res["sin_permiso"].append(ruta)
            continue
        if tam == 0:
            res["vacios"].append(ruta)
        elif not os.access(ruta, os.R_OK):
            res["sin_permiso"].append(ruta)
        elif limite_bytes and tam > limite_bytes:
            res["grandes"].append(ruta)
        else:
            res["ok"].append(ruta)
    return res
