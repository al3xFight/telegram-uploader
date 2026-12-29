"""Reglas de la pantalla de Subida que no necesitan ventana."""
from telegram_uploader.gui_modelo import (
    estado_boton_subir,
    formatear_tamano,
    nombre_canal_tras_guardar,
    resumen_carpeta,
    ruta_foto_destino,
    tamano_total,
)
from telegram_uploader.i18n import STRINGS
from telegram_uploader.registro import clave_archivo
from telegram_uploader.servicio import contar_pendientes

GB = 1024 ** 3
MB = 1024 ** 2


def test_formatear_tamano():
    assert formatear_tamano(0) == "0 B"
    assert formatear_tamano(int(3.1 * GB)) == "3,1 GB"
    assert formatear_tamano(int(3.1 * GB), "en") == "3.1 GB"
    assert formatear_tamano(18 * GB) == "18 GB"
    assert formatear_tamano(120 * MB) == "120 MB"
    assert formatear_tamano(-5) == "0 B"


def test_tamano_total(tmp_path):
    a = tmp_path / "a.bin"
    a.write_bytes(b"12345")
    b = tmp_path / "b.bin"
    b.write_bytes(b"123")
    assert tamano_total([a, b, tmp_path / "no_existe.bin"]) == 8


def test_resumen_carpeta():
    clave, datos = resumen_carpeta(128, 42, 3 * GB, "es")
    assert clave == "gui_subida_resumen"
    assert datos == {"n": 128, "p": 42, "tam": "3,0 GB"}
    assert resumen_carpeta(10, 0, 0) == ("gui_subida_resumen_nada", {"n": 10})


def test_estado_boton_subir():
    assert estado_boton_subir(False, None) == ("gui_subida_elige_carpeta", 0, False)
    assert estado_boton_subir(True, None) == ("gui_subida_contando", 0, False)
    assert estado_boton_subir(True, 0) == ("gui_subida_nada", 0, False)
    assert estado_boton_subir(True, 42) == ("gui_subida_n", 42, True)
    assert estado_boton_subir(True, 42, True) == ("gui_subida_n_sim", 42, True)


def test_ruta_foto_destino(tmp_path):
    (tmp_path / "1001.jpg").write_bytes(b"jpg")
    assert ruta_foto_destino("-1001", tmp_path) == str(tmp_path / "1001.jpg")
    assert ruta_foto_destino("-1002", tmp_path) is None
    assert ruta_foto_destino("me", tmp_path) is None
    assert ruta_foto_destino("@mi_nube", tmp_path) is None
    assert ruta_foto_destino("", tmp_path) is None


def test_nombre_canal_tras_guardar():
    assert nombre_canal_tras_guardar("-1", "-1", "Grupo falso 78", "Otro") == "Otro"
    assert nombre_canal_tras_guardar("-1", "-1", "Grupo falso 78", "") == ""
    assert nombre_canal_tras_guardar("-1", "-1", "Grupo falso 78", None) == "Grupo falso 78"
    assert nombre_canal_tras_guardar("-1", "-2", "Grupo falso 78", None) == ""


def test_contar_pendientes_por_destino(tmp_path):
    a = tmp_path / "a.txt"
    a.write_text("a")
    b = tmp_path / "b.txt"
    b.write_text("b")
    antiguo = {clave_archivo(a): {"nombre": "a.txt"}}
    todos, pend = contar_pendientes(tmp_path, False, antiguo, "-1001")
    assert len(todos) == 2 and pend == [b]
    _, pend_guardados = contar_pendientes(tmp_path, False, antiguo, "me")
    assert sorted(pend_guardados) == [a, b]


def test_claves_en_ambos_idiomas():
    for clave in ("gui_btn_cambiar", "gui_subida_titulo", "gui_subida_elegir_carpeta",
                  "gui_subida_elegir_carpeta_sub", "gui_subida_cambiar_carpeta",
                  "gui_subida_resumen", "gui_subida_resumen_nada", "gui_subida_resumen_omitidos",
                  "gui_subida_elige_carpeta", "gui_subida_contando", "gui_subida_nada",
                  "gui_subida_n", "gui_subida_n_sim", "gui_subida_subiendo"):
        assert STRINGS["es"].get(clave), clave
        assert STRINGS["en"].get(clave), clave
