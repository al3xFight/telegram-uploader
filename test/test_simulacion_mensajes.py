"""Textos de la simulación y que no se repita la nota por archivo."""
from types import SimpleNamespace

from telegram_uploader import subida
from telegram_uploader.i18n import STRINGS


def test_textos_en_ambos_idiomas():
    for idioma in ("es", "en"):
        assert "{total}" in STRINGS[idioma]["log_dry_finished"]
        assert STRINGS[idioma]["dry_run_start"]


def test_simular_subida_no_emite_la_nota_por_archivo(monkeypatch):
    mensajes = []
    monkeypatch.setattr(subida.log, "info", lambda m, *a, **k: mensajes.append(m))
    reporte = SimpleNamespace(avanzar_total=lambda: None)
    assert subida.simular_subida(SimpleNamespace(reporte=reporte)) is True
    assert mensajes == []
