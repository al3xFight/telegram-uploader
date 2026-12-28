"""Tests de perfiles de ritmo y plantilla de descripción (Fase 1)."""
from telegram_uploader.gui_modelo import (
    perfil_ritmo,
    render_plantilla,
    valores_perfil,
)


def test_valores_perfil_conocidos():
    assert valores_perfil("seguro") == (1, 6.0, 12.0)
    assert valores_perfil("normal") == (3, 3.0, 6.0)
    assert valores_perfil("rapido") == (5, 1.0, 3.0)
    assert valores_perfil("otro") is None


def test_perfil_ritmo_coincide():
    assert perfil_ritmo(1, 6, 12) == "seguro"
    assert perfil_ritmo(3, 3.0, 6.0) == "normal"
    assert perfil_ritmo("5", "1", "3") == "rapido"
    assert perfil_ritmo(4, 2, 5) == ""


def test_render_plantilla_vacia():
    assert render_plantilla("", "video_01.mp4", "Anime", "01 ene 2026") == ""
    assert render_plantilla("   ", "x", "y", "z") == ""


def test_render_plantilla_variables():
    r = render_plantilla("{nombre} · #{carpeta} · {fecha}", "video_01.mp4", "Anime", "01 ene 2026")
    assert r == "video_01.mp4 · #Anime · 01 ene 2026"


def test_render_plantilla_hashtag_limpio():
    r = render_plantilla("#{carpeta}", "x", "Mi Carpeta Ñandú!", "f")
    assert r.startswith("#")
    assert " " not in r and "!" not in r
    assert "MiCarpeta" in r
    assert render_plantilla("#{carpeta}", "x", "   ", "f") == ""


LIMITE_TELEGRAM = 1024
def test_render_plantilla_limite():
    r = render_plantilla("a" * 2000, "n", "c", "f", limite=LIMITE_TELEGRAM)
    assert len(r) == LIMITE_TELEGRAM
    assert r.endswith("…")
