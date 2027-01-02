"""La subida envía al tema del foro (reply_to) solo si hay tema."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

from telegram_uploader import subida
from telegram_uploader.subida import OpcionesSubida, enviar_con_reintentos


class _Cliente:
    def __init__(self):
        self.llamadas = []

    async def send_file(self, destino, **kwargs):
        self.llamadas.append(kwargs)


def _enviar(monkeypatch, opciones):
    async def falso(*_a, **_k):
        return "handle"

    monkeypatch.setattr(subida, "upload_file_paralelo", falso)
    cliente = _Cliente()
    ctx = SimpleNamespace(client=cliente, destino="d", pausa=None)
    meta = SimpleNamespace(atributos=[], mime_type=None, es_video=False, miniatura=None)
    ok = asyncio.run(enviar_con_reintentos(ctx, opciones, Path("a.mp4"), meta, None))
    return ok, cliente.llamadas


def test_sin_tema_no_envia_reply_to(monkeypatch):
    ok, llamadas = _enviar(monkeypatch, OpcionesSubida())
    assert ok is True
    assert "reply_to" not in llamadas[0]


def test_con_tema_envia_reply_to(monkeypatch):
    ok, llamadas = _enviar(monkeypatch, OpcionesSubida(tema_id=7))
    assert ok is True
    assert llamadas[0]["reply_to"] == 7
