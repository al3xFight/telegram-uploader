"""Completa un destino escrito a mano con su nombre real y si es foro (cliente falso)."""
import asyncio
from types import SimpleNamespace

import pytest
from telethon.errors import RPCError

from telegram_uploader.servicio import Destino, completar_destino_manual


class _Cliente:
    def __init__(self, entidad=None, error=None):
        self.entidad = entidad
        self.error = error
        self.pedidos = []

    async def get_entity(self, valor):
        self.pedidos.append(valor)
        if self.error:
            raise self.error
        return self.entidad


def _manual(valor="-1001"):
    return Destino(int(valor) if valor.lstrip("-").isdigit() else valor, valor, "manual", admin=True)


def test_completa_titulo_y_foro():
    cliente = _Cliente(SimpleNamespace(title="Mi foro", forum=True, username=None))
    r = asyncio.run(completar_destino_manual(cliente, _manual()))
    assert (r.titulo, r.foro, r.id, r.tipo) == ("Mi foro", True, -1001, "manual")
    assert cliente.pedidos == [-1001]


def test_grupo_sin_foro():
    cliente = _Cliente(SimpleNamespace(title="Normal", username="x"))
    r = asyncio.run(completar_destino_manual(cliente, _manual()))
    assert (r.titulo, r.foro, r.publico) == ("Normal", False, True)


def test_usuario_conserva_el_valor():
    cliente = _Cliente(SimpleNamespace(title="Canal", forum=False))
    r = asyncio.run(completar_destino_manual(cliente, _manual("@mi_canal")))
    assert r.id == "@mi_canal"
    assert cliente.pedidos == ["@mi_canal"]


@pytest.mark.parametrize("error", [ValueError("x"), RPCError(None, "x"), OSError("x")])
def test_si_falla_devuelve_el_destino_igual(error):
    original = _manual()
    assert asyncio.run(completar_destino_manual(_Cliente(error=error), original)) == original


def test_sin_titulo_conserva_el_valor_escrito():
    cliente = _Cliente(SimpleNamespace(forum=True))
    r = asyncio.run(completar_destino_manual(cliente, _manual()))
    assert (r.titulo, r.foro) == ("-1001", True)
