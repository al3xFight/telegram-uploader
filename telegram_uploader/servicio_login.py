"""Inicio de sesión: QR, código, 2FA y verificación de credenciales."""
import asyncio
from dataclasses import dataclass, field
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

from .consola import log
from .errores import ErrorDeUso
from .i18n import t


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
