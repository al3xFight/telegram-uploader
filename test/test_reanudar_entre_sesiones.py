"""Reanudación entre sesiones: el parcial se guarda en disco y se reutiliza."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon.errors import FilePartMissingError

from telegram_uploader import constantes, subida
from telegram_uploader.progreso import ReporteProgreso

TAM_PARTE = 512 * 1024
PARTES = 22
FILE_ID_VIEJO = 99


class ClienteFalso:
    def __init__(self):
        self.partes = []
        self.enviados = []

    async def __call__(self, peticion):
        self.partes.append(peticion.file_part)
        return True

    async def send_file(self, destino, file=None, **kwargs):
        self.enviados.append((destino, file, kwargs))
        return SimpleNamespace(id=1)

    async def upload_file(self, *args, **kwargs):
        return SimpleNamespace(id=1)


class ClienteRegistrador(ClienteFalso):
    def __init__(self):
        super().__init__()
        self.ids = set()

    async def __call__(self, peticion):
        self.ids.add(peticion.file_id)
        return await super().__call__(peticion)


class ClienteQueFallaSiempre(ClienteRegistrador):
    """Falla siempre en la parte indicada (deja el parcial guardado)."""

    def __init__(self, parte):
        super().__init__()
        self.parte = parte

    async def __call__(self, peticion):
        if peticion.file_part == self.parte:
            raise ConnectionError("corte simulado")
        return await super().__call__(peticion)


class ClienteQueFaltaUnaParte(ClienteRegistrador):
    """Al pedir la parte indicada, lanza FilePartMissingError (file_id caducado)."""

    def __init__(self, parte):
        super().__init__()
        self.parte = parte
        self.disparado = False

    async def __call__(self, peticion):
        if peticion.file_part == self.parte and not self.disparado:
            self.disparado = True
            raise FilePartMissingError(peticion.file_part)
        return await super().__call__(peticion)


class ClienteQueCancela(ClienteRegistrador):
    """En la parte indicada cancela la tarea (simula Detener)."""

    def __init__(self, parte):
        super().__init__()
        self.parte = parte

    async def __call__(self, peticion):
        if peticion.file_part == self.parte:
            raise asyncio.CancelledError()
        return await super().__call__(peticion)


def _archivo(tmp_path: Path, nombre: str = "grande.bin") -> Path:
    ruta = tmp_path / nombre
    ruta.write_bytes(b"\0" * (PARTES * TAM_PARTE))
    return ruta


async def _sin_espera(_segundos):
    return None


def _contexto(cliente, destino="destino"):
    return SimpleNamespace(
        client=cliente, destino=destino, clave_destino=destino,
        reporte=ReporteProgreso(),
        al_evento_archivo=None, pausa=None,
    )


def _subir(cliente, ruta, destino="destino", *, sin_espera=True):
    ctx = _contexto(cliente, destino)
    original_sleep = asyncio.sleep

    async def _correr():
        ctx.semaforo = asyncio.Semaphore(1)
        if sin_espera:
            subida.asyncio.sleep = _sin_espera
        try:
            return await subida.subir_archivo(
                ctx, subida.OpcionesSubida(chunks_paralelos=2), ruta)
        finally:
            subida.asyncio.sleep = original_sleep

    return asyncio.run(_correr())


def test_parcial_valido_reutiliza_file_id_y_solo_pide_pendientes(tmp_path, monkeypatch):
    monkeypatch.setattr(constantes, "PARCIALES_SUBIDA", str(tmp_path / "parciales.json"))
    monkeypatch.setattr(subida, "UMBRAL_ARCHIVO_GRANDE", 1)
    ruta = _archivo(tmp_path)

    cliente1 = ClienteQueFallaSiempre(parte=10)
    assert _subir(cliente1, ruta) is False
    parcial = subida.cargar_parcial(
        ruta, "destino", ruta.stat().st_size, int(ruta.stat().st_mtime))
    assert parcial is not None
    ya = set(parcial["completadas"])
    assert ya
    file_id_1 = parcial["file_id"]

    cliente2 = ClienteRegistrador()
    assert _subir(cliente2, ruta) is True
    assert not (set(cliente2.partes) & ya)
    assert cliente2.ids == {file_id_1}
    assert subida.cargar_parcial(
        ruta, "destino", ruta.stat().st_size, int(ruta.stat().st_mtime)) is None


def test_parcial_invalido_por_destino_empieza_de_cero(tmp_path, monkeypatch):
    monkeypatch.setattr(constantes, "PARCIALES_SUBIDA", str(tmp_path / "parciales.json"))
    monkeypatch.setattr(subida, "UMBRAL_ARCHIVO_GRANDE", 1)
    ruta = _archivo(tmp_path)
    estado = subida.EstadoSubida(file_id=FILE_ID_VIEJO, part_count=PARTES, completadas={0, 1, 2})
    subida.guardar_parcial(
        ruta, "otro_destino", estado, ruta.stat().st_size, int(ruta.stat().st_mtime))
    assert subida.cargar_parcial(
        ruta, "destino", ruta.stat().st_size, int(ruta.stat().st_mtime)) is None

    cliente = ClienteRegistrador()
    assert _subir(cliente, ruta, destino="destino") is True
    assert set(cliente.partes) == set(range(PARTES))
    assert FILE_ID_VIEJO not in cliente.ids


def test_exito_borra_el_parcial(tmp_path, monkeypatch):
    monkeypatch.setattr(constantes, "PARCIALES_SUBIDA", str(tmp_path / "parciales.json"))
    monkeypatch.setattr(subida, "UMBRAL_ARCHIVO_GRANDE", 1)
    ruta = _archivo(tmp_path)
    assert _subir(ClienteRegistrador(), ruta) is True
    assert subida.cargar_parcial(
        ruta, "destino", ruta.stat().st_size, int(ruta.stat().st_mtime)) is None


def test_file_part_missing_borra_parcial_y_reinicia(tmp_path, monkeypatch):
    monkeypatch.setattr(constantes, "PARCIALES_SUBIDA", str(tmp_path / "parciales.json"))
    monkeypatch.setattr(subida, "UMBRAL_ARCHIVO_GRANDE", 1)
    ruta = _archivo(tmp_path)
    cliente = ClienteQueFaltaUnaParte(parte=5)
    assert _subir(cliente, ruta) is True
    assert set(cliente.partes) == set(range(PARTES))
    assert subida.cargar_parcial(
        ruta, "destino", ruta.stat().st_size, int(ruta.stat().st_mtime)) is None


def test_cancelar_guarda_el_parcial(tmp_path, monkeypatch):
    monkeypatch.setattr(constantes, "PARCIALES_SUBIDA", str(tmp_path / "parciales.json"))
    monkeypatch.setattr(subida, "UMBRAL_ARCHIVO_GRANDE", 1)
    ruta = _archivo(tmp_path)
    with pytest.raises(asyncio.CancelledError):
        _subir(ClienteQueCancela(parte=5), ruta)
    parcial = subida.cargar_parcial(
        ruta, "destino", ruta.stat().st_size, int(ruta.stat().st_mtime))
    assert parcial is not None
    assert parcial["completadas"]


def test_throttle_no_guarda_cada_parte(tmp_path, monkeypatch):
    monkeypatch.setattr(constantes, "PARCIALES_SUBIDA", str(tmp_path / "parciales.json"))
    monkeypatch.setattr(subida, "UMBRAL_ARCHIVO_GRANDE", 1)
    ruta = _archivo(tmp_path)
    monkeypatch.setattr(subida, "_GUARDAR_CADA_PARTES", 10_000)
    monkeypatch.setattr(subida, "_GUARDAR_CADA_SEG", 10_000.0)
    llamadas = []
    original = subida.guardar_parcial

    def _contar(*args, **kwargs):
        llamadas.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(subida, "guardar_parcial", _contar)
    assert _subir(ClienteRegistrador(), ruta) is True
    assert len(llamadas) < PARTES
