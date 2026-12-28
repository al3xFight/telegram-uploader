"""Nombre del tema que se guarda junto al tema_id."""
import pytest

from telegram_uploader.gui_modelo import nombre_tema_tras_guardar


@pytest.mark.parametrize(("final", "elegido", "nombre", "actual", "esperado"), [
    ("7", "7", "Videos", "", "Videos"),
    ("7", None, None, "Fotos", "Fotos"),
    ("", None, None, "Fotos", ""),
    ("", "", "General", "Fotos", ""),
    ("7", "7", None, "", ""),
])
def test_nombre_tema_tras_guardar(final, elegido, nombre, actual, esperado):
    assert nombre_tema_tras_guardar(final, elegido, nombre, actual) == esperado
