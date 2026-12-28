"""Formato de api_id y api_hash, revisado campo por campo."""
from telegram_uploader.gui_modelo import api_hash_formato_valido, api_id_valido
from telegram_uploader.i18n import STRINGS

HASH_OK = "d41d8cd98f00b204e9800998ecf8427e"


def test_hash_con_32_hexadecimales_es_valido():
    assert api_hash_formato_valido(HASH_OK)
    assert api_hash_formato_valido(HASH_OK.upper())
    assert api_hash_formato_valido(f"  {HASH_OK}  ")


def test_hash_con_formato_incorrecto():
    assert not api_hash_formato_valido(HASH_OK[:-1])
    assert not api_hash_formato_valido(HASH_OK + "0")
    assert not api_hash_formato_valido("z" * 32)
    assert not api_hash_formato_valido("")
    assert not api_hash_formato_valido(None)


def test_api_id_entero_positivo():
    assert api_id_valido("12345678")
    assert not api_id_valido("abc")
    assert not api_id_valido("0")
    assert not api_id_valido("-5")
    assert not api_id_valido("")


def test_claves_de_mensaje_en_ambos_idiomas():
    for clave in ("gui_wizard_api_id_invalid", "gui_wizard_api_hash_formato"):
        assert clave in STRINGS["es"], clave
        assert clave in STRINGS["en"], clave
