"""cuenta_de_cliente: lee la cuenta con un cliente ya conectado (cliente falso)."""
import asyncio

from telethon.errors import RPCError

from telegram_uploader import servicio, servicio_cuenta
from telegram_uploader.servicio import cuenta_de_cliente


class _Cliente:
    def __init__(self, autorizado=True):
        self.autorizado = autorizado

    async def is_user_authorized(self):
        return self.autorizado


def test_sin_sesion_devuelve_none():
    assert asyncio.run(cuenta_de_cliente(_Cliente(autorizado=False))) is None


def test_devuelve_lo_que_lee_leer_cuenta(monkeypatch):
    async def falso(_c):
        return "cuenta"
    monkeypatch.setattr(servicio_cuenta, "leer_cuenta", falso)
    assert asyncio.run(cuenta_de_cliente(_Cliente())) == "cuenta"


def test_error_de_telegram_devuelve_none(monkeypatch):
    async def falla(_c):
        raise RPCError(None, "boom")
    monkeypatch.setattr(servicio_cuenta, "leer_cuenta", falla)
    assert asyncio.run(cuenta_de_cliente(_Cliente())) is None
