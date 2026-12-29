"""Registro de archivos ya subidos (evita duplicados) y su clave de identificación."""
import hashlib
import json
import os
from pathlib import Path

from .consola import log
from .constantes import REGISTRO_SUBIDOS


def cargar_registro():
    if os.path.exists(REGISTRO_SUBIDOS):
        try:
            with open(REGISTRO_SUBIDOS, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            log.warning("⚠️  %s corrupto / corrupted, empezando registro nuevo / starting a new log.", REGISTRO_SUBIDOS)
            return {}
    return {}


def guardar_registro(registro):
    tmp = f"{REGISTRO_SUBIDOS}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(registro, f, indent=2, ensure_ascii=False)
    os.replace(tmp, REGISTRO_SUBIDOS)


def normalizar_destino(destino) -> str:
    """Destino en forma comparable: sin espacios y en minúsculas ("me", "@usuario" o ID)."""
    return str(destino or "").strip().lower()


def clave_archivo(ruta: Path, destino="") -> str:
    """Clave del archivo. Con destino, subir al mismo archivo a otro destino no cuenta como duplicado.

    Sin destino devuelve la clave de los registros antiguos.
    """
    stat = ruta.stat()
    base = f"{ruta.name}-{stat.st_size}-{int(stat.st_mtime)}"
    destino = normalizar_destino(destino)
    if destino:
        base = f"{base}|{destino}"
    return hashlib.sha256(base.encode()).hexdigest()


def ya_subido(registro: dict, ruta: Path, destino="") -> bool:
    """Indica si el archivo ya se subió a ese destino.

    Los registros antiguos no guardan destino: cuentan como subidos para cualquier
    destino excepto "me" (Mensajes guardados), que admite copias.
    """
    if clave_archivo(ruta, destino) in registro:
        return True
    destino = normalizar_destino(destino)
    return bool(destino) and destino != "me" and clave_archivo(ruta) in registro

def borrar_por_carpeta_y_destino(registro: dict, carpeta, destino="") -> tuple[dict, int]:
    """Devuelve (registro nuevo, cuántas entradas se borraron).

    Borra las entradas cuya `ruta_original` esté dentro de `carpeta` (resuelta)
    y cuyo destino coincida con `destino` normalizado. Si una entrada no tiene
    `destino` (registro antiguo), se considera del destino vacío y solo se borra
    cuando `destino` es vacío.
    """
    base = Path(carpeta).expanduser().resolve()
    objetivo = normalizar_destino(destino)
    nuevo = {}
    borradas = 0
    for clave, datos in registro.items():
        ruta = datos.get("ruta_original") if isinstance(datos, dict) else None
        destino_entrada = normalizar_destino(datos.get("destino")) if isinstance(datos, dict) else ""
        dentro = False
        if ruta:
            try:
                dentro = Path(ruta).expanduser().resolve().is_relative_to(base)
            except (OSError, ValueError):
                dentro = False
        if dentro and destino_entrada == objetivo:
            borradas += 1
            continue
        nuevo[clave] = datos
    return nuevo, borradas

def _firma_archivo(ruta: Path) -> tuple[str, int, int] | None:
    """(nombre, tamaño, mtime) del archivo, o None si no se puede leer."""
    try:
        stat = ruta.stat()
    except OSError:
        return None
    return ruta.name, stat.st_size, int(stat.st_mtime)


def _dentro_de(ruta, base: Path) -> bool:
    if not ruta:
        return False
    try:
        return Path(ruta).expanduser().resolve().is_relative_to(base)
    except (OSError, ValueError):
        return False


def _firma_coincide(ruta, firmas: set) -> bool:
    if not ruta:
        return False
    try:
        return _firma_archivo(Path(ruta)) in firmas
    except (OSError, ValueError):
        return False


def _se_borra(datos, base: Path, objetivo: str, firmas: set) -> bool:
    if not isinstance(datos, dict):
        return False
    if normalizar_destino(datos.get("destino")) != objetivo:
        return False
    ruta = datos.get("ruta_original")
    return _dentro_de(ruta, base) or _firma_coincide(ruta, firmas)


def borrar_para_carpeta(registro: dict, carpeta, destino="") -> tuple[dict, int]:
    """Como `borrar_por_carpeta_y_destino`, pero también borra las entradas del
    mismo destino cuyo archivo (nombre, tamaño y mtime) coincida con alguno de
    la carpeta actual, aunque su `ruta_original` esté en otra carpeta.

    Así, si un archivo se movió o copió de carpeta, «Olvidar» en la carpeta
    nueva borra también la entrada antigua. No borra archivos de otras
    carpetas con el mismo nombre si el tamaño o el mtime no coinciden.
    """
    base = Path(carpeta).expanduser().resolve()
    objetivo = normalizar_destino(destino)
    firmas = set()
    if base.is_dir():
        for ruta in base.rglob("*"):
            if ruta.is_file():
                firma = _firma_archivo(ruta)
                if firma:
                    firmas.add(firma)
    nuevo = {}
    borradas = 0
    for clave, datos in registro.items():
        if _se_borra(datos, base, objetivo, firmas):
            borradas += 1
        else:
            nuevo[clave] = datos
    return nuevo, borradas

def cargar_historial() -> list:
    """Lee historial.json (lista de entradas). Devuelve [] si no existe o está roto."""
    import json
    from .constantes import HISTORIAL_SUBIDA
    try:
        with open(HISTORIAL_SUBIDA, encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        return []
    return datos if isinstance(datos, list) else []


def guardar_historial(entradas: list) -> None:
    """Guarda la lista de historial de forma atómica."""
    import json
    from pathlib import Path
    from .constantes import HISTORIAL_SUBIDA
    ruta = Path(HISTORIAL_SUBIDA)
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(list(entradas), f, ensure_ascii=False, indent=2)
        tmp.replace(ruta)
    except OSError:
        return


def agregar_historial(entrada: dict) -> None:
    """Añade una entrada al final del historial y conserva solo las últimas MAX_HISTORIAL."""
    from .constantes import MAX_HISTORIAL
    entradas = cargar_historial()
    entradas.append(entrada)
    if len(entradas) > MAX_HISTORIAL:
        entradas = entradas[-MAX_HISTORIAL:]
    guardar_historial(entradas)


def enlace_historial(destino, tema, mensaje) -> str:
    """Enlace https://t.me/c/<id>/<tema>/<mensaje> para canales/grupos privados; '' si no aplica."""
    d = str(destino or "").strip()
    if not d.startswith("-100") or not mensaje:
        return ""
    ident = d[4:]
    try:
        msg = int(mensaje)
    except (TypeError, ValueError):
        return ""
    tema_s = str(tema or "").strip()
    if tema_s:
        return f"https://t.me/c/{ident}/{tema_s}/{msg}"
    return f"https://t.me/c/{ident}/{msg}"
