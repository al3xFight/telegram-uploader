"""Filtro del buscador del diálogo de temas."""
from telegram_uploader.gui_modelo import filtrar_temas

TEMAS = [("", "General"), ("4", "Videos"), ("7", "Fotos")]


def test_sin_texto_devuelve_todos():
    assert filtrar_temas(TEMAS, "") == TEMAS


def test_no_distingue_mayusculas():
    assert filtrar_temas(TEMAS, "vID") == [("4", "Videos")]


def test_sin_coincidencias():
    assert filtrar_temas(TEMAS, "zzz") == []
