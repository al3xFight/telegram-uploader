"""La verificación de credenciales debe consultar a Telegram de verdad."""
import asyncio

import pytest
from telethon.errors import ApiIdInvalidError

from telegram_uploader.errores import ErrorDeUso
from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import verificar_credenciales


class ClienteFalso:
    def __init__(self, error=None):
        self.error = error
        self.llamadas = []

    async def connect(self):
        self.llamadas.append("connect")

    async def qr_login(self):
        self.llamadas.append("qr_login")
        if self.error:
            raise self.error


def test_credenciales_validas_consultan_a_telegram():
    cliente = ClienteFalso()
    asyncio.run(verificar_credenciales(cliente))
    assert cliente.llamadas == ["connect", "qr_login"]


def test_par_invalido_lanza_error_de_uso():
    cliente = ClienteFalso(ApiIdInvalidError(request=None))
    with pytest.raises(ErrorDeUso) as exc:
        asyncio.run(verificar_credenciales(cliente))
    assert exc.value.clave == "err_api_credenciales_invalidas"


def test_claves_en_ambos_idiomas():
    for clave in ("err_api_credenciales_invalidas", "err_api_verificacion"):
        assert clave in STRINGS["es"], clave
        assert clave in STRINGS["en"], clave
