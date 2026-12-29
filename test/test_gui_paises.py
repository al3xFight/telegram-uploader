"""Lista fija de países del selector de teléfono."""
from telegram_uploader.gui_modelo import (
    PAISES_TELEFONO,
    buscar_pais_por_prefijo,
    detectar_prefijo_telefono,
)


def test_hay_una_lista_amplia():
    assert len(PAISES_TELEFONO) >= 40


def test_nombres_simples_y_en_espanol():
    etiquetas = [etq for etq, _iso, _pref in PAISES_TELEFONO]
    assert all("," not in etq for etq in etiquetas)
    assert any(etq.endswith("Venezuela") for etq in etiquetas)
    assert any(etq.endswith("España") for etq in etiquetas)
    assert any(etq.endswith("Brasil") for etq in etiquetas)


def test_pares_region_prefijo_unicos():
    pares = [(iso, pref) for _etq, iso, pref in PAISES_TELEFONO]
    assert len(pares) == len(set(pares))


def test_prefijo_58_es_venezuela_y_1_es_estados_unidos():
    assert buscar_pais_por_prefijo("+58")[1] == "VE"
    assert buscar_pais_por_prefijo("+1")[1] == "US"


def test_numero_con_prefijo_se_separa():
    assert detectar_prefijo_telefono("+573001234567", "+58") == ("+57", "3001234567")
