"""El registro distingue el destino: subir al canal no impide subir a Mensajes guardados."""
import asyncio
import hashlib

from telegram_uploader import subida
from telegram_uploader.progreso import ReporteProgreso
from telegram_uploader.registro import (
    clave_archivo,
    normalizar_destino,
    ya_subido,
)
from telegram_uploader.servicio import buscar_pendientes


def archivo(tmp_path, nombre="a.txt"):
    ruta = tmp_path / nombre
    ruta.write_text("contenido")
    return ruta


def test_sin_destino_la_clave_es_la_antigua(tmp_path):
    ruta = archivo(tmp_path)
    st = ruta.stat()
    antigua = hashlib.sha256(f"{ruta.name}-{st.st_size}-{int(st.st_mtime)}".encode()).hexdigest()
    assert clave_archivo(ruta) == antigua
    assert clave_archivo(ruta, "") == antigua


def test_destinos_distintos_dan_claves_distintas(tmp_path):
    ruta = archivo(tmp_path)
    assert clave_archivo(ruta, "me") != clave_archivo(ruta, "-1001")
    assert clave_archivo(ruta, "me") != clave_archivo(ruta)
    assert clave_archivo(ruta, " ME ") == clave_archivo(ruta, "me")


def test_normalizar_destino():
    assert normalizar_destino(" ME ") == "me"
    assert normalizar_destino("@Mi_Nube") == "@mi_nube"
    assert normalizar_destino("-1001234") == "-1001234"
    assert normalizar_destino(None) == ""


def test_registro_antiguo_cuenta_salvo_para_mensajes_guardados(tmp_path):
    ruta = archivo(tmp_path)
    antiguo = {clave_archivo(ruta): {"nombre": "a.txt"}}
    assert ya_subido(antiguo, ruta, "-1001")
    assert ya_subido(antiguo, ruta, "")
    assert not ya_subido(antiguo, ruta, "me")


def test_registro_nuevo_solo_vale_para_su_destino(tmp_path):
    ruta = archivo(tmp_path)
    nuevo = {clave_archivo(ruta, "-1001"): {"destino": "-1001"}}
    assert ya_subido(nuevo, ruta, "-1001")
    assert not ya_subido(nuevo, ruta, "-1002")
    assert not ya_subido(nuevo, ruta, "me")


def test_buscar_pendientes_con_destino(tmp_path):
    ruta = archivo(tmp_path)
    antiguo = {clave_archivo(ruta): {"nombre": "a.txt"}}
    _, en_canal = buscar_pendientes(tmp_path, False, antiguo, "-1001")
    _, en_guardados = buscar_pendientes(tmp_path, False, antiguo, "me")
    assert en_canal == []
    assert en_guardados == [ruta]


def test_ejecutar_subidas_guarda_el_destino(tmp_path, monkeypatch):
    ruta = archivo(tmp_path)

    async def subir_falso(ctx, opciones, ruta_):
        return True

    monkeypatch.setattr(subida, "subir_archivo", subir_falso)
    monkeypatch.setattr(subida, "guardar_registro", lambda r: None)
    registro = {}
    subidos = asyncio.run(subida.ejecutar_subidas(
        None, None, [ruta], registro, subida.OpcionesSubida(), ReporteProgreso(),
        clave_destino="me"))
    assert subidos == 1
    assert registro[clave_archivo(ruta, "me")]["destino"] == "me"
