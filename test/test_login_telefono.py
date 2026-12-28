"""Inicio de sesión por teléfono paso a paso (cliente falso, sin red)."""
import asyncio
from types import SimpleNamespace

import pytest
from telethon.errors import (
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)

from telegram_uploader.errores import ErrorDeUso
from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import (
    ESPERA_REENVIO_DEFECTO,
    firmar_con_contrasena,
    pedir_codigo,
    pista_contrasena,
    verificar_codigo,
)


class SentCodeTypeApp:
    pass


class SentCodeTypeSms:
    pass


class SentCodeTypeCall:
    pass


class TipoRaro:
    pass


def enviado(tipo, timeout=45):
    return SimpleNamespace(type=tipo(), phone_code_hash="HASH-SECRETO", timeout=timeout)


class ClienteFalso:
    def __init__(self, respuesta=None, error_envio=None, error_sign_in=None, pwd=None):
        self.respuesta = respuesta
        self.error_envio = error_envio
        self.error_sign_in = error_sign_in
        self.pwd = pwd
        self.llamadas = []

    async def send_code_request(self, telefono):
        self.llamadas.append(("send", telefono))
        if self.error_envio:
            raise self.error_envio
        return self.respuesta

    async def sign_in(self, telefono=None, codigo=None, *, password=None, phone_code_hash=None):
        self.llamadas.append(("sign_in", telefono, codigo, password, phone_code_hash))
        if self.error_sign_in:
            raise self.error_sign_in

    async def __call__(self, peticion):
        return self.pwd


def correr(corrutina):
    return asyncio.run(corrutina)


def test_codigo_por_la_app():
    envio = correr(pedir_codigo(ClienteFalso(enviado(SentCodeTypeApp)), "+584121234567"))
    assert envio.tipo == "app"
    assert envio.espera_reenvio == 45
    assert envio.telefono == "+584121234567"


def test_codigo_por_sms_llamada_y_otro():
    assert correr(pedir_codigo(ClienteFalso(enviado(SentCodeTypeSms)), "+1")).tipo == "sms"
    assert correr(pedir_codigo(ClienteFalso(enviado(SentCodeTypeCall)), "+1")).tipo == "llamada"
    assert correr(pedir_codigo(ClienteFalso(enviado(TipoRaro)), "+1")).tipo == "otro"


def test_espera_por_defecto_si_telegram_no_la_da():
    envio = correr(pedir_codigo(ClienteFalso(enviado(SentCodeTypeApp, timeout=None)), "+1"))
    assert envio.espera_reenvio == ESPERA_REENVIO_DEFECTO


def test_telefono_invalido():
    cliente = ClienteFalso(error_envio=PhoneNumberInvalidError(request=None))
    with pytest.raises(ErrorDeUso) as exc:
        correr(pedir_codigo(cliente, "+1"))
    assert exc.value.clave == "err_telefono_invalido"


def test_limite_de_telegram_informa_los_segundos():
    cliente = ClienteFalso(error_envio=FloodWaitError(request=None, capture=45))
    with pytest.raises(ErrorDeUso) as exc:
        correr(pedir_codigo(cliente, "+1"))
    assert exc.value.clave == "err_login_flood"
    assert exc.value.datos == {"segundos": 45}


def test_hash_del_codigo_no_aparece_en_repr():
    envio = correr(pedir_codigo(ClienteFalso(enviado(SentCodeTypeApp)), "+1"))
    assert "HASH-SECRETO" not in repr(envio)


def test_verificar_codigo_correcto():
    cliente = ClienteFalso(enviado(SentCodeTypeApp))
    envio = correr(pedir_codigo(cliente, "+1555"))
    assert correr(verificar_codigo(cliente, envio, "12345")) is True
    assert cliente.llamadas[-1] == ("sign_in", "+1555", "12345", None, "HASH-SECRETO")


def test_verificar_codigo_pide_dos_pasos():
    cliente = ClienteFalso(enviado(SentCodeTypeApp), error_sign_in=SessionPasswordNeededError(request=None))
    envio = correr(pedir_codigo(cliente, "+1"))
    assert correr(verificar_codigo(cliente, envio, "12345")) is False


def test_codigo_incorrecto_no_lleva_el_codigo_en_el_error():
    cliente = ClienteFalso(enviado(SentCodeTypeApp), error_sign_in=PhoneCodeInvalidError(request=None))
    envio = correr(pedir_codigo(cliente, "+1"))
    with pytest.raises(ErrorDeUso) as exc:
        correr(verificar_codigo(cliente, envio, "99999"))
    assert exc.value.clave == "err_codigo_incorrecto"
    assert exc.value.datos == {}


def test_codigo_expirado():
    cliente = ClienteFalso(enviado(SentCodeTypeApp), error_sign_in=PhoneCodeExpiredError(request=None))
    envio = correr(pedir_codigo(cliente, "+1"))
    with pytest.raises(ErrorDeUso) as exc:
        correr(verificar_codigo(cliente, envio, "12345"))
    assert exc.value.clave == "err_codigo_expirado"


def test_contrasena_correcta_e_incorrecta():
    bien = ClienteFalso()
    correr(firmar_con_contrasena(bien, "clave"))
    assert bien.llamadas[-1] == ("sign_in", None, None, "clave", None)
    mal = ClienteFalso(error_sign_in=PasswordHashInvalidError(request=None))
    with pytest.raises(ErrorDeUso) as exc:
        correr(firmar_con_contrasena(mal, "clave"))
    assert exc.value.clave == "err_contrasena_incorrecta"
    assert exc.value.datos == {}


def test_pista_de_contrasena():
    assert correr(pista_contrasena(ClienteFalso(pwd=SimpleNamespace(hint="mi perro")))) == "mi perro"
    assert correr(pista_contrasena(ClienteFalso(pwd=SimpleNamespace(hint=None)))) == ""


def test_claves_en_ambos_idiomas():
    for clave in ("err_telefono_invalido", "err_login_flood", "err_codigo_incorrecto",
                  "err_codigo_expirado", "err_contrasena_incorrecta"):
        assert clave in STRINGS["es"], clave
        assert clave in STRINGS["en"], clave
