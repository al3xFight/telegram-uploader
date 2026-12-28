"""Chips por tipo: clasificar, contar y filtrar (sin pantalla)."""
from telegram_uploader.gui_modelo import (
    TIPOS_FILTRO,
    TIPOS_POR_DEFECTO,
    etiqueta_tipo,
    filtrar_por_tipos,
    resumen_por_tipo,
)
from telegram_uploader.i18n import STRINGS


def _crear(tmp_path):
    datos = {"v.mp4": 10, "f.jpg": 5, "g.png": 3, "x.xyz": 1}
    rutas = []
    for nombre, tam in datos.items():
        ruta = tmp_path / nombre
        ruta.write_bytes(b"x" * tam)
        rutas.append(ruta)
    return rutas


def test_constantes():
    assert TIPOS_FILTRO == ("video", "foto", "audio", "documento", "otro")
    assert frozenset({"video", "foto", "audio", "documento"}) == TIPOS_POR_DEFECTO


def test_resumen_por_tipo(tmp_path):
    r = resumen_por_tipo(_crear(tmp_path))
    assert r == {"video": (1, 10), "foto": (2, 8), "audio": (0, 0), "documento": (0, 0), "otro": (1, 1)}


def test_resumen_ignora_archivos_que_ya_no_existen(tmp_path):
    rutas = _crear(tmp_path)
    rutas[0].unlink()
    assert resumen_por_tipo(rutas)["video"] == (1, 0)


def test_filtrar_por_tipos(tmp_path):
    rutas = _crear(tmp_path)
    assert {p.name for p in filtrar_por_tipos(rutas, {"foto"})} == {"f.jpg", "g.png"}
    assert {p.name for p in filtrar_por_tipos(rutas, TIPOS_POR_DEFECTO)} == {"v.mp4", "f.jpg", "g.png"}
    assert len(filtrar_por_tipos(rutas, None)) == len(rutas)
    assert filtrar_por_tipos(rutas, set()) == []


def test_etiqueta_tipo():
    assert etiqueta_tipo("Videos", 0, 0, "es") == "Videos · 0"
    assert etiqueta_tipo("Videos", 12, 1024 ** 3, "es").startswith("Videos · 12 · ")


def test_claves_en_ambos_idiomas():
    for idioma in ("es", "en"):
        for tipo in TIPOS_FILTRO:
            assert STRINGS[idioma].get(f"gui_tipo_{tipo}"), (idioma, tipo)