"""Fotos de miembros en segundo plano y fusión de fotos en la lista."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

from telegram_uploader.gui_modelo import aplicar_fotos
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


def test_fotos_de_miembros_llegan_despues_de_la_lista(tmp_path):
    cliente = _Cliente([_dialogo(-1, "M1"), _dialogo(-2, "Mio", creator=True), _dialogo(-3, "M3")])
    eventos = []
    resultado = asyncio.run(listar_destinos(
        cliente, incluir_miembro=True, carpeta_fotos=tmp_path, fotos_solo_admin=True,
        al_listo=lambda lista: eventos.append(("listo", [(d.id, d.foto is not None) for d in lista])),
        al_fotos=lambda mapa: eventos.append(("fotos", sorted(mapa))),
    ))
    assert eventos[0] == ("listo", [(-2, True), (-1, False), (-3, False)])
    assert eventos[1] == ("fotos", [-3, -1])
    assert all(d.foto for d in resultado)


def test_sin_al_fotos_los_miembros_siguen_sin_foto(tmp_path):
    cliente = _Cliente([_dialogo(-1, "M1"), _dialogo(-2, "Mio", creator=True)])
    resultado = asyncio.run(listar_destinos(
        cliente, incluir_miembro=True, carpeta_fotos=tmp_path, fotos_solo_admin=True))
    assert [d.foto is not None for d in resultado] == [True, False]


def test_aplicar_fotos_no_muta_y_conserva_las_existentes():
    base = [Destino(-1, "A", "grupo", foto="a.jpg"), Destino(-2, "B", "grupo")]
    nueva = aplicar_fotos(base, {-2: "b.jpg"})
    assert [d.foto for d in nueva] == ["a.jpg", "b.jpg"]
    assert base[1].foto is None
