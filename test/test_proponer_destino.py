"""Cuándo proponer el destino recordado de una carpeta."""
from telegram_uploader.gui_modelo import proponer_destino_carpeta
from telegram_uploader.i18n import STRINGS


def test_propone_si_difiere():
    assert proponer_destino_carpeta("-100", "me") == "-100"


def test_no_propone_si_coincide_o_no_hay():
    assert proponer_destino_carpeta("me", "me") == ""
    assert proponer_destino_carpeta("", "me") == ""
    assert proponer_destino_carpeta(None, "me") == ""


def test_compara_sin_mayusculas_ni_espacios():
    assert proponer_destino_carpeta(" @Mi_Nube ", "@mi_nube") == ""


def test_propone_si_no_hay_destino_configurado():
    assert proponer_destino_carpeta("@mi_nube", "") == "@mi_nube"


def test_claves_en_ambos_idiomas():
    for idioma in ("es", "en"):
        for clave in ("gui_carpeta_destino_previo", "gui_carpeta_destino_usar"):
            assert STRINGS[idioma].get(clave), (idioma, clave)
