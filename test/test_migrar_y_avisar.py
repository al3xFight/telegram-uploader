"""Si la migración de datos falla, se avisa en la consola y en la ventana."""
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest

from telegram_uploader import config, i18n
from telegram_uploader.consola import log


def test_avisa_si_no_pudo_mover_archivos(monkeypatch, caplog):
    monkeypatch.setattr(config, "migrar_datos", lambda: [Path("subidos.json")])
    monkeypatch.setattr(log, "propagate", True)
    caplog.set_level(logging.WARNING)

    assert config.migrar_y_avisar() == [Path("subidos.json")]
    assert i18n.t("log_migracion_fallo", n=1) in caplog.text


def test_no_avisa_si_todo_se_movio(monkeypatch, caplog):
    monkeypatch.setattr(config, "migrar_datos", lambda: [])
    monkeypatch.setattr(log, "propagate", True)
    caplog.set_level(logging.WARNING)

    assert config.migrar_y_avisar() == []
    assert caplog.text == ""


def test_la_ventana_muestra_el_aviso_solo_si_hay_fallos():
    pytest.importorskip("flet")
    from telegram_uploader.gui_dialogos import avisar_migracion

    page = SimpleNamespace(overlay=[])
    avisar_migracion(page, [])
    assert page.overlay == []
    avisar_migracion(page, [Path("subidos.json")])
    assert page.overlay[0].open
