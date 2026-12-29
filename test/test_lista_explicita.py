"""Filas de tabla y lista explícita de archivos."""
from pathlib import Path

from telegram_uploader.registro import clave_archivo
from telegram_uploader.servicio import filas_tabla, rutas_seleccionadas


def _archivo(carpeta: Path, nombre: str, contenido: str = "x") -> Path:
    ruta = carpeta / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")
    return ruta


def test_filas_tabla_marca_ya_subido_y_no_seleccionable(tmp_path):
    a = _archivo(tmp_path, "a.mp4")
    b = _archivo(tmp_path, "b.txt")
    registro = {clave_archivo(a, "@canal"): {"nombre": "a.mp4", "ruta_original": str(a), "destino": "@canal"}}
    filas = filas_tabla([a, b], registro, "@canal", raiz=tmp_path)
    por_nombre = {f["nombre"]: f for f in filas}
    assert por_nombre["a.mp4"]["ya_subido"] is True
    assert por_nombre["a.mp4"]["seleccionable"] is False
    assert por_nombre["b.txt"]["ya_subido"] is False
    assert por_nombre["b.txt"]["seleccionable"] is True


def test_filas_tabla_subtitulo_relativo(tmp_path):
    ruta = _archivo(tmp_path, "Playa/clip.mov")
    filas = filas_tabla([ruta], {}, "@canal", raiz=tmp_path)
    assert filas[0]["subtitulo"] == "Playa"


def test_rutas_seleccionadas_respeta_orden_de_filas(tmp_path):
    a = _archivo(tmp_path, "a.mp4")
    b = _archivo(tmp_path, "b.mp4")
    c = _archivo(tmp_path, "c.mp4")
    filas = filas_tabla([a, b, c], {}, "@canal")
    assert rutas_seleccionadas(filas, {0, 2}) == (a, c)
    assert rutas_seleccionadas(filas, set()) == ()