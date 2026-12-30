"""Reconfiguración de stdout/stderr a UTF-8 cuando están redirigidos."""
import io
import sys


class StreamFalso(io.StringIO):
    """Stream que simula stdout redirigido (no es terminal)."""

    def __init__(self):
        super().__init__()
        self.reconfigurado = None

    def isatty(self):
        return False

    def reconfigure(self, encoding=None):
        self.reconfigurado = encoding


class StreamTTY(StreamFalso):
    """Stream que simula una terminal real."""

    def isatty(self):
        return True


def test_utf8_si_redirigido_reconfigura_stream_no_tty(monkeypatch):
    from telegram_uploader import consola

    falso = StreamFalso()
    monkeypatch.setattr(sys, "stdout", falso)
    consola._utf8_si_redirigido()
    assert falso.reconfigurado == "utf-8"


def test_utf8_si_redirigido_no_toca_tty(monkeypatch):
    from telegram_uploader import consola

    falso = StreamTTY()
    monkeypatch.setattr(sys, "stdout", falso)
    consola._utf8_si_redirigido()
    assert falso.reconfigurado is None

