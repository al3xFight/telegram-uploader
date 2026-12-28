"""Largo válido del número de teléfono según el país."""
from telegram_uploader.gui_modelo import digitos_nacionales, longitud_telefono_valida


def test_venezuela_exige_10_digitos():
    assert longitud_telefono_valida("VE", "4121234567")
    assert longitud_telefono_valida("VE", "412 123 4567")
    assert longitud_telefono_valida("VE", "0412-123-4567")
    assert not longitud_telefono_valida("VE", "412123")
    assert not longitud_telefono_valida("VE", "41212345678")


def test_otros_paises():
    assert longitud_telefono_valida("ES", "612345678")
    assert not longitud_telefono_valida("ES", "6123456")
    assert longitud_telefono_valida("US", "5551234567")
    assert not longitud_telefono_valida("US", "555123456")


def test_pais_desconocido_usa_rango_general():
    assert longitud_telefono_valida("ZZ", "1234567")
    assert not longitud_telefono_valida("ZZ", "123456")
    assert not longitud_telefono_valida("", "")


def test_digitos_nacionales_quita_ceros_iniciales():
    assert digitos_nacionales("0412 123 4567") == "4121234567"
    assert digitos_nacionales(None) == ""
