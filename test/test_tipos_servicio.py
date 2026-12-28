"""Los tipos viajan de los ajustes a la solicitud y al conteo."""
from pathlib import Path

from telegram_uploader.gui_modelo import AjustesVentana
from telegram_uploader.servicio import buscar_pendientes, contar_pendientes


def _crear(tmp_path):
    for n in ("v.mp4", "f.jpg", "d.pdf", "x.xyz"):
        (tmp_path / n).write_text("x")


def test_ajustes_por_defecto_sin_tipos():
    assert AjustesVentana().tipos is None


def test_contar_con_tipos(tmp_path):
    _crear(tmp_path)
    archivos, pend = contar_pendientes(Path(tmp_path), True, {}, tipos={"foto", "documento"})
    assert {a.name for a in archivos} == {"f.jpg", "d.pdf"}
    assert len(pend) == len(archivos)


def test_buscar_con_tipos_prioriza_sobre_solo_videos(tmp_path):
    _crear(tmp_path)
    archivos, _ = buscar_pendientes(Path(tmp_path), True, {}, tipos={"foto"})
    assert [a.name for a in archivos] == ["f.jpg"]


def test_sin_tipos_se_comporta_como_antes(tmp_path):
    _crear(tmp_path)
    archivos, _ = contar_pendientes(Path(tmp_path), True, {})
    assert [a.name for a in archivos] == ["v.mp4"]
