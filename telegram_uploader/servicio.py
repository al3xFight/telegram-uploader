"""Flujo completo de subida, sin depender de la consola.

Lo usan tanto la línea de comandos como la interfaz gráfica: cada una prepara
una Solicitud, elige su reportero de progreso y, si quiere, sus funciones de login.
"""
import asyncio
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable

from telethon.errors import (
    ApiIdInvalidError,
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    RPCError,
    SessionPasswordNeededError,
)
from telethon.tl.functions.account import GetPasswordRequest
from telethon.tl.functions.messages import GetForumTopicsRequest

from .consola import log
from .errores import ErrorDeUso
from .i18n import t
from .medios import (
    LIMITE_GRATIS,
    LIMITE_PREMIUM,
    aplicar_limite,
    clasificar_archivos,
    encontrar_archivos,
    obtener_timestamp_orden,
    ordenar_archivos,
    tipo_de_archivo,
)
from .progreso import ReporteProgreso
from .registro import cargar_registro, normalizar_destino, ya_subido
from .subida import (
    OpcionesSubida,
    crear_cliente,
    ejecutar_subidas,
    resolver_canal,
    resolver_destino,
)


@dataclass(frozen=True)
class Solicitud:
    """Qué se va a subir y con qué cuenta."""

    api_id: int
    api_hash: str
    canal: str
    carpeta: Path
    solo_videos: bool
    opciones: OpcionesSubida
    tipos: frozenset | None = None  # si se indica, tiene prioridad sobre solo_videos
    orden: str = "fecha"
    descendente: bool = False
    limite: int | None = None
    archivos: tuple[Path, ...] | None = None


@dataclass(frozen=True)
class CallbacksLogin:
    """Funciones que Telethon llama para pedir teléfono, código y contraseña de 2FA."""

    telefono: Callable
    codigo: Callable
    contrasena: Callable

    def para_telethon(self) -> dict:
        return {"phone": self.telefono, "code_callback": self.codigo,
                "password": self.contrasena}

INTENTOS_QR = 5  # cuántos QR se muestran antes de rendirse
ESPERA_QR = 30  # segundos que se espera el escaneo de cada QR
INTENTOS_CONTRASENA_QR = 3


@dataclass(frozen=True)
class LoginQR:
    """Funciones para iniciar sesión escaneando un QR desde otro dispositivo de Telegram.

    `mostrar_qr(url)` muestra el QR (se llama de nuevo cada vez que se renueva) y
    `contrasena()` pide la contraseña de dos pasos. Ambas son asíncronas.
    """

    mostrar_qr: Callable
    contrasena: Callable


async def _firmar_con_contrasena(client, login: LoginQR) -> None:
    """Pide la contraseña de dos pasos, hasta INTENTOS_CONTRASENA_QR veces."""
    for _ in range(INTENTOS_CONTRASENA_QR):
        try:
            await client.sign_in(password=await login.contrasena())
        except PasswordHashInvalidError:
            log.warning(t("log_qr_contrasena_invalida"), extra={"tipo": "warn"})
        else:
            return
    raise ErrorDeUso("err_qr_contrasena")


async def iniciar_sesion_qr(client, login: LoginQR) -> None:
    """Inicia sesión con un QR: lo muestra, lo renueva si caduca y pide la 2FA si hace falta.

    Lanza ErrorDeUso si nadie lo escanea tras INTENTOS_QR QR o si la contraseña de dos
    pasos falla. Ni la URL del QR ni la contraseña se escriben en el registro.
    """
    qr = await client.qr_login()
    for _ in range(INTENTOS_QR):
        await login.mostrar_qr(qr.url)
        try:
            await qr.wait(ESPERA_QR)
        except asyncio.TimeoutError:
            await qr.recreate()
        except SessionPasswordNeededError:
            await _firmar_con_contrasena(client, login)
            return
        else:
            return
    raise ErrorDeUso("err_qr_expirado")


