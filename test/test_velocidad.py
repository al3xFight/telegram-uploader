"""Velocidad de subida: el deslizador solo admite 1 a 8."""
from telegram_uploader.gui_modelo import acotar_velocidad


def test_acota_a_1_8():
    assert acotar_velocidad(0) == 1
    assert acotar_velocidad(4) == 4
    assert acotar_velocidad(16) == 8


def test_valores_raros():
    assert acotar_velocidad("5") == 5
    assert acotar_velocidad("x") == 8
    assert acotar_velocidad(None) == 8
    assert acotar_velocidad(3.7) == 4