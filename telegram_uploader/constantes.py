"""Constantes y valores por defecto. No depende de ningún otro módulo del paquete."""
import sys
from pathlib import Path

VERSION = "1.6.1"

# Carpeta del proyecto (la que contiene subir_a_telegram.py), no la del paquete.
# Ahí se guardan config.json, la sesión de Telegram y el registro de subidos.


def calcular_directorio_base() -> Path:
    """Carpeta donde viven los datos del usuario (config, sesión y registro).

    En desarrollo es la carpeta del proyecto. Cuando el programa está empaquetado
    como ejecutable es la carpeta del .exe, para que los datos queden junto a él
    y no en una carpeta temporal.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


# Carpeta del proyecto (la que contiene subir_a_telegram.py), no la del paquete.
# Ahí se guardan config.json, la sesión de Telegram y el registro de subidos.
DIRECTORIO_BASE = calcular_directorio_base()
DATOS = DIRECTORIO_BASE / "datos"
CONFIG_PATH = DIRECTORIO_BASE / "config.json"
SESSION_NAME = str(DIRECTORIO_BASE / "sesion_telegram")


def sesion_existe() -> bool:
    """Indica si hay una sesión de Telegram guardada en disco."""
    return Path(SESSION_NAME + ".session").exists()
REGISTRO_SUBIDOS = str(DATOS / "subidos.json")
PARCIALES_SUBIDA = str(DATOS / "parciales.json")
HISTORIAL_SUBIDA = str(DATOS / "historial.json")
MAX_HISTORIAL = 1000

EXTENSIONES_VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".3gp"}
TIPOS_ARCHIVO = ("video", "foto", "audio", "documento")
EXTENSIONES_POR_TIPO = {
    "video": EXTENSIONES_VIDEO,
    "foto": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".tif", ".tiff"},
    "audio": {".mp3", ".m4a", ".wav", ".flac", ".ogg", ".opus", ".aac", ".wma"},
    "documento": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".odt",
                  ".ods", ".csv", ".zip", ".rar", ".7z", ".epub"},
}
MAX_REINTENTOS_ERROR = 3
MAX_REINTENTOS_FLOOD = 5
UMBRAL_ARCHIVO_GRANDE = 10 * 1024 * 1024
TAMANO_PARTE = 512 * 1024
ESPERA_BASE_REINTENTO = 5
LIMITE_CAPTION_GRATIS = 1024
LIMITE_CAPTION_PREMIUM = 4096

CONFIG_DEFAULTS = {
    "idioma": "",
    "api_id": "",
    "api_hash": "",
    "canal": "",
    "canal_nombre": "",
    "destinos_carpeta": {},
    "destinos_recientes": [],
    "tema_id": "",
    "tema_nombre": "",
    "chunks_paralelos": 8,
    "pausa_min": 3.0,
    "pausa_max": 6.0,
    "tipos_activos": [],
"dry_run": False,
"borrar_tras_subir": False,
    # --- Fase 1 (mejoras de Configuración) ---
    "plantilla": "",
}

def migrar_datos() -> list[Path]:
    """Mueve los datos antiguos de la raíz a la carpeta datos/ (una vez).

    No pisa un archivo que ya esté en datos/. Devuelve los archivos que no se
    pudieron mover, para que quien la llama avise a la persona.
    """
    import shutil
    fallidos: list[Path] = []
    if not DIRECTORIO_BASE.exists():
        return fallidos
    try:
        DATOS.mkdir(parents=True, exist_ok=True)
    except OSError:
        return [DATOS]
    movimientos = [
        (DIRECTORIO_BASE / "subidos.json", DATOS / "subidos.json"),
        (DIRECTORIO_BASE / "parciales.json", DATOS / "parciales.json"),
        (DIRECTORIO_BASE / "cache" / "destinos.json",
         DATOS / "cache" / "destinos.json"),
    ]
    for origen, destino in movimientos:
        if origen.exists() and not destino.exists():
            try:
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(origen), str(destino))
            except OSError:
                fallidos.append(origen)
    return fallidos
