"""Información extra de los destinos: público/privado, foro y creador."""
import asyncio
from types import SimpleNamespace

from telegram_uploader.gui_modelo import etiquetas_destino
from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import Destino, listar_destinos


def _dialogo(id_, titulo, **extra):
    base = {"left": False, "deactivated": False, "creator": False, "broadcast": False,
            "admin_rights": None, "banned_rights": None, "default_banned_rights": None}
    entidad = SimpleNamespace(**{**base, **extra})
    return SimpleNamespace(id=id_, title=titulo, is_channel=False, is_group=True, entity=entidad)


class _Cliente:
    def __init__(self, dialogos):
        self.dialogos = dialogos

    async def iter_dialogs(self, limit=None):
        for d in self.dialogos:
            yield d


def test_destino_lee_publico_foro_y_creador():
    cliente = _Cliente([
        _dialogo(-1, "Publico", creator=True, username="mi_canal"),
        _dialogo(-2, "Foro", creator=True, forum=True),
    ])
    a, b = asyncio.run(listar_destinos(cliente))
    assert (a.publico, a.foro, a.creador) == (True, False, True)
    assert (b.publico, b.foro, b.creador) == (False, True, True)


def test_etiquetas_orden_y_contenido():
    assert etiquetas_destino(Destino(-1, "A", "canal", publico=True)) == ["gui_dest_et_publico"]
    assert etiquetas_destino(Destino(-1, "A", "grupo")) == ["gui_dest_et_privado"]
    todo = Destino(-1, "A", "grupo", foro=True, publico=True, creador=True)
    assert etiquetas_destino(todo) == ["gui_dest_et_foro", "gui_dest_et_publico", "gui_dest_et_creador"]


def test_claves_existen_en_ambos_idiomas():
    for idioma in ("es", "en"):
        for clave in ("gui_dest_et_foro", "gui_dest_et_publico", "gui_dest_et_privado", "gui_dest_et_creador"):
            assert STRINGS[idioma].get(clave), (idioma, clave)
