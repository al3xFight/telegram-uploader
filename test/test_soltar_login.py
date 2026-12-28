"""Cuándo hay que soltar el inicio de sesión a medias."""
from pathlib import Path

from telegram_uploader.gui_modelo import (
    PASO_API,
    PASO_BIENVENIDA,
    PASO_DESTINO,
    PASO_LOGIN,
    debe_soltar_login,
)


def test_suelta_al_retroceder_desde_el_login():
    assert debe_soltar_login(PASO_LOGIN, PASO_API) is True
    assert debe_soltar_login(PASO_LOGIN, PASO_BIENVENIDA) is True


def test_no_suelta_en_otros_casos():
    assert debe_soltar_login(PASO_LOGIN, PASO_DESTINO) is False
    assert debe_soltar_login(PASO_LOGIN, PASO_LOGIN) is False
    assert debe_soltar_login(PASO_API, PASO_BIENVENIDA) is False
    assert debe_soltar_login(PASO_DESTINO, PASO_LOGIN) is False


def test_la_pantalla_publica_y_usa_soltar_login():
    codigo = Path("telegram_uploader/gui.py").read_text(encoding="utf-8")
    assert codigo.count("soltar_login") >= 3
