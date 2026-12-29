"""Una sesión guardada solo vale si es del número que se escribió."""
import asyncio
from types import SimpleNamespace

from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import sesion_es_de


class ClienteFalso:
    def __init__(self, phone):
        self.phone = phone

    async def get_me(self):
        return SimpleNamespace(phone=self.phone)


def test_misma_cuenta():
    assert asyncio.run(sesion_es_de(ClienteFalso("584121234567"), "+584121234567"))


def test_otra_cuenta():
    assert not asyncio.run(sesion_es_de(ClienteFalso("584129999999"), "+584121234567"))


def test_cuenta_sin_telefono_visible():
    assert not asyncio.run(sesion_es_de(ClienteFalso(None), "+584121234567"))


def test_mensaje_en_ambos_idiomas():
    assert "err_sesion_otra_cuenta" in STRINGS["es"]
    assert "err_sesion_otra_cuenta" in STRINGS["en"]
