"""Migra destinos_carpeta a listas de varios destinos por carpeta usando subidos.json.

Uso: python herramientas/migrar_destinos_carpeta.py
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from telegram_uploader.constantes import CONFIG_PATH, REGISTRO_SUBIDOS, migrar_datos  # noqa: E402
from telegram_uploader.gui_modelo import clave_carpeta  # noqa: E402
from telegram_uploader.registro import normalizar_destino  # noqa: E402


def _leer_json(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def main() -> int:  # noqa: C901, PLR0912, PLR0915
    migrar_datos()
    config = _leer_json(CONFIG_PATH, {})
    registro = _leer_json(REGISTRO_SUBIDOS, {})
    if not config:
        print("No se pudo leer config.json")
        return 1
    actual = config.get("destinos_carpeta") or {}
    # 1) normalizar lo existente a listas
    por_carpeta: dict[str, list[str]] = {}
    for carpeta, valor in actual.items():
        clave = clave_carpeta(carpeta)
        if not clave:
            continue
        if isinstance(valor, str):
            lista = [valor] if valor.strip() else []
        elif isinstance(valor, (list, tuple)):
            lista = [str(x).strip() for x in valor if str(x or "").strip()]
        else:
            lista = []
        por_carpeta[clave] = lista
    # 2) añadir destinos vistos en subidos.json
    nuevos = 0
    for datos in (registro or {}).values():
        if not isinstance(datos, dict):
            continue
        ruta_orig = datos.get("ruta_original") or ""
        destino = str(datos.get("destino") or "").strip()
        if not ruta_orig or not destino:
            continue
        carpeta = os.path.dirname(str(ruta_orig))
        clave = clave_carpeta(carpeta)
        if not clave:
            continue
        lista = por_carpeta.setdefault(clave, [])
        if destino not in lista:
            lista.append(destino)
            nuevos += 1
    # 3) deduplicar manteniendo orden (más reciente al final)
    for clave, lista in list(por_carpeta.items()):
        vistos = set()
        limpia = []
        for d in lista:
            nd = normalizar_destino(d)
            if nd and nd not in vistos:
                vistos.add(nd)
                limpia.append(d)
        por_carpeta[clave] = limpia
    # 4) guardar con respaldo
    respaldo = f"{CONFIG_PATH}.bak_{time.strftime('%Y%m%d_%H%M%S')}"
    try:
        shutil.copy2(CONFIG_PATH, respaldo)
    except OSError:
        respaldo = ""
    config["destinos_carpeta"] = por_carpeta
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    print(f"destinos_carpeta migrado: {len(por_carpeta)} carpetas, {nuevos} destinos nuevos")
    if respaldo:
        print(f"respaldo: {respaldo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
