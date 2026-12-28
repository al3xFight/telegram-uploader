"""Destinos: lista, permisos, verificación y temas de foro."""
import asyncio
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from telethon.errors import RPCError
from telethon.tl.functions.messages import GetForumTopicsRequest

from .errores import ErrorDeUso
from .subida import resolver_canal


@dataclass(frozen=True)
class Destino:
    """Canal o grupo donde la cuenta puede publicar."""

    id: int
    titulo: str
    tipo: str  # "canal" o "grupo"
    foto: str | None = None  # ruta de la foto de perfil descargada, si hay
    admin: bool = False  # la cuenta es creadora o administradora
    publico: bool = False  # tiene @usuario público
    foro: bool = False  # grupo con temas
    creador: bool = False  # la cuenta lo creó


FOTOS_SIMULTANEAS = 6


DERECHOS_QUE_BLOQUEAN = ("send_messages", "send_media")


def _bloquea_subir(derechos) -> bool:
    return derechos is not None and any(getattr(derechos, n, False) for n in DERECHOS_QUE_BLOQUEAN)


def _puede_publicar(entidad, incluir_miembro: bool = False) -> bool:
    """Creador o administrador con permiso; con incluir_miembro, también grupos sin bloqueo."""
    if getattr(entidad, "left", False) or getattr(entidad, "deactivated", False):
        return False
    if getattr(entidad, "creator", False):
        return True
    es_canal = bool(getattr(entidad, "broadcast", False))
    admin = getattr(entidad, "admin_rights", None)
    if admin is not None:
        return bool(getattr(admin, "post_messages", False)) if es_canal else True
    if es_canal or not incluir_miembro:
        return False
    return not (_bloquea_subir(getattr(entidad, "banned_rights", None))
                or _bloquea_subir(getattr(entidad, "default_banned_rights", None)))


def _es_administrador(entidad) -> bool:
    """True si la cuenta es creadora o tiene derechos de administrador en la entidad."""
    return bool(getattr(entidad, "creator", False)) or getattr(entidad, "admin_rights", None) is not None


def _destino_de(dialogo, tipo: str) -> Destino:
    entidad = dialogo.entity
    return Destino(
        dialogo.id, dialogo.title or "", tipo, admin=_es_administrador(entidad),
        publico=bool(getattr(entidad, "username", None)),
        foro=bool(getattr(entidad, "forum", False)),
        creador=bool(getattr(entidad, "creator", False)),
    )


def carpeta_fotos_destinos() -> Path:
    """Carpeta temporal donde se guardan las fotos de los canales y grupos."""
    return Path(tempfile.gettempdir()) / "telegram_uploader_fotos"


async def _descargar_foto(client, entidad, ruta: Path, semaforo) -> str | None:
    if await asyncio.to_thread(ruta.exists):
        return str(ruta)
    async with semaforo:
        try:
            resultado = await client.download_profile_photo(entidad, file=str(ruta), download_big=False)
        except (RPCError, OSError):
            return None
    return str(resultado) if resultado else None


@dataclass(frozen=True)
class OpcionesDestinos:
    """Ajustes de listar_destinos."""

    limite: int | None = None
    incluir_miembro: bool = False
    carpeta_fotos: object = None
    fotos_solo_admin: bool = False
    al_listo: object = None
    al_fotos: object = None


async def _con_fotos(client, encontrados: list, carpeta: Path, solo_admin: bool = False) -> list:
    await asyncio.to_thread(carpeta.mkdir, parents=True, exist_ok=True)
    semaforo = asyncio.Semaphore(FOTOS_SIMULTANEAS)

    async def foto(destino, entidad):
        if solo_admin and not destino.admin:
            return None
        return await _descargar_foto(client, entidad, carpeta / f"{abs(destino.id)}.jpg", semaforo)

    fotos = await asyncio.gather(*(foto(destino, entidad) for destino, entidad in encontrados))
    return [replace(destino, foto=foto) for (destino, _e), foto in zip(encontrados, fotos, strict=True)]


