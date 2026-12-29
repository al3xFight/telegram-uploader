"""Olvidar lo subido de una carpeta, también si el archivo se movió de ruta."""
from pathlib import Path

from telegram_uploader.registro import borrar_para_carpeta


def _entrada(ruta, destino=""):
    return {"nombre": Path(ruta).name, "ruta_original": str(ruta), "destino": destino}


def test_borra_entrada_de_otra_carpeta_si_el_archivo_coincide(tmp_path):
    vieja = tmp_path / "vieja"
    nueva = tmp_path / "nueva"
    vieja.mkdir(); nueva.mkdir()
    archivo_viejo = vieja / "foto.png"
    archivo_viejo.write_text("contenido", encoding="utf-8")
    archivo_nuevo = nueva / "foto.png"
    archivo_nuevo.write_text("contenido", encoding="utf-8")
    # Igualar mtime para que sea el mismo archivo a efectos de firma
    import os
    os.utime(archivo_nuevo, (archivo_viejo.stat().st_atime, archivo_viejo.stat().st_mtime))
    registro = {"k1": _entrada(archivo_viejo, "@canal")}
    nuevo, borradas = borrar_para_carpeta(registro, nueva, "@canal")
    assert borradas == 1
    assert nuevo == {}


def test_no_borra_mismo_nombre_con_distinto_tamano(tmp_path):
    vieja = tmp_path / "vieja"
    nueva = tmp_path / "nueva"
    vieja.mkdir(); nueva.mkdir()
    archivo_viejo = vieja / "foto.png"
    archivo_viejo.write_text("contenido largo", encoding="utf-8")
    archivo_nuevo = nueva / "foto.png"
    archivo_nuevo.write_text("corto", encoding="utf-8")
    registro = {"k1": _entrada(archivo_viejo, "@canal")}
    nuevo, borradas = borrar_para_carpeta(registro, nueva, "@canal")
    assert borradas == 0
    assert nuevo == registro


def test_no_borra_otro_destino(tmp_path):
    vieja = tmp_path / "vieja"
    nueva = tmp_path / "nueva"
    vieja.mkdir(); nueva.mkdir()
    archivo_viejo = vieja / "foto.png"
    archivo_viejo.write_text("contenido", encoding="utf-8")
    archivo_nuevo = nueva / "foto.png"
    archivo_nuevo.write_text("contenido", encoding="utf-8")
    import os
    os.utime(archivo_nuevo, (archivo_viejo.stat().st_atime, archivo_viejo.stat().st_mtime))
    registro = {"k1": _entrada(archivo_viejo, "@otro")}
    nuevo, borradas = borrar_para_carpeta(registro, nueva, "@canal")
    assert borradas == 0
    assert nuevo == registro