"""Los textos del paso del teléfono viven en i18n, en ambos idiomas."""
from telegram_uploader.i18n import STRINGS

CLAVES = ("gui_wizard_phone_title", "gui_wizard_phone_body", "gui_wizard_phone_hint")


def test_claves_en_ambos_idiomas():
    for clave in CLAVES:
        assert STRINGS["es"].get(clave), clave
        assert STRINGS["en"].get(clave), clave


def test_textos_distintos_por_idioma():
    assert STRINGS["es"]["gui_wizard_phone_title"] != STRINGS["en"]["gui_wizard_phone_title"]
