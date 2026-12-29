"""Diálogo «Elegir tema»: fija el comportamiento actual antes de partirlo (página falsa)."""
from types import SimpleNamespace

import pytest

ft = pytest.importorskip("flet")

from telegram_uploader.gui_destino import ControladorDestino  # noqa: E402


def _abrir(permite_crear=True):
    ctrl = ControladorDestino.__new__(ControladorDestino)
    page = SimpleNamespace(overlay=[], update=lambda: None)
    ctrl.ctx = SimpleNamespace(page=page, estado_paso={"tema_id": "4"}, config={}, campos={})
    ctrl._temas_actuales = [("", "General"), ("4", "Videos"), ("7", "Fotos")]
    ctrl._permite_crear = permite_crear
    ctrl.tema_ticket = 0
    ctrl.elegidos = []
    ctrl._al_elegir_tema = lambda tid, nombre: ctrl.elegidos.append((tid, nombre))
    ctrl._repintar = lambda: None
    ctrl._al_abrir_temas()
    dialogo = page.overlay[0]
    buscador, contador, lista, bloque = dialogo.content.content.controls
    return SimpleNamespace(ctrl=ctrl, dialogo=dialogo, buscador=buscador,
                           contador=contador, lista=lista, bloque=bloque)


def _nombres(lista):
    return [boton.content.controls[0].value for boton in lista.controls]


def test_abre_con_todos_los_temas_y_marca_el_activo():
    v = _abrir()
    assert v.dialogo.open
    assert _nombres(v.lista) == ["General", "Videos  \u2713", "Fotos"]
    assert "3" in v.contador.value


def test_el_buscador_filtra_sin_distinguir_mayusculas():
    v = _abrir()
    v.buscador.on_change(SimpleNamespace(control=SimpleNamespace(value="FOT")))
    assert _nombres(v.lista) == ["Fotos"]


def test_elegir_cierra_y_avisa_del_tema():
    v = _abrir()
    v.lista.controls[2].on_click(None)
    assert not v.dialogo.open
    assert v.ctrl.elegidos == [("7", "Fotos")]


def test_cancelar_cierra():
    v = _abrir()
    v.dialogo.actions[0].on_click(None)
    assert not v.dialogo.open


def test_el_interruptor_muestra_el_formulario_y_el_nombre_habilita_el_boton():
    v = _abrir()
    interruptor, fila = v.bloque.content.controls
    campo, boton = fila.controls[0].controls
    assert not fila.visible and boton.disabled
    interruptor.on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
    campo.value = "Nuevo"
    campo.on_change(SimpleNamespace(control=campo))
    assert fila.visible and not boton.disabled


def test_sin_permiso_de_crear_el_bloque_queda_oculto():
    assert not _abrir(permite_crear=False).bloque.visible
