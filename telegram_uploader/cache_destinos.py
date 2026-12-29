"""Caché en disco de la lista de destinos, para mostrarla al instante al abrir el paso.

Solo guarda id, título, tipo y marcas de cada canal o grupo. Nunca credenciales ni datos de sesión.
La cuenta se identifica con una huella del api_id, no con el api_id en claro.
"""
import hashlib
import json
import os
from dataclasses import asdict, fields
from pathlib import Path

from .consola import log
from .constantes import DIRECTORIO_BASE
from .servicio import Destino

VERSION_CACHE = 1
CARPETA_CACHE = Path(DIRECTORIO_BASE) / "datos" / "cache"
ARCHIVO_DESTINOS = CARPETA_CACHE / "destinos.json"
_CAMPOS = {f.name for f in fields(Destino)}
_OBLIGATORIOS = {"id", "titulo", "tipo"}


def huella_cuenta(api_id) -> str:
    """Identificador corto de la cuenta; evita mostrar la lista de otra cuenta."""
    return hashlib.sha256(f"destinos:{api_id}".encode()).hexdigest()[:16]


def _destino_desde(fila):
    if not isinstance(fila, dict) or not _OBLIGATORIOS <= fila.keys():
        return None
    datos = {k: v for k, v in fila.items() if k in _CAMPOS}
    if datos.get("foto") and not Path(datos["foto"]).exists():
        datos["foto"] = None
    try:
        return Destino(**datos)
    except TypeError:
        return None


def cargar_destinos_cache(api_id, ruta=ARCHIVO_DESTINOS) -> list:
    """Destinos guardados para esa cuenta; lista vacía si no hay caché válida."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(datos, dict) or datos.get("version") != VERSION_CACHE:
        return []
    if datos.get("cuenta") != huella_cuenta(api_id):
        return []
    filas = datos.get("destinos")
    if not isinstance(filas, list):
        return []
    return [d for d in map(_destino_desde, filas) if d is not None]


def guardar_destinos_cache(api_id, destinos, ruta=ARCHIVO_DESTINOS) -> bool:
    """Guarda la lista de forma atómica. Devuelve False si no se pudo escribir."""
    ruta = Path(ruta)
    datos = {"version": VERSION_CACHE, "cuenta": huella_cuenta(api_id),
             "destinos": [asdict(d) for d in destinos]}
    tmp = ruta.with_suffix(".json.tmp")
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, ruta)
    except OSError as exc:
        log.debug("No se pudo guardar la caché de destinos: %s", exc)
        return False
    return True
