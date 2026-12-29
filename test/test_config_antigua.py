"""Una configuración antigua con claves de opciones retiradas sigue cargando."""
import json

from telegram_uploader import config as modulo_config
from telegram_uploader.constantes import CONFIG_DEFAULTS


CLAVES_RETIRADAS = (
    "albumes", "programar", "hora", "alTerminar",
    "despertar", "espera", "bateria", "resumenFin",
)


def _escribir_config_antigua(ruta) -> dict:
    datos = dict(CONFIG_DEFAULTS, api_id=123, api_hash="hash", canal="@falso")
    for clave in CLAVES_RETIRADAS:
        datos[clave] = "valor_viejo"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return datos


def test_config_antigua_carga_sin_error(tmp_path, monkeypatch):
    ruta = tmp_path / "config.json"
    _escribir_config_antigua(ruta)
    monkeypatch.setattr(modulo_config, "CONFIG_PATH", ruta)
    cargada = modulo_config.cargar_config()
    assert cargada["api_id"] == 123
    assert cargada["canal"] == "@falso"


def test_config_antigua_no_conserva_claves_retiradas(tmp_path, monkeypatch):
    ruta = tmp_path / "config.json"
    _escribir_config_antigua(ruta)
    monkeypatch.setattr(modulo_config, "CONFIG_PATH", ruta)
    cargada = modulo_config.cargar_config()
    for clave in CLAVES_RETIRADAS:
        assert clave not in cargada, f"{clave} no debería sobrevivir al cargar"


def test_guardar_config_no_reescribe_claves_retiradas(tmp_path, monkeypatch):
    ruta = tmp_path / "config.json"
    _escribir_config_antigua(ruta)
    monkeypatch.setattr(modulo_config, "CONFIG_PATH", ruta)
    cargada = modulo_config.cargar_config()
    modulo_config.guardar_config(cargada)
    guardado = json.loads(ruta.read_text(encoding="utf-8"))
    for clave in CLAVES_RETIRADAS:
        assert clave not in guardado, f"{clave} no debería guardarse"
