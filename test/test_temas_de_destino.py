"""temas_de_destino: temas de un foro con un cliente ya conectado (cliente falso)."""
import asyncio
from types import SimpleNamespace

import pytest

from telegram_uploader.errores import ErrorDeUso
from telegram_uploader.servicio import TemaForo, temas_de_destino


class _Cliente:
    def __init__(self, falla=False):
        self.falla = falla

    async def get_entity(self, valor):
        if self.falla:
            raise ValueError("no existe")
        return valor

    async def get_input_entity(self, entidad):
        return entidad

    async def __call__(self, peticion):
        return SimpleNamespace(topics=[SimpleNamespace(id=4, title="Videos", closed=False)])


def test_devuelve_los_temas():
    assert asyncio.run(temas_de_destino(_Cliente(), "-100")) == [TemaForo(4, "Videos")]


def test_destino_inexistente_es_error_de_uso():
    with pytest.raises(ErrorDeUso):
        asyncio.run(temas_de_destino(_Cliente(falla=True), "-100"))
