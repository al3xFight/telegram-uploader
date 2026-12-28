"""Recordar el destino por carpeta (sin red ni pantalla)."""
import os

from telegram_uploader.gui_modelo import (
    MAX_CARPETAS_RECORDADAS,
    clave_carpeta,
    destino_recordado,
    recordar_destino,
)


def test_clave_ignora_barra_final(tmp_path):
    base = str(tmp_path / "videos")
    assert clave_carpeta(base) == clave_carpeta(base + os.sep)


def test_clave_vacia():
    assert clave_carpeta("") == ""
    assert clave_carpeta(None) == ""


def test_recuerda_y_recupera(tmp_path):
    carpeta = str(tmp_path / "a")
    mapa = recordar_destino({}, carpeta, "-1004395327760")
    assert destino_recordado(mapa, carpeta + os.sep) == "-1004395327760"


def test_carpeta_desconocida_devuelve_vacio(tmp_path):
    assert destino_recordado({}, str(tmp_path / "x")) == ""
    assert destino_recordado(None, str(tmp_path / "x")) == ""


def test_no_muta_el_mapa_original(tmp_path):
    original = {}
    recordar_destino(original, str(tmp_path / "a"), "me")
    assert original == {}


def test_ignora_carpeta_o_destino_vacios(tmp_path):
    assert recordar_destino({}, "", "me") == {}
    assert recordar_destino({}, str(tmp_path / "a"), "  ") == {}


def test_actualizar_reemplaza_y_pasa_al_final(tmp_path):
    a, b = str(tmp_path / "a"), str(tmp_path / "b")
    mapa = recordar_destino(recordar_destino({}, a, "1"), b, "2")
    mapa = recordar_destino(mapa, a, "3")
    assert destino_recordado(mapa, a) == "3"
    assert list(mapa)[-1] == clave_carpeta(a)


def test_limite_descarta_las_mas_antiguas(tmp_path):
    mapa = {}
    for i in range(MAX_CARPETAS_RECORDADAS + 5):
        mapa = recordar_destino(mapa, str(tmp_path / f"c{i}"), str(i))
    assert len(mapa) == MAX_CARPETAS_RECORDADAS
    assert destino_recordado(mapa, str(tmp_path / "c0")) == ""
    assert destino_recordado(mapa, str(tmp_path / f"c{MAX_CARPETAS_RECORDADAS + 4}")) != ""
