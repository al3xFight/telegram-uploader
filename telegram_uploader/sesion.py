"""Sesión compartida de Telethon: una conexión por cuenta, usada por varias operaciones a la vez.

Evita abrir varios clientes sobre el mismo archivo .session (causa de "database is locked").
El candado solo protege conectar y cerrar; las peticiones van en paralelo sobre el mismo cliente.
"""
import asyncio
from contextlib import asynccontextmanager

from sqlite3 import OperationalError

from telethon.errors import RPCError

from .subida import crear_cliente


_CANDADOS_GLOBALES: dict = {}


def _clave_sesion(api_id, api_hash) -> tuple[int, str]:
    return (int(api_id), str(api_hash).strip())


def _candado_global(api_id: int, api_hash: str) -> asyncio.Lock:
    clave = _clave_sesion(api_id, api_hash)
    if clave not in _CANDADOS_GLOBALES:
        _CANDADOS_GLOBALES[clave] = asyncio.Lock()
    return _CANDADOS_GLOBALES[clave]


class SesionCompartida:
    """Un cliente conectado de forma perezosa y compartido entre usos simultáneos."""

    def __init__(self, api_id: int, api_hash: str, fabrica=crear_cliente):
        self._api_id = api_id
        self._api_hash = api_hash
        self._fabrica = fabrica
        self._cliente = None
        self._candado = asyncio.Lock()
        self._lock_op = asyncio.Lock()
        self._activos = 0
        self._ocioso = asyncio.Event()
        self._ocioso.set()

    async def _asegurar_conexion(self):
        async with self._candado:
            async with _candado_global(self._api_id, self._api_hash):
                if self._cliente is None:
                    cliente = self._fabrica(self._api_id, self._api_hash)
                    try:
                        await cliente.connect()
                    except OperationalError:
                        await asyncio.sleep(0.2)
                        try:
                            await cliente.connect()
                        # BaseException: limpia y relanza (incluye Ctrl+C).
                        except BaseException:
                            await self._desconectar(cliente)
                            raise
                    # BaseException: limpia y relanza (incluye Ctrl+C).
                    except BaseException:
                        await self._desconectar(cliente)
                        raise
                    self._cliente = cliente
            self._activos += 1
            self._ocioso.clear()
            return self._cliente

    @asynccontextmanager
    async def usar(self):
        """Presta el cliente conectado. Un error dentro del bloque no cierra la conexión."""
        cliente = await self._asegurar_conexion()
        try:
            yield cliente
        finally:
            self._activos -= 1
            if self._activos == 0:
                self._ocioso.set()

    async def con(self, operacion):
        """Ejecuta `operacion(cliente)` con el cliente compartido y devuelve su resultado."""
        async with self._lock_op:
            async with self.usar() as cliente:
                return await operacion(cliente)

    async def cerrar(self) -> None:
        """Espera a los usos en curso y desconecta. Un uso posterior vuelve a conectar."""
        async with self._candado:
            async with _candado_global(self._api_id, self._api_hash):
                await self._ocioso.wait()
                cliente, self._cliente = self._cliente, None
                if cliente is not None:
                    await self._desconectar(cliente)

    @staticmethod
    async def _desconectar(cliente) -> None:
        try:
            await cliente.disconnect()
        except (OSError, RPCError, OperationalError):
            return


_SESIONES: dict = {}


def sesion_para(api_id: int, api_hash: str, fabrica=crear_cliente) -> SesionCompartida:
    """La sesión compartida de esa cuenta; siempre la misma mientras no se cierre."""
    clave = _clave_sesion(api_id, api_hash)
    if clave not in _SESIONES:
        _SESIONES[clave] = SesionCompartida(api_id, api_hash, fabrica)
    return _SESIONES[clave]


async def cerrar_todas() -> None:
    """Cierra todas las sesiones compartidas (antes de subir, iniciar sesión o salir)."""
    sesiones = list(_SESIONES.values())
    _SESIONES.clear()
    for sesion in sesiones:
        await sesion.cerrar()
