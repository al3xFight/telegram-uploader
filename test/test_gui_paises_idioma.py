"""Nombres de países según el idioma de la interfaz."""
from telegram_uploader.gui_modelo import PAISES_TELEFONO, nombre_pais, obtener_paises_telegram


def test_nombre_pais_por_idioma():
    assert nombre_pais("ES", "es") == "España"
    assert nombre_pais("ES", "en") == "Spain"
    assert nombre_pais("VE", "en") == "Venezuela"
    assert nombre_pais("DE", "en") == "Germany"


def test_lista_en_ingles_mantiene_regiones_y_prefijos():
    en = obtener_paises_telegram("en")
    assert [(i, p) for _e, i, p in en] == [(i, p) for _e, i, p in PAISES_TELEFONO]
    assert any(etq.endswith("Spain") for etq, _i, _p in en)
    assert all("," not in etq for etq, _i, _p in en)


def test_sin_vaticano():
    assert all(iso != "VA" for _e, iso, _p in PAISES_TELEFONO)
