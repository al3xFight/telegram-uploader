"""Tras crear un tema, la lista de temas se vuelve a cargar."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

pytest.importorskip("flet")

from telegram_uploader import gui_destino  # noqa: E402


def test_crear_tema_recarga_la_lista(monkeypatch):
    monkeypatch.setattr(gui_destino, "_validados_api_asistente", lambda *_a: {})
    ctrl = gui_destino.ControladorDestino.__new__(gui_destino.ControladorDestino)
    ctrl.ctx = SimpleNamespace(page=MagicMock(), config={}, estado_paso={},
                               campos={"canal": SimpleNamespace(value="@falso")})
    ctrl.tema_ticket = 3
    ctrl._con_sesion = AsyncMock(return_value=99)
    ctrl._cargar_temas = AsyncMock()
    asyncio.run(ctrl._crear_tema_desde_dialogo(
        SimpleNamespace(value="Nuevo"), SimpleNamespace(visible=False), lambda: None))
    ctrl._cargar_temas.assert_awaited_once_with("@falso", 3)
