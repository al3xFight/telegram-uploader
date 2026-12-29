"""Banderas incluidas en el proyecto para el selector de país."""
from telegram_uploader.gui_modelo import PAISES_TELEFONO, ruta_bandera


def test_cada_pais_tiene_su_bandera():
    for _etq, iso, _pref in PAISES_TELEFONO:
        ruta = ruta_bandera(iso)
        assert ruta is not None, iso
        assert ruta.is_file() and ruta.suffix == ".svg"


def test_region_desconocida_no_tiene_bandera():
    assert ruta_bandera("ZZ") is None
    assert ruta_bandera("") is None