async def _iniciar_sesion(client, login: CallbacksLogin | LoginQR | None) -> None:
    """Con LoginQR y sin sesión guardada usa el QR; en cualquier otro caso, el código."""
    if isinstance(login, LoginQR):
        await client.connect()
        if not await client.is_user_authorized():
            await iniciar_sesion_qr(client, login)
        return
    await client.start(**(login.para_telethon() if login else {}))

@dataclass(frozen=True)
class ResultadoSubida:
    encontrados: int = 0
    pendientes: int = 0
    subidos: int = 0
    omitidos: list = field(default_factory=list)
    premium: bool = False


def buscar_pendientes(  # noqa: PLR0913, PLR0917
    carpeta: Path, solo_videos: bool, registro: dict, destino="", tipos=None,
    orden: str = "fecha", descendente: bool = False, limite=None,
):
    """Devuelve (todos_los_archivos, pendientes para ese destino), ordenados según el criterio."""
    archivos = list(encontrar_archivos(carpeta, solo_videos=solo_videos, tipos=tipos))
    archivos = ordenar_archivos(archivos, orden, descendente)
    pendientes = [a for a in archivos if not ya_subido(registro, a, destino)]
    return archivos, aplicar_limite(pendientes, limite)


async def ejecutar_servicio(solicitud: Solicitud, reporte: ReporteProgreso,  # noqa: C901, PLR0912, PLR0915
                            login: CallbacksLogin | LoginQR | None = None,
                            *, al_evento_archivo=None, pausa=None) -> ResultadoSubida:
    """Busca los pendientes, inicia sesión, sube y devuelve cuántos se subieron.

    Sin `login`, Telethon pide teléfono y código por consola, como siempre. Con
    `LoginQR` se inicia sesión escaneando un QR, solo si no hay una sesión guardada.
    """
    registro = cargar_registro()
    clave_destino = clave_destino_de(solicitud.canal, solicitud.opciones.tema_id)
    if solicitud.archivos is not None:
        archivos = list(solicitud.archivos)
        pendientes = []
        for ruta in archivos:
            if ya_subido(registro, ruta, clave_destino):
                log.warning(t("log_skip_uploaded", nombre=ruta.name), extra={"tipo": "warn"})
            else:
                pendientes.append(ruta)
    else:
        archivos, pendientes = buscar_pendientes(
            solicitud.carpeta, solicitud.solo_videos, registro, clave_destino, solicitud.tipos,
            solicitud.orden, solicitud.descendente, solicitud.limite)
    log.info(t("log_found_files", n=len(archivos)), extra={"tipo": "info"})
    log.info(t("log_pending_files", n=len(pendientes)), extra={"tipo": "info"})
    omitidos = []
    _premium = False
    if not pendientes:
        log.info(t("log_nothing_new"), extra={"tipo": "info"})
        return ResultadoSubida(len(archivos), 0, 0, omitidos, _premium)

    client = crear_cliente(solicitud.api_id, solicitud.api_hash)
    subidos = 0
    try:
        await _iniciar_sesion(client, login)
        _me = None
        _get_me = getattr(client, "get_me", None)
        if callable(_get_me):
            try:
                _me = await _get_me()
            except (RPCError, OSError, AttributeError, TypeError, ValueError):
                _me = None
        _premium = bool(getattr(_me, "premium", False))
        _limite = LIMITE_PREMIUM if _premium else LIMITE_GRATIS
        if pendientes:
            _clas = clasificar_archivos(pendientes, _limite)
            omitidos = ([(r, "vacio") for r in _clas["vacios"]]
                        + [(r, "sin_permiso") for r in _clas["sin_permiso"]]
                        + [(r, "grande") for r in _clas["grandes"]])
            pendientes = _clas["ok"]
            if omitidos:
                log.warning(t("gui_revision_omitidos", n=len(omitidos)), extra={"tipo": "warn"})
        if not pendientes:
            log.info(t("log_nothing_new"), extra={"tipo": "info"})
            return ResultadoSubida(len(archivos), 0, 0, omitidos, _premium)
        opciones = replace(solicitud.opciones, premium=_premium)
        destino = await resolver_destino(client, solicitud.canal)
        if solicitud.opciones.dry_run:
            log.info(t("dry_run_start"), extra={"tipo": "info"})
        ya_subidos = sum(1 for r in archivos if ya_subido(registro, r, clave_destino))
        subidos = await ejecutar_subidas(
            client, destino, pendientes, registro, opciones, reporte,
            clave_destino=clave_destino, al_evento_archivo=al_evento_archivo, pausa=pausa,
            ya_subidos=ya_subidos)
        if solicitud.opciones.dry_run:
            log.info(t("log_dry_finished", total=len(pendientes)), extra={"tipo": "fin"})
        else:
            log.info(t("log_finished", ok=subidos, total=len(pendientes)), extra={"tipo": "fin"})
    except KeyboardInterrupt:
        log.warning(t("log_interrupted"), extra={"tipo": "warn"})
    finally:
        await client.disconnect()
    return ResultadoSubida(len(archivos), len(pendientes), subidos, omitidos, _premium)

