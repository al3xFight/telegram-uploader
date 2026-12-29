"""Inicio de sesión por QR: se muestra, se renueva, pide la 2FA y no guarda nada sensible."""
import asyncio
import logging

import pytest
from telethon.errors import PasswordHashInvalidError, SessionPasswordNeededError
from test_flujo_completo import ClienteFalso, _preparar

from telegram_uploader import servicio, subida
from telegram_uploader.errores import ErrorDeUso
from telegram_uploader.gui_modelo import PuenteQR
from telegram_uploader.progreso import ReporteProgreso
from telegram_uploader.servicio import LoginQR, Solicitud, iniciar_sesion_qr

URL = "tg://login?token=uno"


class QRFalso:
    """Imita lo que devuelve client.qr_login(): cada wait() consume una acción."""

    def __init__(self, acciones):
        self.acciones = list(acciones)
        self.url = URL
        self.renovaciones = 0

    async def wait(self, timeout=None):
        accion = self.acciones.pop(0)
        if accion == "caduca":
            raise asyncio.TimeoutError
        if accion == "2fa":
            raise SessionPasswordNeededError(None)
        return "usuario"

    async def recreate(self):
        self.renovaciones += 1
        self.url = f"tg://login?token=renovado{self.renovaciones}"


class ClienteQR:
    """Cliente mínimo para probar iniciar_sesion_qr por separado."""

    def __init__(self, qr):
        self.qr = qr
        self.contrasenas_probadas = []

    async def qr_login(self):
        return self.qr

    async def sign_in(self, password=None):
        self.contrasenas_probadas.append(password)
        if password != "buena":
            raise PasswordHashInvalidError(None)


def _login(contrasenas=()):
    mostradas = []
    pendientes = list(contrasenas)

    async def mostrar(url):
        mostradas.append(url)

    async def contrasena():
        return pendientes.pop(0)

    return LoginQR(mostrar, contrasena), mostradas


def test_muestra_el_qr_y_termina_al_escanearlo():
    login, mostradas = _login()
    asyncio.run(iniciar_sesion_qr(ClienteQR(QRFalso(["ok"])), login))
    assert mostradas == [URL]


def test_renueva_el_qr_cuando_caduca():
    qr = QRFalso(["caduca", "ok"])
    login, mostradas = _login()
    asyncio.run(iniciar_sesion_qr(ClienteQR(qr), login))
    assert mostradas == [URL, "tg://login?token=renovado1"]
    assert qr.renovaciones == 1


def test_falla_con_un_error_de_uso_si_nadie_lo_escanea():
    login, mostradas = _login()
    qr = QRFalso(["caduca"] * servicio.INTENTOS_QR)
    with pytest.raises(ErrorDeUso) as error:
        asyncio.run(iniciar_sesion_qr(ClienteQR(qr), login))
    assert error.value.clave == "err_qr_expirado"
    assert len(mostradas) == servicio.INTENTOS_QR


def test_pide_la_contrasena_de_dos_pasos_si_hace_falta():
    cliente = ClienteQR(QRFalso(["2fa"]))
    login, _ = _login(["buena"])
    asyncio.run(iniciar_sesion_qr(cliente, login))
    assert cliente.contrasenas_probadas == ["buena"]


def test_vuelve_a_pedir_la_contrasena_si_es_incorrecta():
    cliente = ClienteQR(QRFalso(["2fa"]))
    login, _ = _login(["mala", "buena"])
    asyncio.run(iniciar_sesion_qr(cliente, login))
    assert cliente.contrasenas_probadas == ["mala", "buena"]


def test_cancela_tras_tres_contrasenas_incorrectas():
    cliente = ClienteQR(QRFalso(["2fa"]))
    login, _ = _login(["mala", "mala", "mala"])
    with pytest.raises(ErrorDeUso) as error:
        asyncio.run(iniciar_sesion_qr(cliente, login))
    assert error.value.clave == "err_qr_contrasena"


def test_la_url_del_qr_no_se_escribe_en_el_registro(caplog):
    caplog.set_level(logging.DEBUG)
    login, _ = _login()
    asyncio.run(iniciar_sesion_qr(ClienteQR(QRFalso(["ok"])), login))
    assert "token=uno" not in caplog.text


def _clase_cliente(qr, autorizado):
    class ClienteConQR(ClienteFalso):
        async def connect(self):
            pass

        async def is_user_authorized(self):
            return autorizado

        async def qr_login(self):
            return qr

    return ClienteConQR


def _solicitud(carpeta):
    return Solicitud(1, "hash", "@canal", carpeta, False,
                     subida.OpcionesSubida(pausa_min=0, pausa_max=0))


def test_el_servicio_inicia_sesion_con_qr_si_no_hay_sesion(tmp_path, monkeypatch):
    archivo = _preparar(tmp_path, monkeypatch)
    monkeypatch.setattr(subida, "TelegramClient", _clase_cliente(QRFalso(["ok"]), False))
    login, mostradas = _login()

    resultado = asyncio.run(servicio.ejecutar_servicio(
        _solicitud(archivo.parent), ReporteProgreso(), login))

    assert mostradas == [URL]
    assert resultado.subidos == 1


def test_el_servicio_no_pide_el_qr_si_ya_hay_sesion(tmp_path, monkeypatch):
    archivo = _preparar(tmp_path, monkeypatch)
    monkeypatch.setattr(subida, "TelegramClient", _clase_cliente(QRFalso(["ok"]), True))
    login, mostradas = _login()

    resultado = asyncio.run(servicio.ejecutar_servicio(
        _solicitud(archivo.parent), ReporteProgreso(), login))

    assert mostradas == []
    assert resultado.subidos == 1


def test_el_puente_qr_entrega_la_url_y_pide_la_contrasena_sin_guardarla():
    mostradas, pedidas = [], []

    async def mostrar(url):
        mostradas.append(url)

    async def pedir(clave):
        pedidas.append(clave)
        return "secreto-2fa"

    puente = PuenteQR(mostrar, pedir)
    login = puente.login()
    asyncio.run(login.mostrar_qr(URL))

    assert asyncio.run(login.contrasena()) == "secreto-2fa"
    assert mostradas == [URL]
    assert pedidas == ["contrasena"]
    assert "secreto-2fa" not in repr(vars(puente)) + repr(vars(login))
    
