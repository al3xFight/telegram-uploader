"""Datos de la cuenta que tiene la sesión iniciada."""
import asyncio
from dataclasses import dataclass, field

from telethon.errors import RPCError

from .servicio_destinos import carpeta_fotos_destinos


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


async def cuenta_de_cliente(client) -> Cuenta | None:
    """Lee la cuenta con un cliente ya conectado. None si no hay sesión o falla."""
    try:
        if not await client.is_user_authorized():
            return None
        return await leer_cuenta(client)
    except RPCError:
        return None
