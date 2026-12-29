"""Comprobación de permisos de subida sobre la entidad (cliente falso, sin red)."""
import asyncio
from types import SimpleNamespace

from telethon.errors import RPCError

from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import (
    motivo_sin_permiso,
    verificar_destino,
)

CLAVES = (
    "gui_dest_perm_checking", "gui_dest_perm_ok", "gui_dest_perm_foro",
    "gui_dest_perm_no_comprobado", "gui_dest_perm_salido", "gui_dest_perm_canal_admin",
    "gui_dest_perm_canal_sin_publicar", "gui_dest_perm_restringido", "gui_dest_perm_grupo_bloquea",
)


def ent(**kw):
    base = dict(creator=False, left=False, deactivated=False, broadcast=False, forum=False,
                admin_rights=None, banned_rights=None, default_banned_rights=None)
    base.update(kw)
    return SimpleNamespace(**base)


class ClienteFalso:
    def __init__(self, entidad=None, error=None, error_conexion=None):
        self.entidad = entidad
        self.error = error
        self.error_conexion = error_conexion
        self.pedidos = []
        self.eventos = []

    async def get_entity(self, valor):
        self.pedidos.append(valor)
        if self.error:
            raise self.error
        return self.entidad

    async def connect(self):
        if self.error_conexion:
            raise self.error_conexion
        self.eventos.append("connect")

    async def disconnect(self):
        self.eventos.append("disconnect")


def correr(c):
    return asyncio.run(c)


def test_creador_puede():
    assert motivo_sin_permiso(ent(creator=True, broadcast=True)) is None


def test_canal_sin_ser_admin():
    assert motivo_sin_permiso(ent(broadcast=True)) == "gui_dest_perm_canal_admin"


def test_admin_de_canal_con_y_sin_permiso_de_publicar():
    assert motivo_sin_permiso(ent(broadcast=True, admin_rights=SimpleNamespace(post_messages=True))) is None
    assert (motivo_sin_permiso(ent(broadcast=True, admin_rights=SimpleNamespace(post_messages=False)))
            == "gui_dest_perm_canal_sin_publicar")


def test_grupo_libre_y_grupo_que_bloquea():
    assert motivo_sin_permiso(ent(default_banned_rights=SimpleNamespace(send_media=False))) is None
    for derecho in ("send_messages", "send_media", "send_docs", "send_videos"):
        bloqueo = SimpleNamespace(**{derecho: True})
        assert motivo_sin_permiso(ent(default_banned_rights=bloqueo)) == "gui_dest_perm_grupo_bloquea", derecho


def test_restriccion_personal():
    assert (motivo_sin_permiso(ent(banned_rights=SimpleNamespace(send_videos=True)))
            == "gui_dest_perm_restringido")


def test_chat_abandonado_o_desactivado():
    assert motivo_sin_permiso(ent(creator=True, left=True)) == "gui_dest_perm_salido"
    assert motivo_sin_permiso(ent(creator=True, deactivated=True)) == "gui_dest_perm_salido"


def test_me_pasa_sin_consultar():
    cliente = ClienteFalso()
    r = correr(verificar_destino(cliente, " ME "))
    assert r.estado == "ok" and cliente.pedidos == []


def test_resultado_ok_y_sin_permiso():
    assert correr(verificar_destino(ClienteFalso(ent(creator=True)), "-1001")).estado == "ok"
    r = correr(verificar_destino(ClienteFalso(ent(broadcast=True)), "-1001"))
    assert (r.estado, r.clave) == ("sin_permiso", "gui_dest_perm_canal_admin")


def test_id_se_convierte_a_entero():
    cliente = ClienteFalso(ent(creator=True))
    correr(verificar_destino(cliente, "-1001"))
    assert cliente.pedidos == [-1001]


def test_foro_pasa_con_nota():
    r = correr(verificar_destino(ClienteFalso(ent(forum=True)), "-1001"))
    assert (r.estado, r.clave) == ("ok", "gui_dest_perm_foro")


def test_no_se_pudo_resolver_o_falla_telegram():
    for error in (ValueError("x"), RPCError(request=None, message="x"), OSError("red")):
        r = correr(verificar_destino(ClienteFalso(error=error), "@x"))
        assert (r.estado, r.clave) == ("no_comprobado", "gui_dest_perm_no_comprobado")


def test_textos_en_ambos_idiomas():
    for clave in CLAVES:
        assert STRINGS["es"].get(clave), clave
        assert STRINGS["en"].get(clave), clave
