"""Atajo de desarrollo: variable TU_PASO para abrir el asistente en un paso."""
import pytest

from telegram_uploader.gui_modelo import PASO_BIENVENIDA, paso_inicial_desarrollo


def test_sin_variable_empieza_en_bienvenida(monkeypatch):
    monkeypatch.delenv("TU_PASO", raising=False)
    assert paso_inicial_desarrollo() == PASO_BIENVENIDA


@pytest.mark.parametrize(("valor", "esperado"), [("4", 4), (" 3 ", 3), ("1", 1), ("5", 5)])
def test_valor_valido(monkeypatch, valor, esperado):
    monkeypatch.setenv("TU_PASO", valor)
    assert paso_inicial_desarrollo() == esperado


@pytest.mark.parametrize("valor", ["0", "6", "-1", "abc", ""])
def test_valor_invalido_vuelve_a_bienvenida(monkeypatch, valor):
    monkeypatch.setenv("TU_PASO", valor)
    assert paso_inicial_desarrollo() == PASO_BIENVENIDA

def test_atajo_fuerza_asistente_aunque_la_configuracion_este_completa(monkeypatch):
    from telegram_uploader import gui_modelo
    monkeypatch.setattr(gui_modelo, "config_incompleta", lambda _c: False)
    monkeypatch.setattr(gui_modelo, "sesion_existe", lambda: True)
    monkeypatch.delenv("TU_PASO", raising=False)
    assert gui_modelo.mostrar_navegacion_principal({}) is True
    monkeypatch.setenv("TU_PASO", "4")
    assert gui_modelo.mostrar_navegacion_principal({}) is False


def test_atajo_invalido_no_afecta_al_usuario(monkeypatch):
    from telegram_uploader import gui_modelo
    monkeypatch.setattr(gui_modelo, "config_incompleta", lambda _c: False)
    monkeypatch.setattr(gui_modelo, "sesion_existe", lambda: True)
    monkeypatch.setenv("TU_PASO", "abc")
    assert gui_modelo.mostrar_navegacion_principal({}) is True