def validar_carpeta(ruta) -> Path:
    """Comprueba que la carpeta exista; lanza ErrorDeUso si no."""
    carpeta = Path(ruta).expanduser()
    if not carpeta.is_dir():
        raise ErrorDeUso("err_carpeta_not_found", carpeta=carpeta)
    return carpeta


def tema_desde_config(valor, canal="") -> int | None:
    """ID de tema válido (entero positivo) o None. Se ignora en Mensajes guardados."""
    if normalizar_destino(canal) == "me":
        return None
    try:
        tema = int(str(valor).strip())
    except ValueError:
        return None
    return tema if tema > 0 else None


def clave_destino_de(canal, tema_id=None) -> str:
    """Destino normalizado para el registro; con tema, «destino#tema»."""
    base = normalizar_destino(canal)
    return f"{base}#{tema_id}" if tema_id and base != "me" else base


def resolver_ajustes(args, config: dict):
    """Combina la configuración guardada y los ajustes de la ejecución; valida.

    `args` es cualquier objeto con chunks_paralelos, pausa_min y pausa_max (None para usar
    la configuración), borrar_local, dry_run y paralelo: los argumentos de la consola o los
    de la ventana. Lanza ErrorDeUso si algo es inválido.
    Devuelve (api_id, api_hash, canal, opciones).
    """
    try:
        api_id = int(config["api_id"])
    except (TypeError, ValueError):
        raise ErrorDeUso("err_api_id_invalid_saved") from None

    chunks_paralelos = args.chunks_paralelos if args.chunks_paralelos is not None else int(config["chunks_paralelos"])
    pausa_min = args.pausa_min if args.pausa_min is not None else float(config["pausa_min"])
    pausa_max = args.pausa_max if args.pausa_max is not None else float(config["pausa_max"])

    if chunks_paralelos < 1:
        raise ErrorDeUso("err_chunks_min1")
    if pausa_min < 0 or pausa_max < 0:
        raise ErrorDeUso("err_pausas_negative")
    if pausa_max > 0 and pausa_min > pausa_max:
        pausa_min, pausa_max = pausa_max, pausa_min

    opciones = OpcionesSubida(
        borrar_local=args.borrar_local, dry_run=args.dry_run,
        pausa_min=pausa_min, pausa_max=pausa_max, chunks_paralelos=chunks_paralelos,
        archivos_simultaneos=args.paralelo,
        tema_id=(args.tema_id if getattr(args, "tema_id", None) is not None
                 else tema_desde_config(config.get("tema_id"), config["canal"])),
        plantilla=str(config.get("plantilla") or ""),
    )
    return api_id, str(config["api_hash"]), config["canal"], opciones


