"""Comportamiento de _avisar_ocupado ante errores de Flet."""
import pytest


class _PaginaFalsa:
    """Simula una página de Flet; overlay como lista."""

    def __init__(self, error=None):
        self.overlay = []
        self._error = error

    def update(self):
        if self._error:
            raise self._error


class _ControlFalso:
    def __init__(self, page):
        self.page = page


def test_avisar_ocupado_ignora_runtimeerror(monkeypatch):
    from telegram_uploader import gui_cuenta_destino

    class _SnackFalso:
        def __init__(self, **_kw):
            self.open = False

    monkeypatch.setattr(gui_cuenta_destino.ft, "SnackBar", _SnackFalso)
    monkeypatch.setattr(gui_cuenta_destino.ft, "Text", lambda *_a, **_k: "txt")
    control = _ControlFalso(_PaginaFalsa(RuntimeError("pagina cerrada")))
    gui_cuenta_destino._avisar_ocupado(control)  # no debe lanzar


def test_avisar_ocupado_propaga_error_inesperado(monkeypatch):
    from telegram_uploader import gui_cuenta_destino

    class _SnackFalso:
        def __init__(self, **_kw):
            self.open = False

    monkeypatch.setattr(gui_cuenta_destino.ft, "SnackBar", _SnackFalso)
    monkeypatch.setattr(gui_cuenta_destino.ft, "Text", lambda *_a, **_k: "txt")
    control = _ControlFalso(_PaginaFalsa(ValueError("bug real")))
    with pytest.raises(ValueError):
        gui_cuenta_destino._avisar_ocupado(control)

