"""Filtro por texto de la lista de destinos (sin red, sin pantalla)."""
from telegram_uploader.gui_modelo import filtrar_destinos
from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import Destino

DESTINOS = [
    Destino(-1001, "Mi Nube Personal", "canal"),
    Destino(-1002, "Fotos Familia", "grupo"),
    Destino(-1003, "TEMPLO Mikuarikashi", "grupo"),
]


def test_texto_vacio_devuelve_todos():
    assert filtrar_destinos(DESTINOS, "") == DESTINOS
    assert filtrar_destinos(DESTINOS, None) == DESTINOS
    assert filtrar_destinos(DESTINOS, "   ") == DESTINOS


def test_ignora_mayusculas_y_espacios_extremos():
    assert [d.id for d in filtrar_destinos(DESTINOS, "  templo ")] == [-1003]


def test_coincide_por_parte_del_titulo():
    assert [d.id for d in filtrar_destinos(DESTINOS, "fam")] == [-1002]


def test_coincide_por_id():
    assert [d.id for d in filtrar_destinos(DESTINOS, "1001")] == [-1001]


def test_sin_coincidencias_devuelve_lista_vacia():
    assert filtrar_destinos(DESTINOS, "zzz") == []


def test_no_modifica_la_lista_original():
    copia = list(DESTINOS)
    filtrar_destinos(DESTINOS, "fam")
    assert DESTINOS == copia


def test_clave_buscar_existe_en_ambos_idiomas():
    for idioma in ("es", "en"):
        assert STRINGS[idioma].get("gui_dest_buscar")