async def verificar_credenciales(client) -> None:
    """Comprueba con Telegram que el api_id y el api_hash son un par válido.

    Pide un token de inicio de sesión por QR: Telegram valida ahí el par, sin enviar
    ningún código ni mensaje. Lanza ErrorDeUso si el par no es válido o si no se pudo comprobar.
    """
    await client.connect()
    try:
        await client.qr_login()
    except ApiIdInvalidError:
        raise ErrorDeUso("err_api_credenciales_invalidas") from None
    except RPCError as e:
        raise ErrorDeUso("err_api_verificacion", error=e) from e


ESPERA_REENVIO_DEFECTO = 60  # segundos, si Telegram no indica cuánto esperar

_TIPOS_ENVIO = {
    "SentCodeTypeApp": "app",
    "SentCodeTypeSms": "sms",
    "SentCodeTypeSmsWord": "sms",
    "SentCodeTypeSmsPhrase": "sms",
    "SentCodeTypeFirebaseSms": "sms",
    "SentCodeTypeFragmentSms": "sms",
    "SentCodeTypeCall": "llamada",
    "SentCodeTypeFlashCall": "llamada",
    "SentCodeTypeMissedCall": "llamada",
}


@dataclass(frozen=True)
class EnvioCodigo:
    """Resultado de pedir el código de inicio de sesión (el hash no se muestra ni se registra)."""

    telefono: str
    tipo: str  # "app", "sms", "llamada" u "otro"
    espera_reenvio: int
    phone_code_hash: str = field(repr=False)


async def pedir_codigo(client, telefono: str) -> EnvioCodigo:
    """Pide a Telegram el código de inicio de sesión (también sirve para reenviarlo).

    Lanza ErrorDeUso si el teléfono no es válido o si Telegram impone una espera.
    """
    try:
        enviado = await client.send_code_request(telefono)
    except PhoneNumberInvalidError:
        raise ErrorDeUso("err_telefono_invalido") from None
    except FloodWaitError as e:
        raise ErrorDeUso("err_login_flood", segundos=e.seconds) from None
    tipo = _TIPOS_ENVIO.get(type(enviado.type).__name__, "otro")
    espera = getattr(enviado, "timeout", None) or ESPERA_REENVIO_DEFECTO
    return EnvioCodigo(telefono, tipo, int(espera), enviado.phone_code_hash)


async def verificar_codigo(client, envio: EnvioCodigo, codigo: str) -> bool:
    """Inicia sesión con el código. True si entró; False si falta la contraseña de dos pasos.

    Lanza ErrorDeUso si el código es incorrecto o expiró. El código no se guarda ni se registra.
    """
    try:
        await client.sign_in(envio.telefono, codigo, phone_code_hash=envio.phone_code_hash)
    except SessionPasswordNeededError:
        return False
    except PhoneCodeInvalidError:
        raise ErrorDeUso("err_codigo_incorrecto") from None
    except PhoneCodeExpiredError:
        raise ErrorDeUso("err_codigo_expirado") from None
    return True


async def firmar_con_contrasena(client, contrasena: str) -> None:
    """Termina el inicio de sesión con la contraseña de dos pasos. No se guarda ni se registra."""
    try:
        await client.sign_in(password=contrasena)
    except PasswordHashInvalidError:
        raise ErrorDeUso("err_contrasena_incorrecta") from None


async def pista_contrasena(client) -> str:
    """Pista de la contraseña de dos pasos, o cadena vacía si la cuenta no tiene."""
    return (await client(GetPasswordRequest())).hint or ""


async def sesion_es_de(client, telefono: str) -> bool:
    """Indica si la sesión guardada pertenece al teléfono indicado.

    La comparación es interna: el teléfono de la cuenta no se devuelve ni se registra.
    """
    me = await client.get_me()
    de_la_cuenta = "".join(ch for ch in (getattr(me, "phone", None) or "") if ch.isdigit())
    escrito = "".join(ch for ch in telefono if ch.isdigit())
    return bool(de_la_cuenta) and de_la_cuenta == escrito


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