async def _fotos_en_lotes(client, pendientes: list, carpeta: Path, al_fotos, lote: int = 40) -> dict:
    """Descarga las fotos pendientes por lotes y avisa tras cada uno. Devuelve {id: ruta}."""
    semaforo = asyncio.Semaphore(FOTOS_SIMULTANEAS)
    todas: dict = {}
    for i in range(0, len(pendientes), lote):
        grupo = pendientes[i:i + lote]
        fotos = await asyncio.gather(*(
            _descargar_foto(client, entidad, carpeta / f"{abs(destino.id)}.jpg", semaforo)
            for destino, entidad in grupo
        ))
        nuevas = {d.id: f for (d, _e), f in zip(grupo, fotos, strict=True) if f}
        todas.update(nuevas)
        if nuevas:
            al_fotos(nuevas)
    return todas


async def listar_destinos(client, opciones: OpcionesDestinos | None = None, **ajustes) -> list:
    """Canales y grupos donde se puede publicar. Lanza ErrorDeUso si Telegram falla.

    Con limite=None recorre todos los diálogos (el filtro se aplica antes de cortar).
    Los destinos donde se es creador o administrador salen primero.
    Acepta un OpcionesDestinos o sus campos como argumentos con nombre.
    """
    op = opciones or OpcionesDestinos(**ajustes)
    limite, incluir_miembro = op.limite, op.incluir_miembro
    carpeta_fotos, fotos_solo_admin = op.carpeta_fotos, op.fotos_solo_admin
    al_listo, al_fotos = op.al_listo, op.al_fotos
    encontrados = []
    try:
        async for d in client.iter_dialogs(limit=limite):
            if not (d.is_channel or d.is_group) or not _puede_publicar(d.entity, incluir_miembro):
                continue
            tipo = "canal" if getattr(d.entity, "broadcast", False) else "grupo"
            encontrados.append((_destino_de(d, tipo), d.entity))
    except RPCError as e:
        raise ErrorDeUso("err_destinos", error=e) from e
    encontrados.sort(key=lambda par: not _es_administrador(par[1]))
    if carpeta_fotos is None:
        return [destino for destino, _e in encontrados]
    carpeta = Path(carpeta_fotos)
    con_foto = await _con_fotos(client, encontrados, carpeta, fotos_solo_admin)
    if al_listo is not None:
        al_listo(con_foto)
    if fotos_solo_admin and al_fotos is not None:
        pendientes = [(d, e) for d, e in encontrados if not d.admin]
        extra = await _fotos_en_lotes(client, pendientes, carpeta, al_fotos)
        con_foto = [replace(d, foto=extra.get(d.id, d.foto)) for d in con_foto]
    return con_foto


DERECHOS_SUBIDA = ("send_messages", "send_media", "send_docs", "send_videos")


@dataclass(frozen=True)
class VerificacionDestino:
    """Resultado de comprobar si se puede subir a un destino."""

    estado: str  # "ok", "sin_permiso" o "no_comprobado"
    clave: str = ""  # clave de i18n del motivo o la nota, si hay


def _bloquea_archivos(derechos) -> bool:
    return derechos is not None and any(getattr(derechos, n, False) for n in DERECHOS_SUBIDA)


def motivo_sin_permiso(entidad) -> str | None:  # noqa: PLR0911 - una regla por cada motivo
    """Clave de i18n de por qué no se puede subir a esta entidad, o None si se puede.

    Usa los datos de la propia entidad (creador, administrador y derechos bloqueados),
    que son fiables; get_permissions no lo es en Telethon 1.45.0.
    """
    if getattr(entidad, "left", False) or getattr(entidad, "deactivated", False):
        return "gui_dest_perm_salido"
    if getattr(entidad, "creator", False):
        return None
    es_canal = bool(getattr(entidad, "broadcast", False))
    admin = getattr(entidad, "admin_rights", None)
    if admin is not None:
        if es_canal and not getattr(admin, "post_messages", False):
            return "gui_dest_perm_canal_sin_publicar"
        return None
    if es_canal:
        return "gui_dest_perm_canal_admin"
    if _bloquea_archivos(getattr(entidad, "banned_rights", None)):
        return "gui_dest_perm_restringido"
    if _bloquea_archivos(getattr(entidad, "default_banned_rights", None)):
        return "gui_dest_perm_grupo_bloquea"
    return None


