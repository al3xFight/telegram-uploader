"""Sesión compartida de Telethon: una conexión, usos en paralelo, cierre limpio (cliente falso)."""
import asyncio

import pytest

from telegram_uploader.sesion import SesionCompartida, cerrar_todas, sesion_para


class _Cliente:
    def __init__(self, falla=False):
        self.falla = falla
        self.conexiones = 0
        self.desconexiones = 0

    async def connect(self):
        if self.falla:
            raise OSError("sin red")
        self.conexiones += 1

    async def disconnect(self):
        self.desconexiones += 1


def _sesion(*clientes):
    cola = list(clientes)
    return SesionCompartida(1, "h", fabrica=lambda *_a: cola.pop(0))


def test_conecta_una_sola_vez_para_varios_usos():
    c = _Cliente()
    sesion = _sesion(c)

    async def flujo():
        for _ in range(3):
            async with sesion.usar() as cliente:
                assert cliente is c
    asyncio.run(flujo())
    assert c.conexiones == 1


def test_los_usos_simultaneos_no_se_esperan_entre_si():
    c = _Cliente()
    sesion = _sesion(c)
    eventos = []

    async def uso(nombre):
        async with sesion.usar():
            eventos.append(("entra", nombre))
            await asyncio.sleep(0)
            eventos.append(("sale", nombre))

    async def flujo():
        await asyncio.gather(uso("a"), uso("b"), uso("c"))
    asyncio.run(flujo())
    assert [e[0] for e in eventos[:3]] == ["entra"] * 3
    assert c.conexiones == 1


def test_con_ejecuta_la_operacion_con_el_cliente():
    c = _Cliente()

    async def operacion(cliente):
        return cliente

    assert asyncio.run(_sesion(c).con(operacion)) is c


def test_cerrar_espera_a_los_usos_en_curso():
    c = _Cliente()
    sesion = _sesion(c)
    terminado = []

    async def uso():
        async with sesion.usar():
            await asyncio.sleep(0.01)
            terminado.append(1)

    async def flujo():
        tarea = asyncio.create_task(uso())
        await asyncio.sleep(0)
        await sesion.cerrar()
        await tarea
    asyncio.run(flujo())
    assert terminado == [1]
    assert c.desconexiones == 1


def test_cerrar_desconecta_y_un_uso_posterior_reconecta():
    primero, segundo = _Cliente(), _Cliente()
    sesion = _sesion(primero, segundo)

    async def flujo():
        async with sesion.usar():
            pass
        await sesion.cerrar()
        async with sesion.usar() as cliente:
            assert cliente is segundo
    asyncio.run(flujo())
    assert primero.desconexiones == 1
    assert segundo.conexiones == 1


def test_cerrar_sin_uso_no_falla():
    asyncio.run(_sesion().cerrar())


def test_si_conectar_falla_se_propaga_y_el_siguiente_uso_reintenta():
    malo, bueno = _Cliente(falla=True), _Cliente()
    sesion = _sesion(malo, bueno)

    async def flujo():
        with pytest.raises(OSError):
            async with sesion.usar():
                pass
        async with sesion.usar() as cliente:
            assert cliente is bueno
    asyncio.run(flujo())
    assert malo.desconexiones == 1


def test_un_error_dentro_del_uso_no_cierra_la_conexion():
    c = _Cliente()
    sesion = _sesion(c)

    async def flujo():
        with pytest.raises(ValueError):
            async with sesion.usar():
                raise ValueError("x")
        async with sesion.usar():
            pass
    asyncio.run(flujo())
    assert c.conexiones == 1
    assert c.desconexiones == 0


def test_registro_global_devuelve_la_misma_sesion_por_cuenta():
    async def flujo():
        a = sesion_para(1, "h", fabrica=lambda *_a: _Cliente())
        assert sesion_para(1, "h") is a
        assert sesion_para(2, "h", fabrica=lambda *_a: _Cliente()) is not a
        await cerrar_todas()
        assert sesion_para(1, "h", fabrica=lambda *_a: _Cliente()) is not a
        await cerrar_todas()
    asyncio.run(flujo())


def test_cerrar_todas_desconecta_las_abiertas():
    c = _Cliente()

    async def flujo():
        await sesion_para(9, "h", fabrica=lambda *_a: c).con(lambda cl: asyncio.sleep(0))
        await cerrar_todas()
    asyncio.run(flujo())
    assert c.desconexiones == 1
