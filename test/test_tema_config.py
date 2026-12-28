"""tema_id en la configuración, en las opciones de subida y en la clave del registro."""
from types import SimpleNamespace

import pytest

from telegram_uploader.constantes import CONFIG_DEFAULTS
from telegram_uploader.servicio import clave_destino_de, resolver_ajustes, tema_desde_config


@pytest.mark.parametrize(("valor", "canal", "esperado"), [
    ("7", "-100", 7), (7, "-100", 7), (" 7 ", "-100", 7),
    ("", "-100", None), (None, "-100", None), ("abc", "-100", None),
    ("0", "-100", None), ("-3", "-100", None), ("7", "me", None), ("7", " ME ", None),
])
def test_tema_desde_config(valor, canal, esperado):
    assert tema_desde_config(valor, canal) == esperado


def test_clave_destino_con_y_sin_tema():
    assert clave_destino_de("-100", 7) == "-100#7"
    assert clave_destino_de("-100", None) == "-100"
    assert clave_destino_de(" @Mi_Nube ", "") == "@mi_nube"
    assert clave_destino_de("ME", 7) == "me"


def test_tema_id_existe_en_los_valores_por_defecto():
    assert CONFIG_DEFAULTS["tema_id"] == ""


def test_resolver_ajustes_pasa_el_tema():
    args = SimpleNamespace(chunks_paralelos=None, pausa_min=None, pausa_max=None,
                           borrar_local=False, dry_run=False, paralelo=1)
    config = {"api_id": "1", "api_hash": "h", "canal": "-100", "chunks_paralelos": 8,
              "pausa_min": 3.0, "pausa_max": 6.0, "tema_id": "7"}
    assert resolver_ajustes(args, config)[3].tema_id == 7
    config["tema_id"] = ""
    assert resolver_ajustes(args, config)[3].tema_id is None
