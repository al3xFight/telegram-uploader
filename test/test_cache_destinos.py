"""Caché en disco de la lista de destinos (sin red)."""
import json

from telegram_uploader.cache_destinos import (
    VERSION_CACHE,
    cargar_destinos_cache,
    guardar_destinos_cache,
    huella_cuenta,
)
from telegram_uploader.servicio import Destino


def _d(id_, titulo="A", tipo="grupo", **extra):
    return Destino(id_, titulo, tipo, **extra)


def test_ida_y_vuelta(tmp_path):
    ruta = tmp_path / "cache" / "destinos.json"
    lista = [_d(-1, "A", admin=True, foro=True), _d(-2, "B", "canal", publico=True)]
    assert guardar_destinos_cache(1234567, lista, ruta) is True
    assert cargar_destinos_cache(1234567, ruta) == lista


def test_sin_archivo_devuelve_vacio(tmp_path):
    assert cargar_destinos_cache(1, tmp_path / "no.json") == []


def test_otra_cuenta_devuelve_vacio(tmp_path):
    ruta = tmp_path / "d.json"
    guardar_destinos_cache(1, [_d(-1)], ruta)
    assert cargar_destinos_cache(2, ruta) == []


def test_archivo_corrupto_devuelve_vacio(tmp_path):
    ruta = tmp_path / "d.json"
    ruta.write_text("{no es json", encoding="utf-8")
    assert cargar_destinos_cache(1, ruta) == []


def test_otra_version_devuelve_vacio(tmp_path):
    ruta = tmp_path / "d.json"
    ruta.write_text(json.dumps({"version": VERSION_CACHE + 1, "cuenta": huella_cuenta(1), "destinos": []}),
                    encoding="utf-8")
    assert cargar_destinos_cache(1, ruta) == []


def test_foto_que_ya_no_existe_se_descarta(tmp_path):
    ruta = tmp_path / "d.json"
    foto = tmp_path / "f.jpg"
    foto.write_bytes(b"jpg")
    guardar_destinos_cache(1, [_d(-1, foto=str(foto))], ruta)
    assert cargar_destinos_cache(1, ruta)[0].foto == str(foto)
    foto.unlink()
    assert cargar_destinos_cache(1, ruta)[0].foto is None


def test_no_deja_archivo_temporal(tmp_path):
    ruta = tmp_path / "d.json"
    guardar_destinos_cache(1, [_d(-1)], ruta)
    assert [p.name for p in tmp_path.iterdir()] == ["d.json"]


def test_tolera_campos_desconocidos_y_filas_rotas(tmp_path):
    ruta = tmp_path / "d.json"
    datos = {"version": VERSION_CACHE, "cuenta": huella_cuenta(1), "destinos": [
        {"id": -1, "titulo": "A", "tipo": "grupo", "campo_futuro": 1},
        {"titulo": "sin id"},
        "basura",
    ]}
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    assert [d.id for d in cargar_destinos_cache(1, ruta)] == [-1]


def test_no_guarda_el_api_id_en_claro(tmp_path):
    ruta = tmp_path / "d.json"
    guardar_destinos_cache(7654321, [_d(-1)], ruta)
    assert "7654321" not in ruta.read_text(encoding="utf-8")
