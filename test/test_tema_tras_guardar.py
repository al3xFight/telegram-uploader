"""Qué tema_id se guarda al pulsar Continuar."""
import pytest

from telegram_uploader.gui_modelo import tema_tras_guardar


@pytest.mark.parametrize(("anterior", "nuevo", "actual", "elegido", "esperado"), [
    ("-100", "-100", "7", None, "7"),
    ("-100", "-200", "7", None, ""),
    ("-100", "-200", "7", "9", "9"),
    ("-100", "-100", "7", "", ""),
    ("-100", "-100", "7", 5, "5"),
    ("-100", "me", "7", "9", ""),
    ("", "-100", "", None, ""),
])
def test_tema_tras_guardar(anterior, nuevo, actual, elegido, esperado):
    assert tema_tras_guardar(anterior, nuevo, actual, elegido) == esperado
