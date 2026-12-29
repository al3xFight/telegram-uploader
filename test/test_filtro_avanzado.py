"""Búsqueda sin tildes, filtro por tipo y parser del destino manual."""
import pytest

from telegram_uploader.gui_modelo import DestinoManual, filtrar_destinos, parsear_destino_manual
from telegram_uploader.servicio import Destino

DESTINOS = [
    Destino(-1001, "Música Clásica", "canal"),
    Destino(-1002, "Fotos Familia", "grupo"),
    Destino(-1003, "Grupo falso 16", "canal"),
]


def test_busqueda_ignora_tildes():
    assert [d.id for d in filtrar_destinos(DESTINOS, "musica")] == [-1001]
    assert [d.id for d in filtrar_destinos(DESTINOS, "MÚSICA")] == [-1001]


def test_filtro_por_tipo():
    assert [d.id for d in filtrar_destinos(DESTINOS, "", "canal")] == [-1001, -1003]
    assert [d.id for d in filtrar_destinos(DESTINOS, "", "grupo")] == [-1002]
    assert len(filtrar_destinos(DESTINOS, "", "todos")) == 3
    assert len(filtrar_destinos(DESTINOS, "", None)) == 3


def test_filtro_combina_texto_y_tipo():
    assert filtrar_destinos(DESTINOS, "fotos", "canal") == []


@pytest.mark.parametrize(("texto", "tipo", "valor"), [
    ("-1007000000008", "id", "-1007000000008"),
    ("  -1007000000008 ", "id", "-1007000000008"),
    ("@mi_nube", "usuario", "@mi_nube"),
    ("t.me/mi_nube", "usuario", "@mi_nube"),
    ("https://t.me/mi_nube/", "usuario", "@mi_nube"),
    ("http://telegram.me/mi_nube", "usuario", "@mi_nube"),
    ("https://t.me/+AbCdEfGhIjKl", "invitacion", "https://t.me/+AbCdEfGhIjKl"),
    ("t.me/+AbCdEfGhIjKl", "invitacion", "https://t.me/+AbCdEfGhIjKl"),
    ("https://t.me/joinchat/AbCdEfGhIjKl", "invitacion", "https://t.me/+AbCdEfGhIjKl"),
])
def test_destino_manual_valido(texto, tipo, valor):
    assert parsear_destino_manual(texto) == DestinoManual(tipo, valor)


@pytest.mark.parametrize("texto", [
    "", None, "   ", "hola", "@ab", "@1abcde", "mi_nube", "12", "-12", "t.me/", "t.me/ab",
    "https://example.com/mi_nube", "t.me/+corto", "@con espacio",
])
def test_destino_manual_invalido(texto):
    assert parsear_destino_manual(texto) is None
