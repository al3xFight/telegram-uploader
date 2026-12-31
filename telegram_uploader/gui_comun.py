"""Constantes, estado compartido y piezas visuales comunes de la ventana."""
import asyncio
from dataclasses import dataclass

import flet as ft
from telethon.errors import AuthKeyUnregisteredError, PhoneNumberInvalidError, RPCError

from .config import guardar_config
from .errores import ErrorDeUso
from .gui_modelo import (
    ElegidoDestino,
    nombre_canal_tras_guardar,
    nombre_tema_tras_guardar,
    tema_tras_guardar,
    validar_formulario,
)
from .i18n import t

CAMPOS_AVANZADOS = ("chunks_paralelos", "pausa_min", "pausa_max")
ANCHO_CONTENIDO = 680
TOPE_FILAS_TABLA = 300
COLOR_ACENTO = "#3aa8ee"
COLOR_FONDO_OSCURO = "#0b1117"
COLOR_TARJETA = "#1c2733"
_ESTADO_SUBIDA = {"subiendo": False}
_DESTINO_PRESELECCIONADO = {"canal": "", "tema_id": "", "tema_nombre": ""}
_ABRIR_CAMBIAR = {"abrir": False}
_BOTON_CAMBIAR = {}
ANCHO_ASISTENTE = 560
LIMITE_CAPTION_GRATIS = 1024
MAX_NOMBRES_AVISO = 5


def _pintar_boton(boton: ft.Button) -> None:
    """Hace que un botón principal se vea apagado cuando está deshabilitado."""
    apagado = bool(boton.disabled)
    boton.bgcolor = ft.Colors.with_opacity(0.35, COLOR_ACENTO) if apagado else COLOR_ACENTO
    boton.color = ft.Colors.with_opacity(0.6, ft.Colors.WHITE) if apagado else ft.Colors.WHITE


def _pintar_botones(*botones: ft.Button) -> None:
    for boton in botones:
        _pintar_boton(boton)


ETIQUETAS = {
    "api_id": "gui_label_api_id",
    "api_hash": "gui_label_api_hash",
    "canal": "gui_label_canal",
    "chunks_paralelos": "gui_label_chunks",
    "pausa_min": "gui_label_pausa_min",
    "pausa_max": "gui_label_pausa_max",
    "plantilla": "gui_label_plantilla",
}
IDIOMAS = (("es", "Español"), ("en", "English"))  # nombres propios de cada idioma


def _superficie_tarjeta() -> str:
    return ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE)


def _tarjeta(
    controles: list, *, fondo=None, padding: int = 18,
    scroll: bool = True, expandir: bool = True,
) -> ft.Container:
    return ft.Container(
        content=ft.Column(controles, spacing=12, expand=expandir, scroll=ft.ScrollMode.AUTO if scroll else None),
        padding=padding,
        border_radius=14,
        bgcolor=fondo if fondo is not None else _superficie_tarjeta(),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.08, ft.Colors.ON_SURFACE)),
        expand=expandir,
    )


def _seccion_desplegable(titulo: str, controles: list, *, scroll_key=None, al_desplegar=None) -> ft.ExpansionTile:
    fondo = _superficie_tarjeta()

    async def _al_cambiar(evento) -> None:
        if al_desplegar is not None and str(getattr(evento, "data", "")).lower() == "true":
            await asyncio.sleep(0.25)
            await al_desplegar()

    tile = ft.ExpansionTile(
        title=ft.Text(titulo, weight=ft.FontWeight.W_600),
        expanded=False,
        bgcolor=fondo,
        collapsed_bgcolor=fondo,
        shape=ft.RoundedRectangleBorder(radius=12),
        collapsed_shape=ft.RoundedRectangleBorder(radius=12),
        on_change=_al_cambiar,
        controls=[
            ft.Container(
                content=ft.Column(controles, spacing=12),
                padding=14,
            )
        ],
    )
    if scroll_key is None:
        return tile
    return ft.Container(key=ft.ScrollKey(scroll_key), content=tile)


def crear_formulario(config: dict) -> dict:
    """Un campo de texto por ajuste, con el valor guardado. El api_hash va oculto."""
    campos = {}
    for campo, clave_texto in ETIQUETAS.items():
        es_secreto = campo == "api_hash"
        campos[campo] = ft.TextField(
            label=t(clave_texto), value=str(config.get(campo, "")), expand=True,
            password=es_secreto, can_reveal_password=es_secreto,
        )
    return campos


def guardar_formulario(
    config: dict, campos: dict, idioma: str, elegido: ElegidoDestino | None = None,
) -> bool:
    """Valida lo escrito y lo guarda. Si algo falla, marca el campo y devuelve False."""
    elegido = elegido or ElegidoDestino()
    for campo in campos.values():
        campo.error = None
    try:
        validados = validar_formulario({nombre: c.value for nombre, c in campos.items()})
    except ErrorDeUso as e:
        campos[e.datos["campo"]].error = t(e.clave, **e.datos)
        return False
    config["canal_nombre"] = nombre_canal_tras_guardar(
        config.get("canal"), validados["canal"], config.get("canal_nombre"), elegido.nombre,
    )
    config["tema_id"] = tema_tras_guardar(
        config.get("canal"), validados["canal"], config.get("tema_id"), elegido.tema_id)
    config["tema_nombre"] = nombre_tema_tras_guardar(
        config["tema_id"], elegido.tema_id, elegido.tema_nombre, config.get("tema_nombre"))
    if elegido.es_foro and not config["tema_id"]:
        config["tema_nombre"] = "General"
    config.update(validados)
    config["idioma"] = idioma
    guardar_config(config)
    return True


def _campo_en_rejilla(control: ft.Control, *, ancho_md: int = 12) -> ft.Container:
    return ft.Container(
        content=control,
        col={"sm": 12, "md": ancho_md},
        padding=8,
    )


DEBOUNCE_API_SEG = 1.6


@dataclass(frozen=True)
class OpcionesLoginAsistente:
    usar_qr: bool = False
    telefono_prefijado: str | None = None
    on_sesion_ok: object = None


@dataclass(frozen=True)
class ContextoAsistente:
    config: dict
    campos: dict
    idioma: ft.Dropdown
    page: ft.Page
    estado_paso: dict
    sincronizar: object
    al_cambiar_idioma: object = None


def _validados_api_asistente(config: dict, campos: dict) -> dict:
    return validar_formulario({
        "api_id": campos["api_id"].value,
        "api_hash": campos["api_hash"].value,
        "canal": campos["canal"].value or "@temp",
        "chunks_paralelos": config.get("chunks_paralelos", 8),
        "pausa_min": config.get("pausa_min", 3.0),
        "pausa_max": config.get("pausa_max", 6.0),
    })


def _mostrar_error_asistente(control: ft.Text, exc: Exception) -> None:
    if isinstance(exc, ErrorDeUso):
        control.value = t(exc.clave, **exc.datos)
    elif isinstance(exc, PhoneNumberInvalidError):
        control.value = t("err_telefono_invalido")
    else:
        control.value = str(exc)
    control.color = ft.Colors.RED


ERRORES_RED = (ErrorDeUso, OSError, RuntimeError, ValueError, RPCError, AuthKeyUnregisteredError, asyncio.TimeoutError)
INTERVALO_REDIBUJO = 0.25  # segundos mínimos entre dos redibujos del progreso
MAX_EVENTOS = 300  # mensajes que conserva la lista de eventos
MAX_SEGMENTOS = 75  # máximo de archivos para la barra segmentada
