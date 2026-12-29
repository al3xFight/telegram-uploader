"""Texto «Subirás a» y textos nuevos del paso Destino."""
import pytest

from telegram_uploader.gui_modelo import destino_y_tema
from telegram_uploader.i18n import STRINGS


@pytest.mark.parametrize(("nombre", "tema", "esperado"), [
    ("Grupo", "Videos", "Grupo › Videos"),
    ("Grupo", "", "Grupo"),
    ("Grupo", None, "Grupo"),
    ("  Grupo ", " Fotos ", "Grupo › Fotos"),
    ("", "Videos", ""),
    (None, None, ""),
])
def test_destino_y_tema(nombre, tema, esperado):
    assert destino_y_tema(nombre, tema) == esperado


def test_textos_en_ambos_idiomas():
    for idioma in ("es", "en"):
        assert "{destino}" in STRINGS[idioma]["gui_dest_subiras"]
    assert STRINGS["es"]["gui_dest_perm_corto_foro"] == "Con temas"
