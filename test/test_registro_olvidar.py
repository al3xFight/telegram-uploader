"""Borrado acotado del registro de subidos."""
from pathlib import Path

from telegram_uploader.registro import borrar_por_carpeta_y_destino


def _entrada(ruta, destino=""):
    return {"nombre": Path(ruta).name, "ruta_original": str(ruta), "destino": destino}


def test_borra_solo_la_carpeta_y_el_destino(tmp_path):
    carpeta = tmp_path / "carpeta"
    carpeta.mkdir()
    fuera = tmp_path / "fuera"
    fuera.mkdir()
    archivo = carpeta / "a.mp4"
    archivo.write_text("x", encoding="utf-8")
    otro = fuera / "b.mp4"
    otro.write_text("x", encoding="utf-8")
    registro = {
        "k1": _entrada(archivo, "@canal"),
        "k2": _entrada(archivo, "@otro"),
        "k3": _entrada(otro, "@canal"),
    }
    nuevo, borradas = borrar_por_carpeta_y_destino(registro, carpeta, "@canal")
    assert borradas == 1
    assert set(nuevo) == {"k2", "k3"}


def test_registro_antiguo_sin_destino(tmp_path):
    carpeta = tmp_path / "carpeta"
    carpeta.mkdir()
    archivo = carpeta / "a.mp4"
    archivo.write_text("x", encoding="utf-8")
    registro = {"k1": _entrada(archivo, "")}
    nuevo, borradas = borrar_por_carpeta_y_destino(registro, carpeta, "")
    assert borradas == 1
    assert nuevo == {}


def test_no_borra_si_no_coincide_la_carpeta(tmp_path):
    carpeta = tmp_path / "carpeta"
    carpeta.mkdir()
    otro = tmp_path / "otro"
    otro.mkdir()
    archivo = otro / "a.mp4"
    archivo.write_text("x", encoding="utf-8")
    registro = {"k1": _entrada(archivo, "@canal")}
    nuevo, borradas = borrar_por_carpeta_y_destino(registro, carpeta, "@canal")
    assert borradas == 0
    assert nuevo == registro