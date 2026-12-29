"""Estado parcial de subidas por partes, para reanudar entre sesiones."""
import json
import os
import threading
from pathlib import Path

from . import constantes

_LOCK = threading.Lock()


def _leer() -> dict:
    ruta_json = constantes.PARCIALES_SUBIDA
    if not os.path.exists(ruta_json):
        return {}
    try:
        with open(ruta_json, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _escribir(datos: dict) -> None:
    ruta_json = constantes.PARCIALES_SUBIDA
    tmp = f"{ruta_json}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
    os.replace(tmp, ruta_json)


def _clave(ruta: Path) -> str:
    return str(Path(ruta).resolve())


def cargar_parcial(ruta: Path, destino: str, tamano: int, mtime: int):
    with _LOCK:
        datos = _leer()
    entrada = datos.get(_clave(ruta))
    if not isinstance(entrada, dict):
        return None
    if (entrada.get("destino") != destino
            or entrada.get("tamano") != tamano
            or entrada.get("mtime") != mtime):
        return None
    file_id = entrada.get("file_id")
    part_count = entrada.get("part_count")
    completadas = entrada.get("completadas")
    if not isinstance(file_id, int) or not isinstance(part_count, int) or not completadas:
        return None
    return {"file_id": file_id, "part_count": part_count,
            "completadas": {int(i) for i in completadas}}


def guardar_parcial(ruta: Path, destino: str, estado, tamano: int, mtime: int) -> None:
    file_id = getattr(estado, "file_id", None)
    part_count = getattr(estado, "part_count", 0)
    completadas = set(getattr(estado, "completadas", set()) or set())
    if file_id is None or not completadas:
        return
    with _LOCK:
        datos = _leer()
        datos[_clave(ruta)] = {
            "destino": destino, "tamano": tamano, "mtime": mtime,
            "file_id": file_id, "part_count": part_count,
            "completadas": sorted(int(i) for i in completadas),
        }
        _escribir(datos)


def borrar_parcial(ruta: Path) -> None:
    with _LOCK:
        datos = _leer()
        if _clave(ruta) in datos:
            datos.pop(_clave(ruta), None)
            _escribir(datos)


def _dentro(ruta: Path, base: Path) -> bool:
    try:
        return ruta.is_relative_to(base)
    except (OSError, ValueError):
        return False


def limpiar_parciales_de_carpeta(carpeta) -> int:
    base = Path(carpeta).expanduser().resolve()
    with _LOCK:
        datos = _leer()
        borrar = [k for k in datos if _dentro(Path(k), base)]
        for k in borrar:
            datos.pop(k, None)
        if borrar:
            _escribir(datos)
    return len(borrar)
