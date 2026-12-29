"""El teléfono de la cuenta se muestra tapado salvo que se pida verlo."""
from telegram_uploader.gui_modelo import enmascarar_telefono


def test_enmascara_los_digitos_del_numero():
    assert enmascarar_telefono("+584121234567") == "+58 **********"


def test_conserva_el_prefijo():
    assert enmascarar_telefono("+573001234567").startswith("+57 ")


def test_vacio():
    assert enmascarar_telefono("") == ""
    assert enmascarar_telefono(None) == ""


def test_no_deja_digitos_del_numero():
    assert not any(c.isdigit() for c in enmascarar_telefono("+584121234567").split(" ", 1)[1])
