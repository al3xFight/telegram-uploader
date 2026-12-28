"""Marca de administrador, filtro por rol y fotos solo de administradores (cliente falso)."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

from telegram_uploader.gui_modelo import filtrar_por_rol
from telegram_uploader.servicio import Destino, listar_destinos


def _dialogo(id_, titulo, creator=False):
    entidad = SimpleNamespace(left=False, deactivated=False, creator=creator, broadcast=False,
                              admin_rights=None, banned_rights=None, default_banned_rights=None)
    return SimpleNamespace(id=id_, title=titulo, is_channel=False, is_group=True, entity=entidad)


class _Cliente:
    def __init__(self, dialogos):
        self.dialogos = dialogos

    async def iter_dialogs(self, limit=None):
        for d in self.dialogos:
            yield d

    async def download_profile_photo(self, entidad, file=None, download_big=False):
        Path(file).write_bytes(b"jpg")
        return file


def _listar(tmp_path, **extra):
    cliente = _Cliente([_dialogo(-1, "Miembro"), _dialogo(-2, "Mio", creator=True)])
    return asyncio.run(listar_destinos(cliente, incluir_miembro=True, carpeta_fotos=tmp_path, **extra))


def test_destino_marca_si_es_administrador(tmp_path):
    assert [(d.id, d.admin) for d in _listar(tmp_path)] == [(-2, True), (-1, False)]


def test_fotos_solo_de_administradores(tmp_path):
    resultado = _listar(tmp_path, fotos_solo_admin=True)
    assert [d.foto is not None for d in resultado] == [True, False]


def test_por_defecto_todos_tienen_foto(tmp_path):
    assert all(d.foto for d in _listar(tmp_path))


def test_filtrar_por_rol():
    destinos = [Destino(-1, "A", "grupo", admin=True), Destino(-2, "B", "grupo")]
    assert [d.id for d in filtrar_por_rol(destinos, False)] == [-1]
    assert [d.id for d in filtrar_por_rol(destinos, True)] == [-1, -2]
