"""Cuándo se abre sola la sección de destino manual."""
import pytest

from telegram_uploader.gui_modelo import abrir_manual


@pytest.mark.parametrize(("cargados", "visibles", "esperado"), [
    (True, 0, True), (False, 0, False), (True, 3, False), (False, 3, False),
])
def test_abrir_manual(cargados, visibles, esperado):
    assert abrir_manual(cargados, visibles) is esperado
