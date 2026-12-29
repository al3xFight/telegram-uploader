"""Nombre y teléfono de la cuenta conectada (cliente falso, sin red)."""
import asyncio
from types import SimpleNamespace

from telegram_uploader.gui_modelo import formato_telefono_visible
from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import Cuenta, leer_cuenta


def me(**kw):
    base = dict(first_name="Ana", last_name="Pérez", username=None, phone="584121234567")
    base.update(kw)
    return SimpleNamespace(**base)


class ClienteFalso:
    def __init__(self, usuario=None, autorizado=True, error_conexion=None):
        self.usuario = usuario
        self.autorizado = autorizado
        self.error_conexion = error_conexion
        self.eventos = []

    async def connect(self):
        if self.error_conexion:
            raise self.error_conexion
        self.eventos.append("connect")

    async def is_user_authorized(self):
        return self.autorizado

    async def get_me(self):
        return self.usuario

    async def disconnect(self):
        self.eventos.append("disconnect")


def correr(c):
    return asyncio.run(c)


def test_nombre_y_telefono():
    assert correr(leer_cuenta(ClienteFalso(me()))) == Cuenta("Ana Pérez", "+584121234567")


def test_sin_apellido_ni_telefono_visible():
    c = correr(leer_cuenta(ClienteFalso(me(last_name=None, phone=None))))
    assert c == Cuenta("Ana", "")


def test_sin_nombre_usa_el_usuario():
    c = correr(leer_cuenta(ClienteFalso(me(first_name=None, last_name=None, username="ana_p"))))
    assert c.nombre == "ana_p"


def test_sin_datos():
    assert correr(leer_cuenta(ClienteFalso(None))) is None


def test_cuenta_no_muestra_el_telefono_en_repr():
    assert "584121234567" not in repr(Cuenta("Ana", "+584121234567"))


def test_formato_telefono_visible():
    assert formato_telefono_visible("+584121234567") == "+58 4121234567"
    assert formato_telefono_visible("") == ""
    assert formato_telefono_visible(None) == ""


def test_claves_en_ambos_idiomas():
    for clave in ("gui_cuenta_cargando", "gui_cuenta_no_disponible"):
        assert STRINGS["es"].get(clave), clave
        assert STRINGS["en"].get(clave), clave
