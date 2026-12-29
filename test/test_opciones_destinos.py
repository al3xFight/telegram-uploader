"""OpcionesDestinos: agrupa los ajustes de listar_destinos (cliente falso)."""
import asyncio
from types import SimpleNamespace

import pytest

from telegram_uploader.servicio import OpcionesDestinos, listar_destinos


class _Cliente:
    def __init__(self, dialogos):
        self.dialogos = dialogos

    async def iter_dialogs(self, limit=None):
        for d in self.dialogos:
            yield d


def _dialogo(id_, creator=False):
    entidad = SimpleNamespace(left=False, deactivated=False, creator=creator, broadcast=False,
                              admin_rights=None, banned_rights=None, default_banned_rights=None)
    return SimpleNamespace(id=id_, title="T", is_channel=False, is_group=True, entity=entidad)


def test_valores_por_defecto():
    o = OpcionesDestinos()
    assert (o.limite, o.incluir_miembro, o.carpeta_fotos, o.fotos_solo_admin) == (None, False, None, False)
    assert o.al_listo is None and o.al_fotos is None


def test_acepta_objeto_de_opciones():
    cliente = _Cliente([_dialogo(-1), _dialogo(-2, creator=True)])
    r = asyncio.run(listar_destinos(cliente, OpcionesDestinos(incluir_miembro=True)))
    assert [d.id for d in r] == [-2, -1]


def test_acepta_argumentos_con_nombre():
    cliente = _Cliente([_dialogo(-1), _dialogo(-2, creator=True)])
    assert [d.id for d in asyncio.run(listar_destinos(cliente, incluir_miembro=True))] == [-2, -1]


def test_argumento_desconocido_falla():
    with pytest.raises(TypeError):
        asyncio.run(listar_destinos(_Cliente([]), inventado=1))