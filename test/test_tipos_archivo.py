"""Clasificación de archivos por tipo y filtro por varios tipos."""
from pathlib import Path

from telegram_uploader import medios
from telegram_uploader.constantes import EXTENSIONES_POR_TIPO, TIPOS_ARCHIVO
from telegram_uploader.medios import tipo_de_archivo


def test_tipos_conocidos():
    assert TIPOS_ARCHIVO == ("video", "foto", "audio", "documento")
    assert all(t in EXTENSIONES_POR_TIPO for t in TIPOS_ARCHIVO)


def test_tipo_de_archivo():
    assert tipo_de_archivo(Path("a.MP4")) == "video"
    assert tipo_de_archivo(Path("a.jpg")) == "foto"
    assert tipo_de_archivo(Path("a.m4a")) == "audio"
    assert tipo_de_archivo(Path("a.pdf")) == "documento"
    assert tipo_de_archivo(Path("a.xyz")) == "otro"
    assert tipo_de_archivo(Path("sin_extension")) == "otro"


def _crear(tmp_path):
    for n in ("v.mp4", "f.jpg", "a.mp3", "d.pdf", "x.xyz"):
        (tmp_path / n).write_text("x")


def test_filtra_por_tipos(tmp_path):
    _crear(tmp_path)
    nombres = {p.name for p in medios.encontrar_archivos(tmp_path, tipos={"video", "foto"})}
    assert nombres == {"v.mp4", "f.jpg"}


def test_otro_solo_si_se_pide(tmp_path):
    _crear(tmp_path)
    con = {p.name for p in medios.encontrar_archivos(tmp_path, tipos={"video", "otro"})}
    assert con == {"v.mp4", "x.xyz"}


def test_compatibilidad_solo_videos(tmp_path):
    _crear(tmp_path)
    assert {p.name for p in medios.encontrar_archivos(tmp_path, solo_videos=True)} == {"v.mp4"}
    total_archivos = 5
    assert len(list(medios.encontrar_archivos(tmp_path, solo_videos=False))) == total_archivos
