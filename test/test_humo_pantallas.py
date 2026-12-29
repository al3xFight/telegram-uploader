"""Prueba de humo: la ventana completa se construye con una página falsa, sin red ni archivos."""
import asyncio
import importlib
from unittest.mock import MagicMock

import pytest
from fuentes import modulos_gui

pytest.importorskip("flet")

COMPLETA = {"api_id": 1, "api_hash": "0" * 32, "canal": "@falso", "idioma": "es"}


def _sin_red(*_a, **_k):
    raise OSError("sin red en las pruebas")


@pytest.mark.parametrize("config", [{}, COMPLETA], ids=["primer_uso", "configurada"])
def test_main_construye_las_pantallas(monkeypatch, config):
    falsos = {"cargar_config": lambda: dict(config), "guardar_config": lambda *_a: None,
              "migrar_y_avisar": lambda: None, "sesion_para": _sin_red,
              "cargar_destinos_cache": lambda *_a: []}
    for ruta in modulos_gui():
        modulo = importlib.import_module(f"telegram_uploader.{ruta.stem}")
        for nombre, falso in falsos.items():
            if hasattr(modulo, nombre):
                monkeypatch.setattr(modulo, nombre, falso)
    page = MagicMock()
    page.overlay, page.services, page.controls = [], [], []
    from telegram_uploader.gui import main
    asyncio.run(main(page))
    page.add.assert_called_once()