def contar_pendientes(carpeta: Path, solo_videos: bool, registro: dict, destino="", tipos=None):
    """Como buscar_pendientes, pero sin ordenar: no consulta ffprobe, así que es rápido para mostrar conteos."""
    archivos = list(encontrar_archivos(carpeta, solo_videos=solo_videos, tipos=tipos))
    return archivos, [a for a in archivos if not ya_subido(registro, a, destino)]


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


@dataclass(frozen=True)
class Cuenta:
    """Nombre, teléfono y foto de la cuenta conectada. Solo se muestran; no se guardan."""

    nombre: str
    telefono: str = field(repr=False)
    foto: str | None = None
    premium: bool = False
    restricted: bool = False


async def leer_cuenta(client) -> Cuenta | None:
    """Lee el nombre y el teléfono de la cuenta de la sesión abierta."""
    me = await client.get_me()
    if me is None:
        return None
    partes = (getattr(me, "first_name", None), getattr(me, "last_name", None))
    nombre = " ".join(p for p in partes if p).strip() or (getattr(me, "username", None) or "")
    digitos = "".join(ch for ch in (getattr(me, "phone", None) or "") if ch.isdigit())
    foto = None
    if hasattr(client, "download_profile_photo"):
        try:
            carpeta = carpeta_fotos_destinos()
            await asyncio.to_thread(carpeta.mkdir, parents=True, exist_ok=True)
            ident = getattr(me, "id", None) or "me"
            ruta = carpeta / ("cuenta_" + str(ident) + ".jpg")
            if await asyncio.to_thread(ruta.exists):
                foto = str(ruta)
            else:
                resultado = await client.download_profile_photo(
                    me, file=str(ruta), download_big=True)
                foto = str(resultado) if resultado else None
        except (RPCError, OSError, AttributeError, TypeError):
            foto = None
    premium = bool(getattr(me, "premium", False))
    restricted = bool(getattr(me, "restricted", False))
    return Cuenta(nombre, f"+{digitos}" if digitos else "", foto, premium, restricted)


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


async def cuenta_de_cliente(client) -> Cuenta | None:
    """Lee la cuenta con un cliente ya conectado. None si no hay sesión o falla."""
    try:
        if not await client.is_user_authorized():
            return None
        return await leer_cuenta(client)
    except RPCError:
        return None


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

def filas_tabla(archivos, registro: dict, destino="", raiz=None, fechas=None) -> list[dict]:
    """Filas para la tabla de selección: ruta, tipo, tamaño, fecha, ya_subido.

    `seleccionable` es False cuando el archivo ya está en el registro para ese
    destino; la GUI deshabilita su casilla. `subtitulo` es la carpeta relativa a
    `raiz` (si se pasa).
    """
    base = Path(raiz).expanduser().resolve() if raiz else None
    filas = []
    for ruta in archivos:
        ruta_path = Path(ruta)
        subido = ya_subido(registro, ruta_path, destino)
        try:
            tamano = ruta_path.stat().st_size
        except OSError:
            tamano = 0
        subtitulo = ""
        if base is not None:
            try:
                rel = ruta_path.resolve().relative_to(base)
                subtitulo = str(rel.parent) if str(rel.parent) != "." else ""
            except (OSError, ValueError):
                subtitulo = ""
        filas.append({
            "ruta": ruta_path,
            "nombre": ruta_path.name,
            "tipo": tipo_de_archivo(ruta_path),
            "tamano": tamano,
            "fecha": (fechas.get(ruta_path) if fechas is not None else None) or obtener_timestamp_orden(ruta_path),
            "ya_subido": subido,
            "seleccionable": not subido,
            "subtitulo": subtitulo,
        })
    return filas


def rutas_seleccionadas(filas, seleccionadas) -> tuple[Path, ...]:
    """Rutas en el orden de `filas` cuyos índices están en `seleccionadas`."""
    indices = set(seleccionadas)
    return tuple(fila["ruta"] for i, fila in enumerate(filas) if i in indices)
