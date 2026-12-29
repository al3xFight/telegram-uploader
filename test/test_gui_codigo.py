"""Reglas del campo del código de inicio de sesión."""
from telegram_uploader import subida
from telegram_uploader.gui_modelo import (
    clave_envio_codigo,
    codigo_completo,
    formatear_espera,
    limpiar_codigo,
)
from telegram_uploader.i18n import STRINGS


def test_limpiar_codigo_deja_solo_digitos():
    assert limpiar_codigo("123456") == "123456"
    assert limpiar_codigo("12 3456") == "123456"
    assert limpiar_codigo("Tu código es 123456") == "123456"
    assert limpiar_codigo("1234567") == "123456"
    assert limpiar_codigo(None) == ""
    assert limpiar_codigo("abc") == ""


def test_codigo_completo():
    assert codigo_completo("12 3456")
    assert not codigo_completo("12345")
    assert not codigo_completo("")


def test_formatear_espera():
    assert formatear_espera(45) == "0:45"
    assert formatear_espera(5) == "0:05"
    assert formatear_espera(75) == "1:15"
    assert formatear_espera(-3) == "0:00"


def test_clave_por_tipo_de_envio():
    assert clave_envio_codigo("app") == "gui_code_sent_app"
    assert clave_envio_codigo("sms") == "gui_code_sent_sms"
    assert clave_envio_codigo("llamada") == "gui_code_sent_call"
    assert clave_envio_codigo("otro") == "gui_code_sent_other"
    assert clave_envio_codigo("raro") == "gui_code_sent_other"


def test_claves_en_ambos_idiomas():
    for clave in ("gui_code_sent_app", "gui_code_sent_sms", "gui_code_sent_call",
                  "gui_code_sent_other", "gui_code_verifying", "gui_code_resend_in",
                  "gui_code_resend_btn", "gui_code_resent", "gui_2fa_hint"):
        assert clave in STRINGS["es"], clave
        assert clave in STRINGS["en"], clave


def test_crear_cliente_permite_cambiar_el_umbral_de_flood(monkeypatch):
    capturado = {}
    monkeypatch.setattr(subida, "TelegramClient", lambda *a, **kw: capturado.update(kw))
    subida.crear_cliente(1, "h")
    assert capturado["flood_sleep_threshold"] == 60
    subida.crear_cliente(1, "h", flood_sleep_threshold=0)
    assert capturado["flood_sleep_threshold"] == 0
