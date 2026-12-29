"""Reglas visuales del asistente que no necesitan pantalla."""
from telegram_uploader.gui_modelo import (
    PASO_API,
    PASO_BIENVENIDA,
    PASO_DESTINO,
    PASO_LISTO,
    PASO_LOGIN,
    clave_aviso_paso,
    continuar_visible,
)
from telegram_uploader.i18n import STRINGS


def test_continuar_visible_por_paso():
    assert continuar_visible(PASO_BIENVENIDA, True) is False
    assert continuar_visible(PASO_API, False) is True
    assert continuar_visible(PASO_DESTINO, True) is False
    assert continuar_visible(PASO_LISTO, True) is False


def test_paso_login_solo_muestra_continuar_con_sesion_iniciada():
    assert continuar_visible(PASO_LOGIN, False) is False
    assert continuar_visible(PASO_LOGIN, True) is True


def test_paso_login_nunca_muestra_aviso():
    assert clave_aviso_paso(PASO_LOGIN, False) is None
    assert clave_aviso_paso(PASO_LOGIN, True) is None


def test_avisos_de_los_otros_pasos():
    assert clave_aviso_paso(PASO_API, False) == "gui_wizard_api_need_verify"
    assert clave_aviso_paso(PASO_DESTINO, False) == "gui_wizard_dest_need_canal"
    assert clave_aviso_paso(PASO_API, True) is None
    assert clave_aviso_paso(PASO_BIENVENIDA, False) is None
    assert clave_aviso_paso(PASO_LISTO, False) is None


def test_claves_de_aviso_existen_en_ambos_idiomas():
    for paso in (PASO_API, PASO_DESTINO):
        clave = clave_aviso_paso(paso, False)
        assert clave in STRINGS["es"]
        assert clave in STRINGS["en"]
