"""Lista de temas de un foro y opciones del selector (cliente falso, sin red)."""
import asyncio
from types import SimpleNamespace

import pytest
from telethon.errors import RPCError

from telegram_uploader.errores import ErrorDeUso
from telegram_uploader.gui_modelo import opciones_tema
from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import TemaForo, listar_temas


class _Cliente:
    def __init__(self, temas, error=None):
        self.temas = temas
        self.error = error
        self.peticiones = []

    async def get_input_entity(self, entidad):
        return entidad

    async def __call__(self, peticion):
        if self.error:
            raise self.error
        self.peticiones.append(peticion)
        return SimpleNamespace(topics=self.temas)


def _tema(id_, titulo, closed=False):
    return SimpleNamespace(id=id_, title=titulo, closed=closed)


def test_descarta_eliminados_y_ordena_por_id():
    temas = [_tema(9, "Fotos"), SimpleNamespace(id=5), _tema(1, "General"), _tema(3, "Videos", closed=True)]
    resultado = asyncio.run(listar_temas(_Cliente(temas), "grupo"))
    assert resultado == [TemaForo(1, "General"), TemaForo(3, "Videos", True), TemaForo(9, "Fotos")]


def test_pide_hasta_100_temas():
    cliente = _Cliente([])
    asyncio.run(listar_temas(cliente, "grupo"))
    assert cliente.peticiones[0].limit == 100


def test_error_de_telegram_se_convierte_en_error_de_uso():
    with pytest.raises(ErrorDeUso):
        asyncio.run(listar_temas(_Cliente([], error=RPCError(None, "boom")), "grupo"))


def test_opciones_general_primero_y_sin_duplicar_el_tema_1():
    temas = [TemaForo(1, "General"), TemaForo(4, "Videos"), TemaForo(7, "Fotos")]
    assert opciones_tema(temas, "General") == [(None, "General"), (4, "Videos"), (7, "Fotos")]


def test_opciones_sin_temas():
    assert opciones_tema([], "General") == [(None, "General")]


def test_claves_en_ambos_idiomas():
    for idioma in ("es", "en"):
        for clave in ("err_temas", "gui_dest_tema", "gui_dest_tema_general"):
            assert STRINGS[idioma].get(clave), (idioma, clave)