async def verificar_destino(client, valor) -> VerificacionDestino:
    """Comprueba si se puede subir al destino, sin enviar ningún mensaje."""
    if str(valor).strip().lower() == "me":
        return VerificacionDestino("ok")
    try:
        entidad = await client.get_entity(resolver_canal(valor))
    except (ValueError, RPCError, OSError):
        return VerificacionDestino("no_comprobado", "gui_dest_perm_no_comprobado")
    motivo = motivo_sin_permiso(entidad)
    if motivo:
        return VerificacionDestino("sin_permiso", motivo)
    if getattr(entidad, "forum", False):
        return VerificacionDestino("ok", "gui_dest_perm_foro")
    return VerificacionDestino("ok")


@dataclass(frozen=True)
class TemaForo:
    """Tema de un grupo con foros."""

    id: int
    titulo: str
    cerrado: bool = False


async def listar_temas(client, entidad) -> list:
    """Temas de un foro, sin los eliminados y ordenados por ID. Lanza ErrorDeUso si Telegram falla."""
    try:
        peer = await client.get_input_entity(entidad)
        respuesta = await client(GetForumTopicsRequest(
            peer=peer, offset_date=None, offset_id=0, offset_topic=0, limit=100))
    except (RPCError, OSError, ValueError) as e:
        raise ErrorDeUso("err_temas", error=e) from e
    temas = [
        TemaForo(t.id, t.title, bool(getattr(t, "closed", False)))
        for t in respuesta.topics if getattr(t, "title", None)
    ]
    return sorted(temas, key=lambda tema: tema.id)


async def temas_de_destino(client, valor) -> list:
    """Temas del foro indicado, con un cliente ya conectado. Lanza ErrorDeUso si falla."""
    try:
        entidad = await client.get_entity(resolver_canal(valor))
    except (ValueError, RPCError, OSError) as e:
        raise ErrorDeUso("err_temas", error=e) from e
    return await listar_temas(client, entidad)


async def crear_tema(client, valor, titulo: str) -> int:
    """Crea un tema en un foro y devuelve su id. Lanza ErrorDeUso si falla."""
    from telethon.tl.functions.messages import CreateForumTopicRequest

    nombre = str(titulo or "").strip()
    if not nombre:
        raise ErrorDeUso("err_crear_tema", error="título vacío")
    try:
        entidad = await client.get_entity(resolver_canal(valor))
        resultado = await client(CreateForumTopicRequest(peer=entidad, title=nombre))
    except (ValueError, RPCError, OSError) as e:
        raise ErrorDeUso("err_crear_tema", error=e) from e
    for u in getattr(resultado, "updates", []) or []:
        if isinstance(getattr(u, "id", None), int):
            return u.id
        mensaje = getattr(u, "message", None)
        if mensaje is not None and isinstance(getattr(mensaje, "id", None), int):
            return mensaje.id
    raise ErrorDeUso("err_crear_tema", error="sin id")


async def completar_destino_manual(client, destino) -> Destino:
    """Completa un destino escrito a mano con su nombre real y si es foro. Si falla, lo devuelve igual."""
    try:
        entidad = await client.get_entity(resolver_canal(str(destino.id)))
    except (ValueError, RPCError, OSError):
        return destino
    return replace(
        destino,
        titulo=getattr(entidad, "title", None) or destino.titulo,
        foro=bool(getattr(entidad, "forum", False)),
        publico=bool(getattr(entidad, "username", None)),
    )
