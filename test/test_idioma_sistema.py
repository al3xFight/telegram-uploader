"""Detección del idioma del sistema y textos nuevos del destino."""
from telegram_uploader.gui_modelo import idioma_desde_codigo, idioma_desde_langid
from telegram_uploader.i18n import STRINGS


def test_langid_de_windows():
    for langid in (0x0A, 0x040A, 0x0C0A, 0x080A, 0x200A, 0x2C0A):
        assert idioma_desde_langid(langid) == "es", hex(langid)
    for langid in (0x0409, 0x0809, 0x040C, 0x0816, 0x0407):
        assert idioma_desde_langid(langid) == "en", hex(langid)


def test_codigo_de_locale():
    assert idioma_desde_codigo("es_VE") == "es"
    assert idioma_desde_codigo("es-MX") == "es"
    assert idioma_desde_codigo("en_US") == "en"
    assert idioma_desde_codigo("fr_FR") == "en"
    assert idioma_desde_codigo(None) == "en"
    assert idioma_desde_codigo("") == "en"


def test_claves_del_destino_en_ambos_idiomas():
    for clave in ("gui_dest_loading", "gui_dest_empty", "gui_dest_refresh",
                  "gui_dest_manual", "gui_dest_canal", "gui_dest_grupo"):
        assert STRINGS["es"].get(clave), clave
        assert STRINGS["en"].get(clave), clave
