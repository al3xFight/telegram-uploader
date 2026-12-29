"""Lista de canales y grupos donde se puede publicar (cliente falso, sin red)."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon.errors import RPCError

from telegram_uploader.errores import ErrorDeUso
from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import listar_destinos

ADMIN_OK = SimpleNamespace(post_messages=True)
ADMIN_SIN_PUBLICAR = SimpleNamespace(post_messages=False)


def dialogo(id_, titulo, *, canal=False, grupo=False, broadcast=False, creator=False,
            admin=None, bans=None, propios=None, left=False, deactivated=False):
    entidad = SimpleNamespace(broadcast=broadcast, creator=creator, admin_rights=admin,
                              default_banned_rights=bans, banned_rights=propios,
                              left=left, deactivated=deactivated)
    return SimpleNamespace(id=id_, title=titulo, is_channel=canal, is_group=grupo, entity=entidad)


class ClienteFalso:
    def __init__(self, dialogos, error=None, sin_foto=False, falla_foto=False):
        self.dialogos = dialogos
        self.error = error
        self.sin_foto = sin_foto
        self.falla_foto = falla_foto
        self.eventos = []

    async def iter_dialogs(self, limit=None):
        if self.error:
            raise self.error
        for d in self.dialogos:
            yield d

    async def download_profile_photo(self, entidad, file=None, download_big=False):
        if self.falla_foto:
            raise OSError("disco lleno")
        if self.sin_foto:
            return None
        Path(file).write_bytes(b"jpg")
        return file

    async def connect(self):
        self.eventos.append("connect")

    async def disconnect(self):
        self.eventos.append("disconnect")


def correr(c):
    return asyncio.run(c)


def ids(destinos):
    return [d.id for d in destinos]


def test_canal_propio_y_canal_ajeno():
    cliente = ClienteFalso([
        dialogo(-1001, "Mio", canal=True, broadcast=True, creator=True),
        dialogo(-1002, "Ajeno", canal=True, broadcast=True),
    ])
    destinos = correr(listar_destinos(cliente))
    assert [(d.id, d.titulo, d.tipo) for d in destinos] == [(-1001, "Mio", "canal")]


def test_canal_con_admin_solo_si_puede_publicar():
    cliente = ClienteFalso([
        dialogo(-1, "A", canal=True, broadcast=True, admin=ADMIN_OK),
        dialogo(-2, "B", canal=True, broadcast=True, admin=ADMIN_SIN_PUBLICAR),
    ])
    assert ids(correr(listar_destinos(cliente))) == [-1]
    assert ids(correr(listar_destinos(cliente, incluir_miembro=True))) == [-1]


def test_por_defecto_solo_grupos_donde_se_administra():
    cliente = ClienteFalso([
        dialogo(-10, "Mio", grupo=True, creator=True),
        dialogo(-11, "Admin", grupo=True, admin=SimpleNamespace()),
        dialogo(-12, "Miembro", grupo=True),
    ])
    assert ids(correr(listar_destinos(cliente))) == [-10, -11]


def test_incluir_miembro_agrega_grupos_donde_se_puede_subir():
    cliente = ClienteFalso([
        dialogo(-12, "Miembro", grupo=True),
        dialogo(-13, "SinTexto", grupo=True, bans=SimpleNamespace(send_messages=True)),
        dialogo(-14, "SinMedios", grupo=True, bans=SimpleNamespace(send_media=True)),
        dialogo(-15, "RestringidoATi", grupo=True, propios=SimpleNamespace(send_media=True)),
        dialogo(-16, "ConDerechos", grupo=True, bans=SimpleNamespace(send_media=False)),
    ])
    assert ids(correr(listar_destinos(cliente, incluir_miembro=True))) == [-12, -16]


def test_chats_abandonados_o_desactivados_no_aparecen():
    cliente = ClienteFalso([
        dialogo(-20, "Dejado", grupo=True, creator=True, left=True),
        dialogo(-21, "Muerto", grupo=True, creator=True, deactivated=True),
    ])
    assert correr(listar_destinos(cliente, incluir_miembro=True)) == []


def test_chats_privados_no_aparecen():
    privado = SimpleNamespace(id=5, title="Ana", is_channel=False, is_group=False,
                              entity=SimpleNamespace())
    assert correr(listar_destinos(ClienteFalso([privado]))) == []


def test_error_de_telegram_es_error_de_uso():
    with pytest.raises(ErrorDeUso) as exc:
        correr(listar_destinos(ClienteFalso([], error=RPCError(request=None, message="x"))))
    assert exc.value.clave == "err_destinos"


def test_fotos_se_descargan_si_se_pide_carpeta(tmp_path):
    cliente = ClienteFalso([dialogo(-1001, "Mio", canal=True, broadcast=True, creator=True)])
    destinos = correr(listar_destinos(cliente, carpeta_fotos=tmp_path))
    assert destinos[0].foto == str(tmp_path / "1001.jpg")
    assert Path(destinos[0].foto).is_file()


def test_sin_carpeta_no_hay_fotos():
    cliente = ClienteFalso([dialogo(-1001, "Mio", canal=True, broadcast=True, creator=True)])
    assert correr(listar_destinos(cliente))[0].foto is None


def test_sin_foto_o_con_fallo_queda_en_none(tmp_path):
    base = [dialogo(-1001, "Mio", canal=True, broadcast=True, creator=True)]
    assert correr(listar_destinos(ClienteFalso(base, sin_foto=True), carpeta_fotos=tmp_path))[0].foto is None
    assert correr(listar_destinos(ClienteFalso(base, falla_foto=True), carpeta_fotos=tmp_path))[0].foto is None


def test_textos_en_ambos_idiomas():
    for clave in ("err_destinos", "gui_dest_incluir_miembro"):
        assert STRINGS["es"].get(clave), clave
        assert STRINGS["en"].get(clave), clave


class _ClienteMuchos:
    def __init__(self, dialogos):
        self.dialogos = dialogos

    async def iter_dialogs(self, limit=None):
        for i, d in enumerate(self.dialogos):
            if limit is not None and i >= limit:
                return
            yield d


def _dialogo_simple(id_, titulo, admin=False):
    entidad = SimpleNamespace(
        left=False, deactivated=False, creator=admin, broadcast=False,
        admin_rights=None, banned_rights=None, default_banned_rights=None,
    )
    return SimpleNamespace(id=id_, title=titulo, is_channel=False, is_group=True, entity=entidad)


def test_sin_limite_encuentra_administrador_entre_muchos_chats():
    dialogos = [_dialogo_simple(-i, f"Chat {i}") for i in range(1, 451)]
    dialogos.append(_dialogo_simple(-1000, "Mio", admin=True))
    resultado = asyncio.run(listar_destinos(_ClienteMuchos(dialogos)))
    assert [d.id for d in resultado] == [-1000]


def test_administrador_aparece_antes_que_miembro():
    dialogos = [_dialogo_simple(-1, "Miembro"), _dialogo_simple(-2, "Mio", admin=True)]
    resultado = asyncio.run(listar_destinos(_ClienteMuchos(dialogos), incluir_miembro=True))
    assert [d.id for d in resultado] == [-2, -1]
