"""Carpeta que se deduce de los archivos elegidos en el explorador."""
from pathlib import Path

from telegram_uploader.gui_modelo import carpeta_de_seleccion


def test_toma_la_carpeta_del_primer_archivo(tmp_path):
    a = tmp_path / "a.mp4"
    assert carpeta_de_seleccion([str(a), str(tmp_path / "b.mp4")]) == str(tmp_path)


def test_sin_seleccion_devuelve_vacio():
    assert carpeta_de_seleccion([]) == ""
    assert carpeta_de_seleccion(None) == ""
    assert carpeta_de_seleccion(["", None]) == ""


def test_ignora_rutas_vacias_al_inicio(tmp_path):
    assert carpeta_de_seleccion(["", str(tmp_path / "x.png")]) == str(tmp_path)
    assert Path(carpeta_de_seleccion([str(tmp_path / "x.png")])).is_dir()