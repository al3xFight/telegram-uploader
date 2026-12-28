"""Interfaz gráfica de escritorio con Flet.

Es el único módulo que importa Flet. La lógica que no necesita pantalla vive en
gui_modelo.py, que sí se prueba con pytest. Requiere: pip install -r requirements-gui.txt
"""
import asyncio
import contextlib
import os
import tempfile
import sqlite3
import time
import webbrowser
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import flet as ft
from telethon.errors import PhoneNumberInvalidError, RPCError

from .cache_destinos import cargar_destinos_cache, guardar_destinos_cache
from .config import cargar_config, guardar_config
from .consola import log
from .constantes import SESSION_NAME, VERSION, migrar_datos
from .errores import ErrorDeUso
from .gui_modelo import (
    PAISES_TELEFONO,
    perfil_ritmo,
    tema_bloqueado,
    render_plantilla,
    valores_perfil,
    PASO_BIENVENIDA,
    PASO_DESTINO,
    PASO_LISTO,
    PASO_LOGIN,
    TIPOS_FILTRO,
    TOTAL_PASOS_ASISTENTE,
    VELOCIDAD_MAX,
    VELOCIDAD_MIN,
    AjustesVentana,
    ElegidoDestino,
    EstadoPasoAsistente,
    ManejadorEventos,
    PuenteLogin,
    PuenteQR,
    ReporteEstado,
    abreviar,
    abreviar_ruta,
    abrir_manual,
    acotar_velocidad,
    api_hash_formato_valido,
    api_id_valido,
    aplicar_fotos,
    avanzar_paso,
    buscar_en_lista,
    buscar_pais_por_prefijo,
    carpeta_de_seleccion,
    clave_aviso_paso,
    clave_envio_codigo,
    clave_opcion_pais,
    clave_reconocimiento,
    codigo_completo,
    continuar_visible,
    crear_solicitud,
    credenciales_api_completas,
    debe_soltar_login,
    destino_desde_manual,
    destino_guardados,
    destinos_recordados,

    destino_y_tema,
    detectar_prefijo_telefono,
    elegido_desde_estado,
    enmascarar_telefono,
    estado_boton_subir,
    estado_configuracion_ok,
    etiqueta_tipo_corta,
    ordenar_filas,
    etiquetas_destino,
    filtrar_destinos,
    filtrar_por_rol,
    filtrar_por_tipos,
    formatear_duracion,
    formatear_espera,
    formatear_fecha,
    formatear_tamano,
    formatear_velocidad,
    formato_telefono_visible,
    fraccion_total,
    idioma_del_sistema,
    limpiar_codigo,
    longitud_telefono_valida,
    matriz_qr,
    mostrar_navegacion_principal,
    necesita_confirmacion,
    nombre_canal_tras_guardar,
    nombre_pais,
    nombre_tema_tras_guardar,
    obtener_prefijo_por_defecto,
    opciones_tema,
    ordenar_ultimo_usado,
    parsear_destino_manual,
    paso_inicial_desarrollo,
    proponer_destino_carpeta,
    puede_avanzar_paso,
    recordar_destino,
    restante_tarea,
    resumen_carpeta,
    resumen_destino,
    resumen_permiso,
    retroceder_paso,
    ruta_bandera,
    ruta_foto_destino,
    tamano_total,
    tema_tras_guardar,
    texto_resumen_destino,
    validar_formulario,
    validar_telefono_asistente,
    valor_canal,
    velocidad_tarea,
)
from .i18n import t, traductor
from .medios import (
    LIMITE_GRATIS,
    LIMITE_PREMIUM,
    aplicar_limite,
    clasificar_archivos,
    encontrar_archivos,
    obtener_timestamp_orden,
    ordenar_archivos,
)
from .servicio import crear_tema, filas_tabla
from .parciales import cargar_parcial, limpiar_parciales_de_carpeta
from .registro import (borrar_para_carpeta, cargar_historial, cargar_registro,
                      enlace_historial, guardar_registro, ya_subido)
from .servicio import (
    carpeta_fotos_destinos,
    clave_destino_de,
    completar_destino_manual,
    crear_cliente,
    cuenta_de_cliente,
    ejecutar_servicio,
    firmar_con_contrasena,
    listar_destinos,
    pedir_codigo,
    pista_contrasena,
    sesion_es_de,
    tema_desde_config,
    temas_de_destino,
    verificar_codigo,
    verificar_credenciales,
    verificar_destino,
)
from .sesion import cerrar_todas, sesion_para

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


def abrir_dialogo_historial(page, entradas: list, titulo: str) -> None:
    """Diálogo modal con el historial (buscador + lista)."""
    lista = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, height=320)
    buscador = ft.TextField(label=t("gui_hist_buscar"), expand=True)

    def _pintar() -> None:
        q = (buscador.value or "").strip().lower()
        lista.controls.clear()
        vistos = 0
        for e in reversed(entradas):
            archivo = str(e.get("archivo") or "")
            tema = str(e.get("tema") or "")
            if q and q not in archivo.lower() and q not in tema.lower():
                continue
            canal, _, t_ = str(e.get("destino") or "").partition("#")
            enlace = enlace_historial(canal, tema or t_, e.get("mensaje"))
            fecha = str(e.get("fecha") or "")
            texto = f"{archivo} · #{tema} · {fecha}" + (f" ↗ {enlace}" if enlace else "")
            lista.controls.append(ft.Text(texto, size=12, selectable=True))
            vistos += 1
        if not vistos:
            lista.controls.append(ft.Text(
                t("gui_hist_vacio"), size=12,
                color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)))

    buscador.on_change = lambda _e: _pintar()
    _pintar()

    def _cerrar(_e=None) -> None:
        dialogo.open = False
        page.update()

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Text(titulo),
        content=ft.Container(
            content=ft.Column([buscador, lista], spacing=8),
            width=560, height=420),
        actions=[ft.TextButton(content=ft.Text(t("gui_hist_cerrar")),
                               on_click=_cerrar)],
    )
    if dialogo not in page.overlay:
        page.overlay.append(dialogo)
    dialogo.open = True
    page.update()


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
    "hora": "gui_label_hora",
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


def _preparar_qr_asistente(page: ft.Page, estado_login: ft.Text):
    dialogo = [None]
    cancelado = [False]

    def cerrar() -> None:
        if dialogo[0] is not None:
            dialogo[0] = None
            page.pop_dialog()

    def cancelar(_ev) -> None:
        cancelado[0] = True
        cerrar()

    def _cuerpo_qr(dibujo: ft.Container) -> ft.Container:
        return ft.Container(
            bgcolor=COLOR_TARJETA,
            border_radius=18,
            padding=18,
            width=420,
            content=ft.Column(
                [
                    ft.Text(t("gui_qr_title"), size=22, weight=ft.FontWeight.BOLD),
                    ft.Text(t("gui_wizard_qr_steps"), size=13),
                    ft.Container(
                        content=dibujo,
                        alignment=ft.Alignment(0, 0),
                        padding=ft.Padding(0, 6, 0, 6),
                    ),
                ],
                tight=True,
                spacing=12,
            ),
        )

    async def mostrar(url: str) -> None:
        if cancelado[0]:
            raise ErrorDeUso("gui_err_login_cancelado")
        dibujo = dibujar_codigo_qr(url)
        if dialogo[0] is None:
            dialogo[0] = ft.AlertDialog(
                modal=True,
                bgcolor=COLOR_TARJETA,
                content=_cuerpo_qr(dibujo),
                actions=[
                    ft.TextButton(
                        content=ft.Text(t("gui_btn_cancelar"), weight=ft.FontWeight.W_600),
                        on_click=cancelar,
                    )
                ],
            )
            page.show_dialog(dialogo[0])
        else:
            dialogo[0].content = _cuerpo_qr(dibujo)
            page.update()

    async def pedir_2fa(clave: str) -> str:
        cerrar()
        return await pedir_dato_login(page, clave)

    def resetear() -> None:
        cancelado[0] = False
        estado_login.value = ""
        estado_login.color = None

    return resetear, mostrar, pedir_2fa, cerrar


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


async def _verificar_api_asistente(
    config: dict,
    campos: dict,
    estado_api: ft.Text,
    on_estado_cambiado,
) -> None:
    if not credenciales_api_completas(campos["api_id"].value, campos["api_hash"].value):
        estado_api.value = t("gui_wizard_api_need_verify")
        estado_api.color = ft.Colors.RED
        on_estado_cambiado(False)
        return
    try:
        validados = _validados_api_asistente(config, campos)
        cliente = crear_cliente(validados["api_id"], validados["api_hash"])
        try:
            await verificar_credenciales(cliente)
        finally:
            await cliente.disconnect()
        estado_api.value = t("gui_wizard_api_verified")
        estado_api.color = ft.Colors.GREEN
        on_estado_cambiado(True)
    except (ErrorDeUso, OSError, RuntimeError, ValueError, RPCError) as exc:
        _mostrar_error_asistente(estado_api, exc)
        on_estado_cambiado(False)


async def _correr_sesion_cliente(
    cliente,
    page: ft.Page,
    usar_qr: bool,
    estado_login: ft.Text,
    telefono_prefijado: str | None,
) -> None:
    resetear, mostrar_qr, pedir_2fa, cerrar_qr = _preparar_qr_asistente(page, estado_login)
    resetear()
    try:
        if not await cliente.is_user_authorized():
            if usar_qr:
                from .servicio import iniciar_sesion_qr
                await iniciar_sesion_qr(cliente, PuenteQR(mostrar_qr, pedir_2fa).login())
            else:
                async def _pedir(clave: str) -> str:
                    if clave == "telefono" and telefono_prefijado:
                        return telefono_prefijado
                    return await pedir_dato_login(page, clave)

                cb = PuenteLogin(_pedir).callbacks()
                await cliente.start(
                    phone=cb.telefono,
                    code_callback=cb.codigo,
                    password=cb.contrasena,
                )
    finally:
        cerrar_qr()


async def _ejecutar_login_asistente(
    config: dict,
    campos: dict,
    page: ft.Page,
    estado_login: ft.Text,
    opciones: OpcionesLoginAsistente | None = None,
) -> None:
    opts = opciones if opciones is not None else OpcionesLoginAsistente()
    estado_login.value = ""
    estado_login.color = None
    try:
        validados = _validados_api_asistente(config, campos)
        cliente = crear_cliente(validados["api_id"], validados["api_hash"])
        try:
            await cliente.connect()
            await _correr_sesion_cliente(
                cliente, page, opts.usar_qr, estado_login, opts.telefono_prefijado,
            )
        finally:
            await cliente.disconnect()
        estado_login.value = t("gui_wizard_login_ok")
        estado_login.color = ft.Colors.GREEN
        if callable(opts.on_sesion_ok):
            opts.on_sesion_ok(True)
    except (ErrorDeUso, OSError, RuntimeError, ValueError, RPCError) as exc:
        _mostrar_error_asistente(estado_login, exc)
    page.update()


def _paso_bienvenida_widget(ctx: ContextoAsistente) -> ft.Container:
    def _al_elegir_idioma(_ev) -> None:
        nuevo = ctx.idioma.value
        if nuevo in ("es", "en") and nuevo != traductor.idioma and callable(ctx.al_cambiar_idioma):
            ctx.al_cambiar_idioma(nuevo)

    ctx.idioma.expand = False
    ctx.idioma.width = 190
    ctx.idioma.on_select = _al_elegir_idioma
    icono = ft.Container(
        content=ft.Icon(ft.Icons.UPLOAD, size=36, color=ft.Colors.WHITE),
        width=76, height=76, border_radius=38,
        bgcolor=COLOR_ACENTO, alignment=ft.Alignment(0, 0),
    )
    return _tarjeta([
        ft.Row([ctx.idioma], alignment=ft.MainAxisAlignment.END),
        ft.Row([icono], alignment=ft.MainAxisAlignment.CENTER),
        ft.Text(
            t("gui_wizard_welcome_title"),
            size=24, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER,
        ),
        ft.Text(t("gui_wizard_welcome_body"), size=14, text_align=ft.TextAlign.CENTER),
        _tarjeta([
            ft.Text("• " + t("gui_wizard_req_1")),
            ft.Text("• " + t("gui_wizard_req_2")),
            ft.Text("• " + t("gui_wizard_req_3")),
        ], fondo=ft.Colors.with_opacity(0.04, ft.Colors.ON_SURFACE), padding=14),
    ])


async def _foto_destino_al_vuelo(config: dict, canal: str) -> str | None:
    """Descarga la foto del canal si no está en caché y devuelve la ruta."""
    existente = ruta_foto_destino(canal)
    if existente:
        return existente
    limpio = str(canal or "").strip()
    if not limpio or limpio.lower() in ("me", "self"):
        return None
    api_id = config.get("api_id")
    api_hash = str(config.get("api_hash") or "")
    if not api_id or not api_hash:
        return None
    try:
        destino: int | str
        if limpio.lstrip("-").isdigit():
            destino = int(limpio)
        else:
            destino = limpio
        async def _op(client):
            entidad = await client.get_entity(destino)
            ruta = carpeta_fotos_destinos() / f"{abs(int(entidad.id))}.jpg"
            return await client.download_profile_photo(
                entidad, file=str(ruta), download_big=False)
        resultado = await sesion_para(int(api_id), api_hash).con(_op)
        return str(resultado) if resultado else None
    except (ValueError, TypeError, OSError, RPCError):
        return None

async def _resolver_nombre_destino(config: dict, canal: str) -> tuple[str, str]:
    """Devuelve (nombre, tema) del canal; ("", "") si no se puede resolver."""
    limpio = str(canal or "").strip()
    if not limpio or limpio.lower() in ("me", "self"):
        return "", ""
    api_id = config.get("api_id")
    api_hash = str(config.get("api_hash") or "")
    if not api_id or not api_hash:
        return "", ""
    try:
        destino: int | str = int(limpio) if limpio.lstrip("-").isdigit() else limpio
        async def _op(client):
            entidad = await client.get_entity(destino)
            nombre = str(getattr(entidad, "title", "") or "").strip()
            tema = ""
            tema_id = str(config.get("tema_id") or "").strip()
            if tema_id and getattr(entidad, "forum", False):
                with contextlib.suppress(ErrorDeUso, ValueError, TypeError, OSError, RPCError):
                    temas = await temas_de_destino(client, limpio)
                    for t_ in temas:
                        if str(getattr(t_, "id", "")) == tema_id:
                            tema = str(getattr(t_, "title", "") or "").strip()
                            break
            return nombre, tema
        nombre, tema = await sesion_para(int(api_id), api_hash).con(_op)
        return nombre, tema
    except (ValueError, TypeError, OSError, RPCError):
        return "", ""

def _datos_listo(ctx: ContextoAsistente) -> dict:
    """Calcula nombre/foto de cuenta y destino para «Todo listo»."""
    cuenta = ctx.estado_paso.get("cuenta")
    nombre_cuenta = ""
    foto_cuenta = None
    if cuenta is not None:
        nombre_cuenta = str(getattr(cuenta, "nombre", "") or "").strip()
        foto_cuenta = getattr(cuenta, "foto", None)
    api_id_txt = str(ctx.campos["api_id"].value or t("not_configured")).strip()
    principal_cuenta = nombre_cuenta or api_id_txt
    canal_actual = str(ctx.campos["canal"].value or "").strip()
    mismo_guardado = canal_actual == str(ctx.config.get("canal") or "").strip()
    nombre_guardado = str(ctx.config.get("canal_nombre") or "") if mismo_guardado else ""
    base = texto_resumen_destino(
        ctx.estado_paso.get("destino_nombre") or nombre_guardado, canal_actual,
        t("gui_dest_guardados"), t("not_configured"))
    elegido = ctx.estado_paso.get("tema_id")
    general = t("gui_dest_tema_general") if ctx.estado_paso.get("es_foro") else ""
    mismo_canal = canal_actual == str(ctx.config.get("canal") or "").strip()
    if elegido:
        tema = str(ctx.estado_paso.get("tema_nombre") or "")
    elif elegido == "":
        tema = general
    elif mismo_canal:
        tema = str(ctx.config.get("tema_nombre") or "") if ctx.config.get("tema_id") else general
    else:
        tema = general
    es_me = canal_actual.lower() == "me"
    principal_destino = destino_y_tema(base, "" if es_me else tema)
    foto_destino = None if es_me else ruta_foto_destino(canal_actual)
    icono_destino = ft.Icons.BOOKMARK if es_me else ft.Icons.SEND
    id_destino = canal_actual if (canal_actual and not es_me and base != canal_actual) else ""
    return {
        "principal_cuenta": principal_cuenta,
        "api_id": api_id_txt,
        "foto_cuenta": foto_cuenta,
        "principal_destino": principal_destino,
        "foto_destino": foto_destino,
        "icono_destino": icono_destino,
        "id_destino": id_destino,
    }


def _pintar_avatar(contenedor: ft.Container, texto: str, ruta_foto, icono, fondo) -> None:
    if ruta_foto and Path(ruta_foto).exists():
        contenedor.bgcolor = None
        contenedor.content = ft.Image(src=ruta_foto, width=44, height=44, fit=ft.BoxFit.COVER)
        return
    valor = (texto or "").strip()
    es_numero = valor.lstrip("+-").isdigit()
    if valor and not es_numero:
        contenedor.bgcolor = fondo
        contenedor.content = ft.Text(valor[:1].upper(), weight=ft.FontWeight.BOLD,
                                     color=ft.Colors.WHITE)
    else:
        contenedor.bgcolor = fondo
        contenedor.content = ft.Icon(icono, size=22, color=ft.Colors.WHITE)


def _actualizar_listo(ctx: ContextoAsistente) -> None:
    refs = ctx.estado_paso.get("_listo")
    if not refs:
        return
    datos = _datos_listo(ctx)
    _pintar_avatar(refs["avatar_cuenta"], datos["principal_cuenta"],
                   datos["foto_cuenta"], ft.Icons.PERSON, COLOR_ACENTO)
    refs["texto_cuenta"].value = datos["principal_cuenta"]
    refs["texto_api_id"].value = datos["api_id"]
    _pintar_avatar(refs["avatar_destino"], datos["principal_destino"],
                   datos["foto_destino"], datos["icono_destino"],
                   ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE))
    refs["texto_destino"].value = datos["principal_destino"]
    refs["texto_id"].value = datos["id_destino"]
    refs["texto_id"].visible = bool(datos["id_destino"])


def _paso_listo_widget(
    ctx: ContextoAsistente,
    resumen_cuenta: ft.Text,
    resumen_destino: ft.Text,
    resumen_id: ft.Text,
) -> ft.Container:
    icono = ft.Container(
        content=ft.Icon(ft.Icons.CHECK, size=36, color=ft.Colors.WHITE),
        width=76, height=76, border_radius=38,
        bgcolor=ft.Colors.GREEN, alignment=ft.Alignment(0, 0),
    )
    avatar_cuenta = ft.Container(width=44, height=44, border_radius=22,
                                 alignment=ft.Alignment(0, 0),
                                 clip_behavior=ft.ClipBehavior.HARD_EDGE)
    texto_cuenta = ft.Text("", weight=ft.FontWeight.BOLD)
    texto_api_id = ft.Text("", size=12,
                           color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
    avatar_destino = ft.Container(width=44, height=44, border_radius=22,
                                  alignment=ft.Alignment(0, 0),
                                  clip_behavior=ft.ClipBehavior.HARD_EDGE)
    texto_destino = ft.Text("", weight=ft.FontWeight.BOLD)
    texto_id = ft.Text("", size=12,
                       color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
    ctx.estado_paso["_listo"] = {
        "avatar_cuenta": avatar_cuenta,
        "texto_cuenta": texto_cuenta,
        "texto_api_id": texto_api_id,
        "avatar_destino": avatar_destino,
        "texto_destino": texto_destino,
        "texto_id": texto_id,
    }
    _actualizar_listo(ctx)
    fila_cuenta = ft.Row([
        avatar_cuenta,
        ft.Column([
            ft.Row([
                ft.Icon(ft.Icons.KEY, size=14,
                        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
                ft.Text(t("gui_label_api_id"), size=12,
                        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
            ], spacing=4),
            texto_cuenta,
            texto_api_id,
        ], spacing=2, expand=True),
    ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER)
    fila_destino = ft.Row([
        avatar_destino,
        ft.Column([
            ft.Row([
                ft.Icon(ft.Icons.FORUM, size=14,
                        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
                ft.Text(t("gui_label_destino_actual"), size=12,
                        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
            ], spacing=4),
            texto_destino,
            texto_id,
        ], spacing=2, expand=True),
    ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER)
    return _tarjeta([
        ft.Row([icono], alignment=ft.MainAxisAlignment.CENTER),
        ft.Text(
            t("gui_wizard_done_title"),
            size=24, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER,
        ),
        ft.Text(t("gui_wizard_done_body"), size=14, text_align=ft.TextAlign.CENTER),
        _tarjeta([
            fila_cuenta,
            ft.Divider(height=1, color=ft.Colors.with_opacity(0.15, ft.Colors.ON_SURFACE)),
            fila_destino,
        ], fondo=ft.Colors.with_opacity(0.04, ft.Colors.ON_SURFACE), padding=14),
    ])

def _programar_verificacion_api(ctx: ContextoAsistente, estado_api: ft.Text, tarea_ref: list) -> None:
    previa = tarea_ref[0]
    if previa is not None and not previa.done():
        previa.cancel()
    ctx.estado_paso["api_verificado"] = False
    estado_api.value = ""
    ctx.sincronizar()
    ctx.page.update()

    def _marcar_api(ok: bool) -> None:
        ctx.estado_paso["api_verificado"] = ok
        ctx.sincronizar()
        ctx.page.update()

    async def _esperar_y_verificar() -> None:
        try:
            await asyncio.sleep(DEBOUNCE_API_SEG)
            await _verificar_api_asistente(ctx.config, ctx.campos, estado_api, _marcar_api)
        except asyncio.CancelledError:
            return

    tarea_ref[0] = asyncio.create_task(_esperar_y_verificar())


def _revisar_campo(control: ft.Text, texto, es_valido, clave_mal: str) -> bool:
    """Muestra bajo un campo un error solo si su formato es imposible. Devuelve True si es válido."""
    limpio = (texto or "").strip()
    ok = bool(limpio) and es_valido(limpio)
    control.value = "" if ok or not limpio else t(clave_mal)
    control.color = ft.Colors.RED
    return ok


def _paso_api_widget(ctx: ContextoAsistente, estado_api: ft.Text) -> ft.Container:
    tarea_ref = [None]

    estado_id = ft.Text("", size=12)
    estado_hash = ft.Text("", size=12)

    def _revisar_campos() -> bool:
        id_ok = _revisar_campo(
            estado_id, ctx.campos["api_id"].value, api_id_valido,
            "gui_wizard_api_id_invalid")
        hash_ok = _revisar_campo(
            estado_hash, ctx.campos["api_hash"].value, api_hash_formato_valido,
            "gui_wizard_api_hash_formato")
        return id_ok and hash_ok

    def _on_cambio(_ev) -> None:
        if _revisar_campos():
            _programar_verificacion_api(ctx, estado_api, tarea_ref)
            return
        previa = tarea_ref[0]
        if previa is not None and not previa.done():
            previa.cancel()
        ctx.estado_paso["api_verificado"] = False
        estado_api.value = ""
        ctx.sincronizar()
        ctx.page.update()

    _revisar_campos()
    ctx.campos["api_id"].on_change = _on_cambio
    ctx.campos["api_hash"].on_change = _on_cambio

    async def _abrir_my_telegram(_ev) -> None:
        url = "https://my.telegram.org"
        launcher = getattr(ctx.page, "launch_url", None) or getattr(ctx.page, "open_url", None)
        if callable(launcher):
            res = launcher(url)
            if hasattr(res, "__await__"):
                await res
            return
        try:
            webbrowser.open(url)
        except (OSError, RuntimeError) as exc:
            _mostrar_error_asistente(estado_api, exc)
            ctx.page.update()

    return _tarjeta([
        ft.Text(t("gui_wizard_step_api_title"), size=22, weight=ft.FontWeight.BOLD),
        ft.Text(t("gui_guide_api_body"), size=13),
        ft.Button(content=ft.Text(t("gui_wizard_btn_open_api_url")), on_click=_abrir_my_telegram),
        ft.ResponsiveRow([
            _campo_en_rejilla(ft.Column([ctx.campos["api_id"], estado_id], spacing=4), ancho_md=6),
            _campo_en_rejilla(ft.Column([ctx.campos["api_hash"], estado_hash], spacing=4), ancho_md=6),
        ]),
        ft.Text(t("gui_wizard_secret_note"), size=12),
        estado_api,
    ])


def _opcion_pais(iso: str, pref: str) -> ft.dropdown.Option:
    """Opción del selector de país: bandera (imagen incluida) + nombre + prefijo."""
    clave = clave_opcion_pais(iso, pref)
    nombre = nombre_pais(iso, traductor.idioma)
    ruta = ruta_bandera(iso)
    if ruta is None:
        return ft.dropdown.Option(key=clave, text=nombre)
    contenido = ft.Row(
        [ft.Image(src=str(ruta), width=24, height=18), ft.Text(f"{nombre}  {pref}")],
        spacing=10,
    )
    return ft.dropdown.Option(key=clave, text=nombre, content=contenido)


def _bloque_telefono_visual(
    pais_dd: ft.Dropdown,
    prefijo_txt: ft.Text,
    numero_tf: ft.TextField,
) -> ft.Container:
    fila_numero = ft.Row(
        [
            ft.Container(content=prefijo_txt, padding=ft.Padding(4, 0, 10, 0)),
            ft.Container(width=1, height=28, bgcolor=ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE)),
            ft.Container(content=numero_tf, expand=True, padding=ft.Padding(8, 0, 0, 0)),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    return ft.Container(
        bgcolor=_superficie_tarjeta(),
        border_radius=12,
        padding=12,
        content=ft.Column(
            [
                pais_dd,
                ft.Divider(height=1, color=ft.Colors.with_opacity(0.18, ft.Colors.ON_SURFACE)),
                fila_numero,
            ],
            spacing=8,
        ),
    )


def _paso_login_widget(ctx: ContextoAsistente, estado_login: ft.Text) -> ft.Container:  # noqa: C901, PLR0915 - pendiente de dividir en funciones
    prefijo_inicial = obtener_prefijo_por_defecto(PAISES_TELEFONO)
    opcion_por_pref = {
        pref: clave_opcion_pais(iso, pref)
        for _nombre, iso, pref in PAISES_TELEFONO
    }
    pref_por_opcion = {
        clave_opcion_pais(iso, pref): pref
        for _nombre, iso, pref in PAISES_TELEFONO
    }
    clave_inicial = opcion_por_pref.get(prefijo_inicial, clave_opcion_pais("VE", prefijo_inicial))
    pais_dd = ft.Dropdown(
        value=clave_inicial,
        border=ft.NoInputBorder(),
        expand=True,
        editable=True,
        enable_search=True,
        enable_filter=True,
        options=[
            _opcion_pais(iso, pref)
            for _nombre, iso, pref in PAISES_TELEFONO
        ],
    )
    prefijo_tf = ft.TextField(
        value=prefijo_inicial,
        width=76,
        border=ft.NoInputBorder(),
    )
    def _ruta_bandera_de(clave: str | None) -> str | None:
        ruta = ruta_bandera((clave or "").split("|")[0])
        return str(ruta) if ruta else None

    bandera_img = ft.Image(src=_ruta_bandera_de(clave_inicial) or "", width=28, height=20)

    def _sincronizar_bandera() -> None:
        src = _ruta_bandera_de(pais_dd.value)
        bandera_img.visible = src is not None
        if src:
            bandera_img.src = src
        btn_continuar_tel.disabled = not _telefono_ok()
        _pintar_boton(btn_continuar_tel)

    def _telefono_ok() -> bool:
        iso = (pais_dd.value or "").split("|")[0]
        return longitud_telefono_valida(iso, numero_tf.value)

    numero_tf = ft.TextField(
        hint_text=t("gui_wizard_phone_hint"),
        border=ft.NoInputBorder(),
        expand=True,
    )
    btn_continuar_tel = ft.Button(
        content=ft.Text(t("gui_wizard_btn_continue_phone"), weight=ft.FontWeight.W_600),
        width=480,
        height=46,
        disabled=True,
    )
    _pintar_boton(btn_continuar_tel)

    # Subvista #p2: código de verificación
    texto_enviado_a = ft.Text("", size=13, text_align=ft.TextAlign.CENTER)
    espera_dato = [None]

    def _mostrar_subvista(nombre: str) -> None:
        p1.visible = nombre == "p1"
        p2.visible = nombre == "p2"
        p3.visible = nombre == "p3"
        p4.visible = nombre == "p4"
        ctx.page.update()

    def _resolver_futuro(valor: str | None) -> None:
        fut = espera_dato[0]
        espera_dato[0] = None
        if fut is not None and not fut.done():
            fut.set_result(valor)

    async def _pedir_en_paso(clave: str) -> str:
        fut = asyncio.get_running_loop().create_future()
        espera_dato[0] = fut
        if clave == "contrasena":
            pass_2fa_tf.value = ""
            _mostrar_subvista("p3")
        else:
            _mostrar_subvista("p1")
        valor = await fut
        if not valor:
            _mostrar_subvista("p1")
            raise ErrorDeUso("gui_err_login_cancelado")
        return valor.strip()

    async def _al_verificar_codigo(_ev) -> None:
        await _verificar_codigo_escrito()

    async def _al_cambiar_numero(_ev) -> None:
        await _soltar_cliente()
        _mostrar_subvista("p1")

    # Subvista #p3: contraseña de dos pasos
    pass_2fa_tf = ft.TextField(
        label=t("gui_2fa_label"),
        password=True,
        can_reveal_password=True,
    )

    def _al_enviar_2fa(_ev) -> None:
        _resolver_futuro((pass_2fa_tf.value or "").strip())

    pass_2fa_tf.on_submit = _al_enviar_2fa

    # Subvista #p4: código QR con insignia central
    qr_cancelado = [False]
    qr_img_ref = [dibujar_codigo_qr("https://telegram.org")]

    def _construir_qr_con_logo(dibujo_qr: ft.Container) -> ft.Container:
        return ft.Container(
            content=dibujo_qr,
            padding=14,
            bgcolor=ft.Colors.WHITE,
            border_radius=20,
        )

    qr_marco = _construir_qr_con_logo(qr_img_ref[0])

    async def _mostrar_qr_en_paso(url: str) -> None:
        if qr_cancelado[0]:
            raise ErrorDeUso("gui_err_login_cancelado")
        qr_img_ref[0] = dibujar_codigo_qr(url)
        qr_marco.content = qr_img_ref[0]
        _mostrar_subvista("p4")

    def _al_volver_telefono_desde_qr(_ev) -> None:
        qr_cancelado[0] = True
        _resolver_futuro(None)
        _mostrar_subvista("p1")

    def _prefijo_actual() -> str:
        val_tf = (prefijo_tf.value or "").strip()
        if val_tf:
            return val_tf if val_tf.startswith("+") else f"+{val_tf}"
        return pref_por_opcion.get(pais_dd.value or "", prefijo_inicial)

    def _al_cambiar_pais(_ev) -> None:
        nuevo = pref_por_opcion.get(pais_dd.value or "", prefijo_inicial)
        prefijo_tf.value = nuevo
        _sincronizar_bandera()
        ctx.page.update()

    def _al_cambiar_prefijo(_ev) -> None:
        raw = "".join(ch for ch in (prefijo_tf.value or "") if ch.isdigit())
        formateado = f"+{raw}"
        if prefijo_tf.value != formateado:
            prefijo_tf.value = formateado
        encontrado = buscar_pais_por_prefijo(formateado, PAISES_TELEFONO)
        if encontrado is not None:
            _nom, iso, pref = encontrado
            clave = clave_opcion_pais(iso, pref)
            if clave in pref_por_opcion:
                pais_dd.value = clave
        _sincronizar_bandera()
        ctx.page.update()

    def _al_cambiar_numero_campo(_ev) -> None:
        nuevo_pref, sin_pref = detectar_prefijo_telefono(numero_tf.value, _prefijo_actual())
        if nuevo_pref != _prefijo_actual() and nuevo_pref in opcion_por_pref:
            pais_dd.value = opcion_por_pref[nuevo_pref]
            prefijo_tf.value = nuevo_pref
            numero_tf.value = sin_pref
        btn_continuar_tel.disabled = not _telefono_ok()
        _sincronizar_bandera()
        _pintar_boton(btn_continuar_tel)
        ctx.page.update()
        ctx.page.update()

    pais_dd.on_change = _al_cambiar_pais
    if hasattr(pais_dd, "on_select"):
        pais_dd.on_select = _al_cambiar_pais
    prefijo_tf.on_change = _al_cambiar_prefijo
    numero_tf.on_change = _al_cambiar_numero_campo

    def _marcar_sesion(ok: bool) -> None:
        ctx.estado_paso["sesion_verificada"] = ok
        ctx.sincronizar()
        avanzar = ctx.estado_paso.get("avanzar")
        if ok and callable(avanzar):
            avanzar()

    async def _correr_con_vistas(cliente, usar_qr: bool, telefono_prefijado: str | None) -> None:
        qr_cancelado[0] = False
        estado_login.value = ""
        estado_login.color = None
        try:
            if not await cliente.is_user_authorized():
                if usar_qr:
                    from .servicio import iniciar_sesion_qr
                    await iniciar_sesion_qr(cliente, PuenteQR(_mostrar_qr_en_paso, _pedir_en_paso).login())
                else:
                    async def _pedir(clave: str) -> str:
                        if clave == "telefono" and telefono_prefijado:
                            return telefono_prefijado
                        return await _pedir_en_paso(clave)

                    cb = PuenteLogin(_pedir).callbacks()
                    await cliente.start(
                        phone=cb.telefono,
                        code_callback=cb.codigo,
                        password=cb.contrasena,
                    )
        finally:
            _resolver_futuro(None)
            _mostrar_subvista("p1")

    # --- Inicio de sesion por telefono, paso a paso ---
    errores_login = (ErrorDeUso, OSError, RuntimeError, ValueError, RPCError)
    sesion = {"cliente": None, "envio": None, "ocupado": False}
    tarea_cuenta = [None]
    pista_2fa_txt = ft.Text("", size=13)
    error_2fa_txt = ft.Text("", size=12, color=ft.Colors.RED)
    campo_codigo = ft.TextField(
        text_align=ft.TextAlign.CENTER, text_size=28, width=240, autofocus=True,
    )
    msg_codigo = ft.Text("", size=13, text_align=ft.TextAlign.CENTER)
    texto_reenvio = ft.Text("", size=13, text_align=ft.TextAlign.CENTER)
    btn_reenviar = ft.TextButton(content=ft.Text(t("gui_code_resend_btn")), visible=False)

    def _detener_cuenta() -> None:
        previa = tarea_cuenta[0]
        if previa is not None and not previa.done():
            previa.cancel()
        tarea_cuenta[0] = None

    async def _cuenta_atras(segundos: int) -> None:
        try:
            btn_reenviar.visible = False
            for restante in range(int(segundos), 0, -1):
                texto_reenvio.value = t("gui_code_resend_in", tiempo=formatear_espera(restante))
                texto_reenvio.visible = True
                ctx.page.update()
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            return
        texto_reenvio.visible = False
        btn_reenviar.visible = True
        ctx.page.update()

    def _reiniciar_cuenta(segundos: int) -> None:
        _detener_cuenta()
        tarea_cuenta[0] = asyncio.create_task(_cuenta_atras(segundos))

    async def _soltar_cliente() -> None:
        cliente, sesion["cliente"] = sesion["cliente"], None
        sesion["envio"] = None
        _detener_cuenta()
        if cliente is not None:
            try:
                await cliente.disconnect()
            except (OSError, RPCError):
                log.debug("No se pudo cerrar limpiamente el cliente del inicio de sesión")

    async def _cerrar_login() -> None:
        await asyncio.sleep(0)  # deja terminar las tareas que ya estaban despertando
        await _soltar_cliente()
        campo_codigo.value = ""
        msg_codigo.value = ""
        error_2fa_txt.value = ""
        _mostrar_subvista("p1")

    def _soltar_login() -> None:
        """Cancela el QR, la espera de dato, el contador y el cliente de un login a medias."""
        qr_cancelado[0] = True
        _resolver_futuro(None)
        _detener_cuenta()
        asyncio.create_task(_cerrar_login())

    ctx.estado_paso["soltar_login"] = _soltar_login

    def _mostrar_envio(envio) -> None:
        texto_enviado_a.value = t(clave_envio_codigo(envio.tipo), telefono=envio.telefono)
        campo_codigo.value = ""
        campo_codigo.disabled = False
        _reiniciar_cuenta(envio.espera_reenvio)
        _mostrar_subvista("p2")

    def _sesion_iniciada() -> None:
        estado_login.value = t("gui_wizard_login_ok")
        estado_login.color = ft.Colors.GREEN
        _marcar_sesion(True)

    async def _enviar_codigo(telefono: str) -> None:
        if sesion["cliente"] is None:
            validados = _validados_api_asistente(ctx.config, ctx.campos)
            cliente = crear_cliente(
                validados["api_id"], validados["api_hash"], flood_sleep_threshold=0)
            await cliente.connect()
            sesion["cliente"] = cliente
        cliente = sesion["cliente"]
        if await cliente.is_user_authorized():
            es_la_misma = await sesion_es_de(cliente, telefono)
            await _soltar_cliente()
            if not es_la_misma:
                raise ErrorDeUso("err_sesion_otra_cuenta")
            _sesion_iniciada()
            return
        sesion["envio"] = await pedir_codigo(cliente, telefono)
        msg_codigo.value = ""
        _mostrar_envio(sesion["envio"])

    async def _al_continuar_telefono(_ev) -> None:
        telefono = validar_telefono_asistente(_prefijo_actual(), numero_tf.value)
        if not telefono:
            estado_login.value = t("gui_wizard_phone_invalid")
            estado_login.color = ft.Colors.RED
            ctx.page.update()
            return
        estado_login.value = ""
        estado_login.color = None
        qr_cancelado[0] = False
        try:
            await _enviar_codigo(telefono)
        except errores_login as exc:
            await _soltar_cliente()
            _mostrar_error_asistente(estado_login, exc)
        ctx.page.update()

    async def _pedir_contrasena_y_firmar() -> None:
        try:
            pista = await pista_contrasena(sesion["cliente"])
        except RPCError:
            pista = ""
        pista_2fa_txt.value = t("gui_2fa_hint", pista=pista) if pista else ""
        error_2fa_txt.value = ""
        for _ in range(3):
            contrasena = await _pedir_en_paso("contrasena")
            try:
                await firmar_con_contrasena(sesion["cliente"], contrasena)
            except ErrorDeUso as exc:
                if exc.clave != "err_contrasena_incorrecta":
                    raise
                error_2fa_txt.value = t(exc.clave)
                ctx.page.update()
            else:
                return
        raise ErrorDeUso("err_contrasena_incorrecta")

    async def _verificar_codigo_escrito() -> None:
        codigo = limpiar_codigo(campo_codigo.value)
        if sesion["ocupado"] or sesion["envio"] is None or not codigo_completo(codigo):
            return
        sesion["ocupado"] = True
        campo_codigo.disabled = True
        msg_codigo.color = None
        msg_codigo.value = t("gui_code_verifying")
        ctx.page.update()
        try:
            if not await verificar_codigo(sesion["cliente"], sesion["envio"], codigo):
                await _pedir_contrasena_y_firmar()
        except errores_login as exc:
            campo_codigo.value = ""
            if not qr_cancelado[0]:
                _mostrar_subvista("p2")
                _mostrar_error_asistente(msg_codigo, exc)
        else:
            msg_codigo.value = ""
            await _soltar_cliente()
            _mostrar_subvista("p1")
            _sesion_iniciada()
        finally:
            sesion["ocupado"] = False
            campo_codigo.disabled = False
        ctx.page.update()

    async def _al_cambiar_codigo(_ev) -> None:
        limpio = limpiar_codigo(campo_codigo.value)
        if campo_codigo.value != limpio:
            campo_codigo.value = limpio
        if not sesion["ocupado"]:
            msg_codigo.value = ""
        ctx.page.update()
        await _verificar_codigo_escrito()

    async def _al_reenviar(_ev) -> None:
        envio_previo = sesion["envio"]
        if envio_previo is None:
            return
        msg_codigo.color = None
        msg_codigo.value = ""
        try:
            sesion["envio"] = await pedir_codigo(sesion["cliente"], envio_previo.telefono)
        except errores_login as exc:
            _mostrar_error_asistente(msg_codigo, exc)
            if isinstance(exc, ErrorDeUso) and exc.clave == "err_login_flood":
                _reiniciar_cuenta(exc.datos["segundos"])
        else:
            _mostrar_envio(sesion["envio"])
            msg_codigo.value = t("gui_code_resent")
        ctx.page.update()

    campo_codigo.on_change = _al_cambiar_codigo
    btn_reenviar.on_click = _al_reenviar

    async def _al_login_qr(_ev) -> None:
        estado_login.value = ""
        estado_login.color = None
        try:
            validados = _validados_api_asistente(ctx.config, ctx.campos)
            cliente = crear_cliente(validados["api_id"], validados["api_hash"])
            try:
                await cliente.connect()
                await _correr_con_vistas(cliente, True, None)
            finally:
                await cliente.disconnect()
            estado_login.value = t("gui_wizard_login_ok")
            estado_login.color = ft.Colors.GREEN
            _marcar_sesion(True)
        except (ErrorDeUso, OSError, RuntimeError, ValueError, RPCError) as exc:
            _mostrar_error_asistente(estado_login, exc)
        ctx.page.update()

    btn_continuar_tel.on_click = _al_continuar_telefono

    async def _enter_telefono(ev) -> None:
        if not btn_continuar_tel.disabled:
            await _al_continuar_telefono(ev)

    numero_tf.on_submit = _enter_telefono

    bloque_num = ft.Container(
        bgcolor=_superficie_tarjeta(),
        border_radius=14,
        padding=12,
        content=ft.Column(
            [
                ft.Row(
                    [bandera_img, pais_dd],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=10,
                ),
                ft.Divider(height=1, color=ft.Colors.with_opacity(0.18, ft.Colors.ON_SURFACE)),
                ft.Row(
                    [
                        prefijo_tf,
                        ft.Container(width=1, height=28, bgcolor=ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE)),
                        numero_tf,
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
            spacing=6,
        ),
    )

    p1 = ft.Column(
        [
            ft.Text(t("gui_wizard_phone_title"), size=24, weight=ft.FontWeight.BOLD),
            ft.Text(t("gui_wizard_phone_body"), size=13),
            bloque_num,
            btn_continuar_tel,
            ft.Row([
                ft.TextButton(content=ft.Text(t("gui_wizard_btn_qr")), on_click=_al_login_qr),
            ], alignment=ft.MainAxisAlignment.CENTER),
        ],
        spacing=12,
        visible=True,
    )

    p2 = ft.Column(
        [
            ft.Text(t("gui_code_title"), size=22, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
            texto_enviado_a,
            ft.Row([campo_codigo], alignment=ft.MainAxisAlignment.CENTER),
            msg_codigo,
            texto_reenvio,
            ft.Row([btn_reenviar], alignment=ft.MainAxisAlignment.CENTER),
            ft.Button(
                content=ft.Text(t("gui_code_verify_btn"), weight=ft.FontWeight.W_600),
                bgcolor=COLOR_ACENTO,
                color=ft.Colors.WHITE,
                width=480,
                height=46,
                on_click=_al_verificar_codigo,
            ),
            ft.Row([
                ft.TextButton(content=ft.Text(t("gui_code_change_phone")), on_click=_al_cambiar_numero),
            ], alignment=ft.MainAxisAlignment.CENTER),
        ],
        spacing=12,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        visible=False,
    )

    p3 = ft.Column(
        [
            ft.Text(t("gui_2fa_title"), size=22, weight=ft.FontWeight.BOLD),
            ft.Text(t("gui_2fa_body"), size=13),
            pista_2fa_txt,
            pass_2fa_tf,
            error_2fa_txt,
            ft.Button(
                content=ft.Text(t("gui_2fa_submit_btn"), weight=ft.FontWeight.W_600),
                bgcolor=COLOR_ACENTO,
                color=ft.Colors.WHITE,
                width=480,
                height=46,
                on_click=_al_enviar_2fa,
            ),
        ],
        spacing=12,
        visible=False,
    )

    def _paso_numerado(num: str, texto: str) -> ft.Row:
        circulo = ft.Container(
            content=ft.Text(num, size=13, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
            width=26,
            height=26,
            border_radius=13,
            bgcolor=COLOR_ACENTO,
            alignment=ft.Alignment(0, 0),
        )
        return ft.Row([circulo, ft.Text(texto, size=13, expand=True)], spacing=10)

    p4 = ft.Column(
        [
            ft.Row([qr_marco], alignment=ft.MainAxisAlignment.CENTER),
            ft.Text(t("gui_qr_title"), size=22, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
            ft.Column(
                [
                    _paso_numerado("1", t("gui_qr_step_1")),
                    _paso_numerado("2", t("gui_qr_step_2")),
                    _paso_numerado("3", t("gui_qr_step_3")),
                ],
                spacing=10,
                width=380,
            ),
            ft.Text(t("gui_qr_auto_refresh"), size=12, text_align=ft.TextAlign.CENTER),
            ft.Row([
                ft.TextButton(content=ft.Text(t("gui_qr_prefer_phone")), on_click=_al_volver_telefono_desde_qr),
            ], alignment=ft.MainAxisAlignment.CENTER),
        ],
        spacing=12,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        visible=False,
    )

    return ft.Container(
        content=ft.Column([p1, p2, p3, p4, estado_login], spacing=12),
        padding=ft.Padding(12, 6, 12, 6),
    )


def _avatar_destino(destino) -> ft.Control:
    """Foto del canal o grupo; si no tiene, su inicial."""
    if destino.foto:
        return ft.Container(
            width=40, height=40, border_radius=20,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            content=ft.Image(src=destino.foto, width=40, height=40),
        )
    return ft.CircleAvatar(content=ft.Text((destino.titulo[:1] or "?").upper()), radius=20)


COLORES_PERMISO = {"ok": ft.Colors.GREEN, "error": ft.Colors.RED, "aviso": ft.Colors.AMBER}
ICONOS_PERMISO = {"ok": ft.Icons.CHECK_CIRCLE, "error": ft.Icons.ERROR, "aviso": ft.Icons.WARNING}


def _insignia_permiso(permiso) -> ft.Control | None:
    """Icono y texto corto del resultado de la comprobación, para la fila elegida."""
    if not permiso:
        return None
    nivel, texto, detalle = permiso
    if nivel == "comprobando":
        icono = ft.ProgressRing(width=14, height=14, stroke_width=2)
    else:
        icono = ft.Icon(ICONOS_PERMISO[nivel], size=16, color=COLORES_PERMISO[nivel])
    if nivel == "aviso" and texto == t("gui_dest_perm_corto_foro"):
        return ft.Container(content=icono, tooltip=detalle or None)
    fila = ft.Row([icono, ft.Text(texto, size=12, color=COLORES_PERMISO.get(nivel))], spacing=4, tight=True)
    return ft.Container(content=fila, tooltip=detalle or None)


def _tarjeta_destino(destino, seleccionado: bool, al_elegir, ultimo: bool = False,  # noqa: PLR0913, PLR0917
                     permiso=None, on_tema=None, tema_actual: str = "",
                     tema_bloqueado: bool = False) -> ft.Container:
    """Fila tocable de un canal o grupo, con su foto, nombre y tipo."""
    claves_tipo = {"canal": "gui_dest_canal", "guardados": "gui_dest_guardados_desc", "manual": "gui_dest_manual_tipo"}
    tipo = t(claves_tipo.get(destino.tipo, "gui_dest_grupo"))
    _colores_et = {"gui_dest_et_foro": ft.Colors.AMBER,
                   "gui_dest_et_creador": ft.Colors.GREEN}
    _badges = [ft.Container(
        content=ft.Text(tipo, size=10,
                         color=ft.Colors.with_opacity(0.85, ft.Colors.ON_SURFACE)),
        padding=ft.padding.Padding(6, 2, 6, 2),
        border_radius=6,
        bgcolor=ft.Colors.with_opacity(0.08, ft.Colors.ON_SURFACE))]
    for _clave in etiquetas_destino(destino):
        _col_txt = _colores_et.get(_clave, ft.Colors.with_opacity(0.85, ft.Colors.ON_SURFACE))
        _col_bg = (ft.Colors.with_opacity(0.18, _colores_et[_clave])
                   if _clave in _colores_et
                   else ft.Colors.with_opacity(0.08, ft.Colors.ON_SURFACE))
        _badges.append(ft.Container(
            content=ft.Text(t(_clave), size=10, color=_col_txt),
            padding=ft.padding.Padding(6, 2, 6, 2),
            border_radius=6,
            bgcolor=_col_bg))
    if ultimo:
        _badges.append(ft.Container(
            content=ft.Text(t("gui_dest_ultimo"), size=10,
                             color=ft.Colors.GREEN),
            padding=ft.padding.Padding(6, 2, 6, 2),
            border_radius=6,
            bgcolor=ft.Colors.with_opacity(0.18, ft.Colors.GREEN)))
    borde = ft.Border.all(2, COLOR_ACENTO if seleccionado else ft.Colors.TRANSPARENT)
    insignia = ft.Container(content=_insignia_permiso(permiso))
    controles = [
        _avatar_destino(destino),
        ft.Column(
            [ft.Text(destino.titulo, weight=ft.FontWeight.W_600),
             ft.Row(_badges, wrap=True, spacing=4, run_spacing=4)],
            spacing=0, expand=True,
        ),
    ]
    con_boton_tema = bool(destino.foro and seleccionado and on_tema is not None)
    if con_boton_tema:
        color = ft.Colors.RED if tema_bloqueado else ft.Colors.GREEN
        controles.append(ft.TextButton(
            content=ft.Row([
                ft.Icon(ft.Icons.CIRCLE, size=12, color=color),
                ft.Text("# " + (tema_actual or t("gui_dest_tema_general")), size=14),
            ], spacing=6),
            style=ft.ButtonStyle(color=ft.Colors.ON_SURFACE),
            tooltip=t("gui_dest_elegir_tema"),
            on_click=on_tema,
        ))
    controles.append(insignia)
    return ft.Container(
        content=ft.Row(controles, spacing=12),
        padding=10,
        border_radius=12,
        bgcolor=_superficie_tarjeta(),
        border=borde,
        on_click=None if con_boton_tema else (lambda _ev, d=destino: al_elegir(d)),
        data=(valor_canal(destino), insignia),
    )


ETIQUETAS_TIPO_DESTINO = (
    ("todos", "gui_dest_tab_todos"), ("canal", "gui_dest_tab_canales"), ("grupo", "gui_dest_tab_grupos"),
)
ERRORES_RED = (ErrorDeUso, OSError, RuntimeError, ValueError, RPCError, asyncio.TimeoutError)


class ControladorDestino:  # noqa: PLR0904 - un método por evento de la pantalla
    """Paso Destino del asistente: lista, búsqueda, temas, permisos y destino manual."""

    def __init__(self, ctx: ContextoAsistente, on_cambio_destino, *,
                 con_tema=True, permite_crear=True, con_recientes=False) -> None:
        self.ctx = ctx
        self._con_tema = con_tema
        self._permite_crear = permite_crear
        self._con_recientes = con_recientes
        self.recientes = ft.Row(spacing=6, wrap=True)
        self.selector_tema = ft.Dropdown(
            label=t("gui_dest_tema"), visible=False, options=[], value="", expand=True)
        self.on_cambio_destino = on_cambio_destino
        self.lista = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, height=320)
        self.permiso = {"valor": "", "nivel": "", "texto": "", "detalle": "", "origen": "lista"}
        self.perm_manual = ft.Text("", size=12)
        self.ticket = 0
        self.tema_ticket = 0
        self.candado = asyncio.Lock()
        self.estado = ft.Text("", size=13, visible=False)
        self.incluir = ft.Checkbox(label=t("gui_dest_incluir_miembro"), value=False)
        self.buscador = ft.TextField(
            label=t("gui_dest_buscar"), dense=True, prefix_icon=ft.Icons.SEARCH, expand=True)
        self.ultimo_guardado = str(ctx.config.get("canal") or "").strip()
        self._excepcion_primero = str(ctx.config.get("canal") or "").strip()
        self.tipo_activo = "todos"
        self.pestanas = ft.Row(spacing=4)
        self.reconocido = ft.Text("", size=12)
        self.destinos: list = []
        self.manuales: list = []
        self.cargados = False
        self.cargando = False
        self._temas_actuales: list = []
        self.boton_tema = ft.TextButton(
            content=ft.Text(t("gui_dest_tema_general"), size=14, weight=ft.FontWeight.W_600),
            icon=ft.Icons.LIST, visible=False, on_click=self._al_abrir_temas,
            tooltip=t("gui_dest_elegir_tema"),
            style=ft.ButtonStyle(
                color=ft.Colors.ON_SURFACE,
                bgcolor=ft.Colors.with_opacity(0.08, ft.Colors.ON_SURFACE),
                shape=ft.RoundedRectangleBorder(radius=10),
                padding=ft.padding.Padding(16, 10, 16, 10)))
        self.subiras = ft.Text("", size=13, weight=ft.FontWeight.W_600)
        self.boton_usar = ft.Button(content=ft.Text(t("gui_dest_usar")), visible=False, on_click=self._usar_manual)
        self.manual = _seccion_desplegable(t("gui_dest_manual"), [
            ft.Text(t("gui_guide_canal_help"), size=12),
            ft.ResponsiveRow([_campo_en_rejilla(ctx.campos["canal"], ancho_md=12)]),
            self.reconocido,
            self.boton_usar,
            self.perm_manual,
        ])
        self.incluir.on_change = self._al_cambiar_vista
        self.buscador.on_change = self._al_cambiar_vista
        self._repintar()
        ctx.estado_paso["cargar_destinos"] = self._cargar
        ctx.campos["canal"].on_change = self._al_escribir

    # ---- sesión y utilidades
    async def _con_sesion(self, validados: dict, operacion):
        return await sesion_para(validados["api_id"], validados["api_hash"]).con(operacion)

    async def _esperar_carga(self) -> None:
        while self.cargando:  # noqa: ASYNC110 - cargando es un indicador simple, no un Event
            await asyncio.sleep(0.3)

    def _al_cambiar_vista(self, _ev) -> None:
        self._repintar()
        self.ctx.page.update()

    def _elegir_tipo(self, tipo: str) -> None:
        self.tipo_activo = tipo
        self._repintar()
        self.ctx.page.update()

    def _escribir_manual(self, _ev) -> None:
        self.ctx.campos["canal"].value = str(self.buscador.value or "").strip()
        self.manual.expanded = True
        self._al_escribir(None)
        self.ctx.page.update()

    # ---- pintado
    def _permiso_para(self, valor: str):
        p = self.permiso
        if p["origen"] != "lista" or p["valor"] != valor or not p["nivel"]:
            return None
        return (p["nivel"], p["texto"], p["detalle"])

    def _visibles(self) -> list:
        por_rol = [
            destino_guardados(t("gui_dest_guardados")), *self.manuales,
            *filtrar_por_rol(self.destinos, bool(self.incluir.value)),
        ]
        _exc = str(self._excepcion_primero or "").strip()
        print("[VISIBLES] exc=", _exc, "| incluir=", self.incluir.value,
              "| por_rol=", [valor_canal(x) for x in por_rol])
        if _exc and not any(valor_canal(x) == _exc for x in por_rol):
            _d_exc = next((x for x in self.destinos if valor_canal(x) == _exc), None)
            if _d_exc is not None:
                por_rol = [*por_rol, _d_exc]
        return ordenar_ultimo_usado(
            filtrar_destinos(por_rol, self.buscador.value, self.tipo_activo), self.ultimo_guardado)

    def _pintar_lista(self, visibles: list, actual: str) -> None:
        if self.destinos and not visibles:
            self.lista.controls = [
                ft.Text(t("gui_dest_sin_resultados"), size=13),
                ft.TextButton(content=ft.Text(t("gui_dest_escribir_manual")), on_click=self._escribir_manual),
            ]
            return
        print("[PINTAR_LISTA] tema_id=", self.ctx.config.get("tema_id"),
              "| bloqueado=", tema_bloqueado(self.ctx.config, str(self.ctx.config.get("tema_id") or "")),
              "| cerrados=", self.ctx.config.get("temas_cerrados"))
        self.lista.controls = [
            _tarjeta_destino(
                d, actual == valor_canal(d), self._elegir, valor_canal(d) == self.ultimo_guardado,
                self._permiso_para(valor_canal(d)),
                on_tema=(lambda _e, _d=d: asyncio.create_task(self._abrir_temas_de(_d))),
                tema_actual=str(self.ctx.estado_paso.get("tema_nombre") or ""),
                tema_bloqueado=tema_bloqueado(self.ctx.config, str(self.ctx.config.get("tema_id") or "")))
            for d in visibles
        ]

    def _pestana(self, tipo: str, clave: str) -> ft.Container:
        activa = self.tipo_activo == tipo
        return ft.Container(
            content=ft.Text(
                t(clave),
                weight=ft.FontWeight.BOLD if activa else ft.FontWeight.NORMAL,
                color=COLOR_ACENTO if activa else ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE),
            ),
            padding=ft.Padding(14, 8, 14, 6),
            ink=True,
            border=ft.Border(bottom=ft.BorderSide(2, COLOR_ACENTO if activa else ft.Colors.TRANSPARENT)),
            on_click=lambda _e, tp=tipo: self._elegir_tipo(tp),
        )

    def _pintar_manual(self, visibles: list, actual: str) -> None:
        clave_rec = clave_reconocimiento(actual)
        parseado = parsear_destino_manual(actual)
        self.reconocido.value = t(clave_rec, valor=parseado.valor if parseado else "") if clave_rec else ""
        self.boton_usar.visible = parseado is not None and not any(
            valor_canal(x) == parseado.valor for x in self.manuales)
        if abrir_manual(self.cargados, sum(1 for d in visibles if d.tipo in ("canal", "grupo"))):
            self.manual.expanded = True

    def _repintar(self) -> None:
        actual = str(self.ctx.campos["canal"].value or "").strip()
        visibles = self._visibles()
        self._pintar_lista(visibles, actual)
        self.pestanas.controls = [self._pestana(tipo, clave) for tipo, clave in ETIQUETAS_TIPO_DESTINO]
        self.estado.visible = bool(self.estado.value)
        self._actualizar_subiras()
        self._pintar_manual(visibles, actual)
        if self._con_recientes:
            self._pintar_recientes()

    def _pintar_recientes(self) -> None:
        """Chips con los últimos destinos usados (máx. 3)."""
        items = list(self.ctx.config.get("destinos_recientes") or [])[:3]
        controles = []
        for it in items:
            did = str(it.get("id") or "").strip()
            tid = str(it.get("tema_id") or "").strip()
            if not did:
                continue
            d = next((x for x in self.destinos if valor_canal(x) == did), None)
            if d is None:
                continue
            texto = d.titulo or did
            def _elegir_reciente(_ev, _d=d, _tid=tid):
                self.ultimo_guardado = valor_canal(_d)
                if getattr(_d, "foro", False) and _tid:
                    self.ctx.estado_paso["tema_objetivo"] = _tid
                self._elegir(_d)
                self._excepcion_primero = valor_canal(_d)
                with contextlib.suppress(RuntimeError):
                    self._repintar()
            _activo = (valor_canal(d) == str(self.ultimo_guardado or ""))
            controles.append(ft.Chip(
                label=ft.Text(texto),
                tooltip=did,
                selected=_activo,
                on_select=_elegir_reciente))
        self.recientes.controls = controles
        self.recientes.visible = bool(controles)

    # ---- temas
    def _texto_tema(self, valor: str) -> str:
        return next((n for i, n in self._temas_actuales if str(i) == str(valor)), "")

    def _actualizar_subiras(self) -> None:
        nombre = self.ctx.estado_paso.get("destino_nombre") or self.ctx.campos["canal"].value
        tema = ""
        if self.boton_tema.visible:
            tema = self._texto_tema(str(self.ctx.estado_paso.get("tema_id") or "")) or t("gui_dest_tema_general")
        texto = destino_y_tema(nombre, tema)
        self.subiras.value = t("gui_dest_subiras", destino=texto) if texto else ""

    def _al_elegir_tema(self, tid: str, nombre: str) -> None:
        self.ctx.estado_paso.pop("tema_objetivo", None)
        self.ctx.estado_paso["tema_id"] = tid
        self.ctx.estado_paso["tema_nombre"] = nombre or t("gui_dest_tema_general")
        self.ctx.config["tema_id"] = tid
        self.ctx.config["tema_nombre"] = nombre or t("gui_dest_tema_general")
        self.ctx.config["temas_cerrados"] = dict(self.ctx.estado_paso.get("temas_cerrados", {}))
        self.ctx.estado_paso["tema_id"] = tid
        self.ctx.estado_paso["tema_nombre"] = nombre or t("gui_dest_tema_general")
        self.ctx.estado_paso["tema_bloqueado"] = bool(
            self.ctx.config["temas_cerrados"].get(str(tid), False))
        self.ctx.config["tema_bloqueado"] = self.ctx.estado_paso["tema_bloqueado"]
        self.ctx.config["temas_cerrados"] = dict(self.ctx.estado_paso.get("temas_cerrados", {}))
        self.boton_tema.content = ft.Text(nombre or t("gui_dest_tema_general"), size=14, weight=ft.FontWeight.W_600)
        self._actualizar_subiras()
        if callable(self.on_cambio_destino):
            self.on_cambio_destino(None)
        with contextlib.suppress(RuntimeError):
            self._repintar()
        self.ctx.page.update()

    async def _abrir_temas_de(self, destino) -> None:
        self._preparar_tema(destino)
        await self._cargar_temas(valor_canal(destino), self.tema_ticket)
        self._al_abrir_temas(None)

    def _al_abrir_temas(self, _ev=None) -> None:
        page = self.ctx.page
        buscador = ft.TextField(hint_text=t("gui_dest_buscar_tema"), dense=True, expand=True)
        contador = ft.Text("", size=12, color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
        lista = ft.ListView(spacing=4, height=340)

        def _elegir(_e, _i, _n, dlg) -> None:
            dlg.open = False
            self._al_elegir_tema(_i, _n)
            with contextlib.suppress(RuntimeError):
                self._repintar()
            page.update()

        def pintar(q="") -> None:
            vis = [(i, n) for i, n in self._temas_actuales if q.lower() in n.lower()]
            lista.controls = []
            for i, n in vis:
                activo = str(self.ctx.estado_paso.get("tema_id") or "") == i
                lista.controls.append(ft.TextButton(
                    content=ft.Row([ft.Text(n + ("  ✓" if activo else ""), size=14)],
                                   alignment=ft.MainAxisAlignment.START),
                    style=ft.ButtonStyle(color=ft.Colors.ON_SURFACE),
                    on_click=lambda _e, _i=i, _n=n: _elegir(_e, _i, _n, dialogo)))
            contador.value = t("gui_dest_temas_contador", n=len(vis), t=len(self._temas_actuales))
            page.update()

        buscador.on_change = lambda e: pintar(e.control.value or "")

        def _nuevo(_e) -> None:
            dialogo.open = False
            page.update()
            self._al_abrir_crear_tema()

        _crear_switch = ft.Switch(label=t("gui_dest_nuevo_tema"), value=False)
        _campo_nuevo = ft.TextField(hint_text=t("gui_dest_nuevo_tema"), dense=True, expand=True)
        _boton_crear_nuevo = ft.FilledButton(
            content=ft.Text(t("gui_dest_crear_tema")), disabled=True)
        _ayuda_nuevo = ft.Text(t("gui_dest_crear_tema_ayuda"), size=12,
                               color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
        _error_nuevo = ft.Text("", size=12, color=ft.Colors.RED, visible=False)
        _fila_nuevo = ft.Column([
            ft.Row([_campo_nuevo, _boton_crear_nuevo], spacing=8),
            _ayuda_nuevo, _error_nuevo], spacing=6, visible=False)

        def _on_switch(e) -> None:
            _fila_nuevo.visible = bool(e.control.value)
            page.update()

        _crear_switch.on_change = _on_switch

        async def _crear_nuevo(_e) -> None:
            nombre = str(_campo_nuevo.value or "").strip()
            if not nombre:
                return
            _error_nuevo.visible = False
            valor = str(self.ctx.campos["canal"].value or "").strip()
            try:
                validados = _validados_api_asistente(self.ctx.config, self.ctx.campos)
                nuevo_id = await asyncio.wait_for(
                    self._con_sesion(validados, lambda c: crear_tema(c, valor, nombre)), 20)
            except ERRORES_RED as exc:
                _error_nuevo.value = t(exc.clave, **exc.datos)
                _error_nuevo.visible = True
                page.update()
                return
            except asyncio.TimeoutError:
                _error_nuevo.value = t("err_crear_tema", error="timeout")
                _error_nuevo.visible = True
                page.update()
                return
            if nuevo_id:
                self.ctx.estado_paso["tema_objetivo"] = str(nuevo_id)
                dialogo.open = False
                page.update()
                self._cargar_temas(valor, self.tema_ticket)

        _campo_nuevo.on_change = lambda e: setattr(
            _boton_crear_nuevo, "disabled", not bool((e.control.value or "").strip()))
        _boton_crear_nuevo.on_click = lambda e: asyncio.create_task(_crear_nuevo(e))
        _bloque_crear = ft.Container(
            content=ft.Column([_crear_switch, _fila_nuevo], spacing=6, tight=True),
            visible=self._permite_crear)
        _contenido = ft.Container(
            content=ft.Column([buscador, contador, lista, _bloque_crear], spacing=8, tight=True),
            width=520, height=520)
        dialogo = ft.AlertDialog(
            modal=True, title=ft.Text(t("gui_dest_elegir_tema")),
            content=_contenido,
            actions=[ft.TextButton(content=ft.Text(t("gui_btn_cancelar")),
                                   on_click=lambda _e: (setattr(dialogo, "open", False), page.update()))],
        )
        pintar("")
        if dialogo not in page.overlay:
            page.overlay.append(dialogo)
        dialogo.open = True
        page.update()

    def _al_abrir_crear_tema(self, _ev=None) -> None:
        page = self.ctx.page
        campo = ft.TextField(hint_text=t("gui_dest_nuevo_tema"), dense=True, expand=True)
        ayuda = ft.Text(t("gui_dest_crear_tema_ayuda"), size=12,
                        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
        error = ft.Text("", size=12, color=ft.Colors.RED, visible=False)

        async def _crear(_e) -> None:
            nombre = str(campo.value or "").strip()
            if not nombre:
                return
            valor = str(self.ctx.campos["canal"].value or "").strip()
            try:
                validados = _validados_api_asistente(self.ctx.config, self.ctx.campos)
                nuevo_id = await asyncio.wait_for(
                    self._con_sesion(validados, lambda c: crear_tema(c, valor, nombre)), 20)
            except ERRORES_RED as exc:
                error.value = t(exc.clave, **exc.datos)
                error.visible = True
                page.update()
                return
            except asyncio.TimeoutError:
                error.value = t("err_crear_tema", error="timeout")
                error.visible = True
                page.update()
                return
            if nuevo_id:
                self.ctx.estado_paso["tema_objetivo"] = str(nuevo_id)
                dialogo.open = False
                page.update()
                self._cargar_temas(valor, self.tema_ticket)

        dialogo = ft.AlertDialog(
            modal=True, title=ft.Text(t("gui_dest_crear_tema_titulo")),
            content=ft.Column([campo, ayuda, error], spacing=8, tight=True),
            actions=[ft.TextButton(content=ft.Text(t("gui_btn_cancelar")),
                                   on_click=lambda _e: (setattr(dialogo, "open", False), page.update())),
                     ft.FilledButton(content=ft.Text(t("gui_dest_crear_tema")), on_click=_crear)],
        )
        if dialogo not in page.overlay:
            page.overlay.append(dialogo)
        dialogo.open = True
        page.update()

    def _mostrar_temas(self, valor: str, temas: list) -> None:
        self._temas_actuales = [(str(tid if tid is not None else ""), titulo)
                                for tid, titulo in opciones_tema(temas, t("gui_dest_tema_general"))]
        self.ctx.estado_paso["temas_cerrados"] = {
            str(t.id): bool(getattr(t, "cerrado", False)) for t in temas}
        self.ctx.config["temas_cerrados"] = dict(self.ctx.estado_paso["temas_cerrados"])
        claves = {k for k, _ in self._temas_actuales}
        guardado = str(self.ctx.config.get("tema_id") or "")
        mismo = valor == str(self.ctx.config.get("canal") or "").strip()
        objetivo = str(self.ctx.estado_paso.get("tema_objetivo") or "")
        if objetivo and objetivo in claves:
            elegido = objetivo
        elif mismo and guardado in claves:
            elegido = guardado
        else:
            elegido = ""
        nombre = self._texto_tema(elegido)
        self.ctx.estado_paso["tema_id"] = elegido
        self.ctx.estado_paso["tema_nombre"] = nombre if elegido else (
            t("gui_dest_tema_general") if self.ctx.estado_paso.get("es_foro") else "")
        self.ctx.config["tema_id"] = str(elegido or "")
        self.ctx.config["tema_nombre"] = self.ctx.estado_paso["tema_nombre"]
        self.ctx.config["tema_bloqueado"] = tema_bloqueado(self.ctx.config, elegido)
        print("[MOSTRAR_TEMAS] valor=", valor, "| elegido=", elegido,
              "| tema_nombre=", self.ctx.estado_paso.get("tema_nombre"),
              "| temas_cerrados=", self.ctx.config.get("temas_cerrados"),
              "| bloqueado=", self.ctx.config.get("tema_bloqueado"))
        with contextlib.suppress(RuntimeError):
            self._repintar()
        self.boton_tema.visible = True
        self.boton_tema.content = ft.Text(nombre or t("gui_dest_tema_general"), size=14, weight=ft.FontWeight.W_600)
        self._actualizar_subiras()
        self.ctx.page.update()

    async def _cargar_temas(self, valor: str, mi: int) -> None:
        try:
            await self._esperar_carga()
            async with self.candado:
                if mi != self.tema_ticket:
                    return
                validados = _validados_api_asistente(self.ctx.config, self.ctx.campos)
                temas = await asyncio.wait_for(
                    self._con_sesion(validados, lambda c: temas_de_destino(c, valor)), 20)
        except ERRORES_RED:
            return
        if mi == self.tema_ticket:
            self._mostrar_temas(valor, temas)

    def _preparar_tema(self, destino) -> None:
        self.tema_ticket += 1
        self.boton_tema.visible = False
        self._temas_actuales = []
        self.ctx.estado_paso["tema_id"] = None
        self.ctx.estado_paso["tema_nombre"] = ""
        self.ctx.estado_paso["tema_bloqueado"] = False
        self.ctx.config["tema_bloqueado"] = False
        self.ctx.config["temas_cerrados"] = {}
        self.ctx.estado_paso["es_foro"] = bool(getattr(destino, "foro", False))
        self.ctx.estado_paso["temas_cerrados"] = {}
        if getattr(destino, "foro", False):
            asyncio.create_task(self._cargar_temas(valor_canal(destino), self.tema_ticket))

    # ---- destino manual
    async def _completar_manual(self, nuevo) -> None:
        try:
            validados = _validados_api_asistente(self.ctx.config, self.ctx.campos)
            completo = await asyncio.wait_for(
                self._con_sesion(validados, lambda c: completar_destino_manual(c, nuevo)), 20)
        except ERRORES_RED:
            return
        if completo == nuevo or str(self.ctx.campos["canal"].value or "").strip() != valor_canal(nuevo):
            return
        self.manuales[:] = [completo if valor_canal(x) == valor_canal(nuevo) else x for x in self.manuales]
        self._elegir(completo)
        self.ctx.page.update()

    def _usar_manual(self, _ev) -> None:
        reconocido_ok = parsear_destino_manual(self.ctx.campos["canal"].value)
        if reconocido_ok is None:
            return
        existente = buscar_en_lista(self.destinos, reconocido_ok.valor)
        if existente is not None:
            self._elegir(existente)
            self.ctx.page.update()
            return
        nuevo = destino_desde_manual(reconocido_ok)
        self.manuales[:] = [x for x in self.manuales if valor_canal(x) != valor_canal(nuevo)] + [nuevo]
        self._elegir(nuevo)
        asyncio.create_task(self._completar_manual(nuevo))
        self.ctx.page.update()

    # ---- permisos
    def _pintar_insignias(self) -> None:
        for fila in self.lista.controls:
            datos = getattr(fila, "data", None)
            if isinstance(datos, tuple):
                valor, insignia = datos
                insignia.content = _insignia_permiso(self._permiso_para(valor))

    def _fijar_permiso(self, valor: str, nivel: str, clave_corta: str, detalle: str = "",
                       origen: str = "lista") -> None:
        self.permiso.update(valor=valor, nivel=nivel, texto=t(clave_corta) if clave_corta else "",
                            detalle=detalle, origen=origen)
        self.perm_manual.value = (detalle or self.permiso["texto"]) if origen == "manual" else ""
        self.perm_manual.color = COLORES_PERMISO.get(nivel)
        self._pintar_insignias()

    def _aplicar_resultado(self, valor: str, resultado, origen: str) -> None:
        estado_r, clave_r = (
            (resultado.estado, resultado.clave) if resultado
            else ("no_comprobado", "gui_dest_perm_no_comprobado")
        )
        self.ctx.estado_paso["destino_permitido"] = estado_r != "sin_permiso"
        nivel, clave_corta = resumen_permiso(estado_r, clave_r)
        detalle = t(clave_r) if clave_r else t("gui_dest_perm_ok")
        self._fijar_permiso(valor, nivel, clave_corta, detalle, origen)
        self.ctx.sincronizar()
        self.ctx.page.update()

    async def _verificar(self, valor: str, mi: int, espera: float, origen: str) -> None:
        resultado = None
        try:
            if espera:
                await asyncio.sleep(espera)
            if mi != self.ticket:
                return
            self._fijar_permiso(valor, "comprobando", "gui_dest_perm_corto_checking", origen=origen)
            self.ctx.page.update()
            await self._esperar_carga()
            async with self.candado:
                if mi != self.ticket:
                    return
                validados = _validados_api_asistente(self.ctx.config, self.ctx.campos)
                resultado = await asyncio.wait_for(
                    self._con_sesion(validados, lambda c: verificar_destino(c, valor)), 20)
        except ERRORES_RED:
            resultado = None
        if mi == self.ticket:
            self._aplicar_resultado(valor, resultado, origen)

    def _programar_verificacion(self, valor: str, espera: float, origen: str) -> None:
        self.ticket += 1
        sin_consulta = not valor or valor.lower() == "me"
        self.ctx.estado_paso["destino_permitido"] = sin_consulta
        self._fijar_permiso("", "", "", origen=origen)
        if not sin_consulta:
            asyncio.create_task(self._verificar(valor, self.ticket, espera, origen))

    # ---- elegir y escribir
    def _elegir(self, destino) -> None:
        self._excepcion_primero = ""
        self.ctx.campos["canal"].value = valor_canal(destino)
        self.ctx.estado_paso["destino_nombre"] = destino.titulo
        self._programar_verificacion(valor_canal(destino), 0, "lista")
        self._preparar_tema(destino)
        self._repintar()
        self.on_cambio_destino(None)

    def _al_escribir(self, ev) -> None:
        self.ctx.estado_paso["destino_nombre"] = ""
        self.boton_tema.visible = False
        self._temas_actuales = []
        self.ctx.estado_paso["tema_id"] = None
        self._programar_verificacion(str(self.ctx.campos["canal"].value or "").strip(), 0.8, "manual")
        self._repintar()
        self.on_cambio_destino(ev)

    # ---- carga de la lista
    def _al_listo(self, nueva: list) -> None:
        self.destinos[:] = nueva
        self.cargados = True
        self.estado.value = "" if nueva else t("gui_dest_empty")
        self._repintar()
        self.ctx.page.update()

    def _al_fotos(self, nuevas: dict) -> None:
        self.destinos[:] = aplicar_fotos(self.destinos, nuevas)
        self._repintar()
        self.ctx.page.update()

    async def _cargar(self, _ev=None) -> None:
        if self.cargando:
            return
        self.cargando = True
        try:
            async with self.candado:
                await self._cargar_lista()
        finally:
            self.cargando = False

    async def _cargar_lista(self) -> None:
        self.estado.value = t("gui_dest_loading")
        self.estado.color = None
        try:
            validados = _validados_api_asistente(self.ctx.config, self.ctx.campos)
            guardados = await asyncio.to_thread(cargar_destinos_cache, validados["api_id"])
            if guardados:
                self.destinos[:] = guardados
            else:
                self.lista.controls = []
            self._repintar()
            self.ctx.page.update()
            encontrados = await self._con_sesion(validados, lambda c: listar_destinos(
                c, incluir_miembro=True, carpeta_fotos=carpeta_fotos_destinos(),
                fotos_solo_admin=True, al_listo=self._al_listo, al_fotos=self._al_fotos))
            await asyncio.to_thread(guardar_destinos_cache, validados["api_id"], encontrados)
        except (ErrorDeUso, OSError, RuntimeError, ValueError, RPCError, sqlite3.OperationalError) as exc:
            _mostrar_error_asistente(self.estado, exc)
        else:
            self.destinos[:] = encontrados
            self.cargados = True
            self.estado.value = "" if encontrados else t("gui_dest_empty")
            self._repintar()
        self.ctx.page.update()

    def construir(self) -> ft.Container:
        _cabecera = ([] if self._con_recientes else [
            ft.Text(t("gui_wizard_step_dest_title"), size=22, weight=ft.FontWeight.BOLD),
            ft.Text(t("gui_wizard_step_dest_body"), size=13),
        ])
        return _tarjeta([
            *_cabecera,
            self.estado,
            self.recientes if self._con_recientes else ft.Container(),
            self.pestanas,
            ft.Row([
                self.buscador,
                ft.IconButton(icon=ft.Icons.REFRESH, tooltip=t("gui_dest_refresh"), on_click=self._cargar),
            ]),
            self.lista,
            ft.Container(),
            self.subiras,
            self.incluir,
            self.manual,
        ])


def _paso_destino_widget(ctx: ContextoAsistente, on_cambio_destino) -> ft.Container:
    return ControladorDestino(ctx, on_cambio_destino, con_tema=True, permite_crear=False).construir()


def _construir_pasos_visuales(ctx: ContextoAsistente):  # noqa: C901
    estado_api = ft.Text("", size=13, selectable=True)
    estado_login = ft.Text("", size=13, selectable=True)
    resumen_cuenta_txt = ft.Text("", weight=ft.FontWeight.BOLD)
    resumen_destino_txt = ft.Text("", weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.RIGHT)
    resumen_id_txt = ft.Text(
        "", size=12, visible=False, text_align=ft.TextAlign.RIGHT,
        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE),
    )

    def _on_cambio_destino(_ev) -> None:
        ctx.sincronizar()
        ctx.page.update()

    async def _cargar_cuenta_asistente() -> None:
        try:
            api_id = int(ctx.campos["api_id"].value)
            api_hash = str(ctx.campos["api_hash"].value or "")
            cuenta = await asyncio.wait_for(
                sesion_para(api_id, api_hash).con(cuenta_de_cliente), 20)
        except (TypeError, ValueError, OSError, asyncio.TimeoutError):
            cuenta = None
        if cuenta is not None:
            ctx.estado_paso["cuenta"] = cuenta
            _refrescar_resumen()
            ctx.page.update()

    def _refrescar_resumen() -> None:
        resumen_cuenta_txt.value = str(ctx.campos["api_id"].value or t("not_configured")).strip()
        if ctx.estado_paso.get("cuenta") is None:
            api_id_txt = str(ctx.campos["api_id"].value or "").strip()
            api_hash_txt = str(ctx.campos["api_hash"].value or "").strip()
            if api_id_txt.isdigit() and api_hash_txt:
                asyncio.create_task(_cargar_cuenta_asistente())
        canal_actual = str(ctx.campos["canal"].value or "").strip()
        mismo_guardado = canal_actual == str(ctx.config.get("canal") or "").strip()
        nombre_guardado = str(ctx.config.get("canal_nombre") or "") if mismo_guardado else ""
        base = texto_resumen_destino(
            ctx.estado_paso.get("destino_nombre") or nombre_guardado, ctx.campos["canal"].value,
            t("gui_dest_guardados"), t("not_configured"))
        elegido = ctx.estado_paso.get("tema_id")
        general = t("gui_dest_tema_general") if ctx.estado_paso.get("es_foro") else ""
        mismo_canal = str(ctx.campos["canal"].value or "").strip() == str(ctx.config.get("canal") or "").strip()
        if elegido:
            tema = str(ctx.estado_paso.get("tema_nombre") or "")
        elif elegido == "":
            tema = general
        elif mismo_canal:
            tema = str(ctx.config.get("tema_nombre") or "") if ctx.config.get("tema_id") else general
        else:
            tema = general
        es_me = str(ctx.campos["canal"].value or "").strip().lower() == "me"
        texto = destino_y_tema(base, "" if es_me else tema)
        resumen_destino_txt.value = texto
        mostrar_id = bool(canal_actual) and not es_me and base != canal_actual
        resumen_id_txt.value = canal_actual if mostrar_id else ""
        resumen_id_txt.visible = mostrar_id
        if ctx.estado_paso.get("_listo"):
            _actualizar_listo(ctx)

    pasos = (
        _paso_bienvenida_widget(ctx),
        _paso_api_widget(ctx, estado_api),
        _paso_login_widget(ctx, estado_login),
        _paso_destino_widget(ctx, _on_cambio_destino),
        _paso_listo_widget(ctx, resumen_cuenta_txt, resumen_destino_txt, resumen_id_txt),
    )
    return pasos, _refrescar_resumen


def _aviso_para_paso(paso: int, habilitado: bool) -> str:
    clave = clave_aviso_paso(paso, habilitado)
    return t(clave) if clave else ""


def _crear_botones_asistente(ir_a_subida):
    return {
        "atras": ft.TextButton(content=ft.Text(t("gui_wizard_btn_atras"))),
        "empezar": ft.Button(
            content=ft.Text(t("gui_wizard_btn_empezar"), weight=ft.FontWeight.W_600),
            bgcolor=COLOR_ACENTO, color=ft.Colors.WHITE, expand=True,
        ),
        "continuar": ft.Button(
            content=ft.Text(t("gui_wizard_btn_continuar")),
            bgcolor=COLOR_ACENTO, color=ft.Colors.WHITE,
        ),
        "guardar": ft.Button(
            content=ft.Text(t("gui_wizard_btn_guardar_ir")),
            icon=ft.Icons.CHECK, bgcolor=COLOR_ACENTO, color=ft.Colors.WHITE,
        ),
        "subida": ft.Button(
            content=ft.Text(t("gui_wizard_btn_go_upload"), weight=ft.FontWeight.W_600),
            icon=ft.Icons.UPLOAD, bgcolor=COLOR_ACENTO, color=ft.Colors.WHITE, expand=True,
            on_click=ir_a_subida,
        ),
    }


def _puede_mover_asistente(fn_paso, btns: dict) -> bool:
    if fn_paso is not avanzar_paso:
        return True
    return not (btns["empezar"].disabled or btns["continuar"].disabled)


def _guardar_asistente_ok(
        config: dict, campos: dict, idioma_val: str, al_guardar_ok,
        elegido: ElegidoDestino | None = None) -> bool:
    if not guardar_formulario(config, campos, idioma_val, elegido):
        return False
    if callable(al_guardar_ok):
        al_guardar_ok()
    return True


def construir_pantalla_asistente(  # noqa: C901, PLR0915 - pendiente de dividir
    config: dict, page: ft.Page, ir_a_subida, al_guardar_ok, al_cambiar_idioma=None,
) -> ft.Column:
    """Asistente paso a paso para dejar listas credenciales, sesion, destino e idioma."""
    paso = paso_inicial_desarrollo()
    campos = crear_formulario(config)
    estado_paso = {
        "api_verificado": credenciales_api_completas(
            str(config.get("api_id") or ""), str(config.get("api_hash") or ""),
        ),
        "sesion_verificada": False,
    }
    idioma = ft.Dropdown(
        label=t("gui_label_idioma"), value=traductor.idioma, expand=True,
        options=[ft.dropdown.Option(clave, nombre) for clave, nombre in IDIOMAS],
    )
    segmentos_paso = [
        ft.Container(
            width=28,
            height=4,
            border_radius=4,
            bgcolor=COLOR_ACENTO if i <= paso else ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE),
        )
        for i in range(1, TOTAL_PASOS_ASISTENTE + 1)
    ]
    barra_paso = ft.Row(segmentos_paso, alignment=ft.MainAxisAlignment.CENTER, spacing=6)
    texto_paso = ft.Text("", visible=False)
    aviso_bloqueo = ft.Text("", size=12, color=ft.Colors.AMBER)
    btns = _crear_botones_asistente(ir_a_subida)
    flecha_atras = ft.IconButton(icon=ft.Icons.ARROW_BACK, tooltip=t("gui_wizard_btn_atras"))
    flecha_adelante = ft.IconButton(icon=ft.Icons.ARROW_FORWARD, icon_color=COLOR_ACENTO)

    def _sincronizar_flechas() -> None:
        en_guardar = bool(btns["guardar"].visible)
        hay_adelante = en_guardar or bool(btns["continuar"].visible)
        activo = btns["guardar"] if en_guardar else btns["continuar"]
        flecha_atras.opacity = 1 if btns["atras"].visible else 0
        flecha_atras.disabled = not btns["atras"].visible
        flecha_adelante.opacity = 1 if hay_adelante else 0
        flecha_adelante.disabled = (not hay_adelante) or bool(activo.disabled)
        flecha_adelante.tooltip = activo.content.value
    ref_pasos, ref_resumen = [None], [None]
    page.data = estado_paso

    def _sincronizar() -> None:
        if ref_pasos[0] is not None:
            for idx, bloque in enumerate(ref_pasos[0], start=1):
                bloque.visible = idx == paso
        for idx_seg, seg in enumerate(segmentos_paso, start=1):
            seg.bgcolor = COLOR_ACENTO if idx_seg <= paso else ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE)
        btns["atras"].visible = PASO_BIENVENIDA < paso < PASO_LISTO
        btns["empezar"].visible = paso == PASO_BIENVENIDA
        btns["guardar"].visible = paso == PASO_DESTINO
        nombre_destino = str(estado_paso.get("destino_nombre") or "")
        btns["guardar"].content.value = (
            t("gui_wizard_btn_continuar_con", nombre=abreviar(nombre_destino)) if nombre_destino
            else t("gui_wizard_btn_guardar_ir")
        )
        btns["subida"].visible = paso == PASO_LISTO
        habilitado = puede_avanzar_paso(paso, EstadoPasoAsistente(
            api_id_texto=campos["api_id"].value or "",
            api_hash_texto=campos["api_hash"].value or "",
            api_verificado=estado_paso["api_verificado"],
            sesion_verificada=estado_paso["sesion_verificada"],
            canal_texto=campos["canal"].value or "",
            idioma_texto=idioma.value or "es",
            destino_permitido=estado_paso.get("destino_permitido", True),
        ))
        btns["empezar"].disabled = btns["continuar"].disabled = btns["guardar"].disabled = not habilitado
        btns["continuar"].visible = continuar_visible(paso, habilitado)
        _pintar_botones(btns["empezar"], btns["continuar"], btns["guardar"])
        _sincronizar_flechas()
        aviso_bloqueo.value = (
            "" if paso == PASO_DESTINO and (campos["canal"].value or "").strip()
            else _aviso_para_paso(paso, habilitado)
        )
        if paso == PASO_LOGIN:
            asyncio.create_task(cerrar_todas())
        cargar = estado_paso.get("cargar_destinos")
        if paso == PASO_DESTINO and callable(cargar) and not estado_paso.get("destinos_pedidos"):
            estado_paso["destinos_pedidos"] = True
            asyncio.create_task(cargar())
        if paso == PASO_LISTO and ref_resumen[0] is not None:
            ref_resumen[0]()

    pasos_controles, refrescar_resumen = _construir_pasos_visuales(
        ContextoAsistente(config, campos, idioma, page, estado_paso, _sincronizar, al_cambiar_idioma),
    )
    ref_pasos[0], ref_resumen[0] = pasos_controles, refrescar_resumen

    def _avanzar_tras_login() -> None:
        nonlocal paso
        if paso == PASO_LOGIN:
            paso = avanzar_paso(paso)
            _sincronizar()
            page.update()

    estado_paso["avanzar"] = _avanzar_tras_login

    def _mover(fn_paso):
        def _handler(_ev):
            nonlocal paso
            _sincronizar()
            if _puede_mover_asistente(fn_paso, btns):
                nuevo = fn_paso(paso)
                if debe_soltar_login(paso, nuevo):
                    soltar = estado_paso.get("soltar_login")
                    if callable(soltar):
                        soltar()
                paso = nuevo
                _sincronizar()
            page.update()
        return _handler

    def _guardar_y_avanzar(_ev):
        nonlocal paso
        _sincronizar()
        if not btns["guardar"].disabled and _guardar_asistente_ok(
            config, campos, idioma.value, al_guardar_ok, elegido_desde_estado(estado_paso),
        ):
            paso = PASO_LISTO
            _sincronizar()
        page.update()

    btns["atras"].on_click = _mover(retroceder_paso)
    btns["empezar"].on_click = _mover(avanzar_paso)
    btns["continuar"].on_click = _mover(avanzar_paso)
    btns["guardar"].on_click = _guardar_y_avanzar

    def _al_adelante(ev) -> None:
        if btns["guardar"].visible:
            _guardar_y_avanzar(ev)
        else:
            _mover(avanzar_paso)(ev)

    flecha_atras.on_click = _mover(retroceder_paso)
    flecha_adelante.on_click = _al_adelante
    _sincronizar()

    contenido = ft.Column(
        [
            ft.Text(t("gui_wizard_nav"), size=26, weight=ft.FontWeight.BOLD, visible=False),
            ft.Row(
                [flecha_atras, barra_paso, texto_paso, flecha_adelante],
                alignment=ft.MainAxisAlignment.CENTER, spacing=16,
            ),
            *pasos_controles,
            aviso_bloqueo,
            ft.Row([btns["empezar"], btns["subida"]], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ],
        spacing=16,
        expand=True,
    )
    return ft.Column(
        [ft.Container(content=contenido, width=ANCHO_ASISTENTE, expand=True)],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        width=ANCHO_CONTENIDO,
        expand=True,
    )


def _seccion_ajustes(titulo: str, controles: list) -> ft.Column:
    return ft.Column(
        [ft.Text(titulo, size=17, weight=ft.FontWeight.W_600),
         _tarjeta(controles)], spacing=8)


def _ruta_sesion() -> str:
    return SESSION_NAME + ".session"


def _borrar_sesion_local(api_id: int | None) -> None:
    for sufijo in (".session", ".session-journal", ".session-wal", ".session-shm"):
        with contextlib.suppress(OSError):
            os.remove(SESSION_NAME + sufijo)
    if api_id:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(tempfile.gettempdir(),
                                   "telegram_uploader_fotos",
                                   f"cuenta_{api_id}.jpg"))


def _cuenta_seccion(config: dict, estado: ft.Text, actualizar) -> ft.Column:  # noqa: C901, PLR0915
    """Cuenta real (nombre/teléfono/foto) y Cerrar sesión con confirmación."""
    api_id = config.get("api_id")
    api_hash = str(config.get("api_hash") or "")
    avatar = ft.CircleAvatar(radius=24,
                             content=ft.Text("", size=16, weight=ft.FontWeight.W_600))
    nombre = ft.Text(t("gui_cuenta_cargando") if api_id else t("gui_cuenta_no_disponible"),
                     size=15, weight=ft.FontWeight.W_600)
    sub = ft.Text("", size=12,
                  color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
    boton = ft.TextButton(content=ft.Text(t("gui_ajustes_cerrar_sesion")),
                          disabled=not api_id)

    async def _cargar() -> None:
        if not api_id:
            return
        try:
            cuenta = await asyncio.wait_for(
                sesion_para(int(api_id), api_hash).con(cuenta_de_cliente), 20)
        except (TypeError, ValueError, OSError, asyncio.TimeoutError):
            cuenta = None
        if cuenta is None:
            nombre.value = t("gui_cuenta_no_disponible")
        else:
            nombre.value = str(getattr(cuenta, "nombre", "") or "") or str(api_id)
            telefono = str(getattr(cuenta, "telefono", "") or "")
            _plan = t("gui_cuenta_premium") if getattr(cuenta, "premium", False) else t("gui_cuenta_gratis")
            if getattr(cuenta, "restricted", False):
                _plan += " · " + t("gui_cuenta_restringida")
            sub.value = ((enmascarar_telefono(telefono) + " · " if telefono else "")
                         + f"api_id {api_id} · " + _plan)
            foto = getattr(cuenta, "foto", None)
            if foto:
                avatar.foreground_image_src = str(foto)
            else:
                inicial = (nombre.value or "?")[:1].upper()
                avatar.content = ft.Text(inicial, size=14, weight=ft.FontWeight.W_600)
        actualizar()

    if api_id:
        try:
            asyncio.create_task(_cargar())
        except RuntimeError:
            pass

    def _cancelar(_e):
        with contextlib.suppress(RuntimeError):
            dialogo.open = False
        actualizar()

    async def _confirmar(_e):
        if _ESTADO_SUBIDA["subiendo"]:
            _pg = getattr(nombre, "page", None)
            if _pg is not None:
                with contextlib.suppress(Exception):
                    _bar = ft.SnackBar(content=ft.Text(t("gui_cerrar_sesion_ocupado")))
                    _pg.overlay.append(_bar)
                    _bar.open = True
                    _pg.update()
            return
        with contextlib.suppress(RuntimeError):
            await cerrar_todas()
        _borrar_sesion_local(api_id)
        dialogo.open = False
        boton.disabled = True
        estado.value = t("gui_cerrar_sesion_hecho")
        estado.color = ft.Colors.GREEN
        actualizar()

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Text(t("gui_cerrar_sesion_titulo")),
        content=ft.Text(t("gui_cerrar_sesion_texto")),
        actions=[
            ft.TextButton(content=ft.Text(t("gui_cerrar_sesion_cancelar")),
                          on_click=_cancelar),
            ft.FilledButton(content=ft.Text(t("gui_cerrar_sesion_confirmar")),
                            on_click=_confirmar),
        ],
    )

    def _pedir_cierre(_e):
        page = getattr(nombre, "page", None)
        if page is None:
            return
        if _ESTADO_SUBIDA["subiendo"]:
            with contextlib.suppress(Exception):
                _bar = ft.SnackBar(content=ft.Text(t("gui_cerrar_sesion_ocupado")))
                page.overlay.append(_bar)
                _bar.open = True
                page.update()
            return
        if dialogo not in page.overlay:
            page.overlay.append(dialogo)
        dialogo.open = True
        page.update()

    boton.on_click = _pedir_cierre
    return ft.Column([
        ft.Row([avatar, ft.Column([nombre, sub], spacing=0, expand=True), boton],
               spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
    ], spacing=4)

def _destino_seccion(config: dict, campos: dict, idioma, estado: ft.Text, actualizar, marcar_cambios, pendiente: dict) -> ft.Control:  # noqa: C901, E501, PLR0913, PLR0915, PLR0917
    """Tarjeta de Destino con avatar, resumen y botón Cambiar (diálogo)."""
    def _leer_canal() -> str:
        return str(pendiente.get("canal", config.get("canal")) or "").strip()

    def _leer_nombre() -> str:
        return str(pendiente.get("canal_nombre", config.get("canal_nombre")) or "").strip()

    def _leer_tema() -> str:
        tema_ = str(pendiente.get("tema_nombre", config.get("tema_nombre")) or "").strip()
        es_foro_ = bool(pendiente.get("es_foro", config.get("es_foro")))
        if not tema_ and es_foro_ and not (pendiente.get("tema_id", config.get("tema_id")) or ""):
            tema_ = t("gui_dest_tema_general")
        return tema_

    canal = _leer_canal()
    nombre = texto_resumen_destino(
        _leer_nombre(), canal,
        t("gui_dest_guardados"), t("not_configured"))
    tema = _leer_tema()
    if not tema and config.get("es_foro") and not config.get("tema_id"):
        tema = t("gui_dest_tema_general")
    avatar = ft.Container(width=44, height=44, border_radius=22,
                          alignment=ft.Alignment(0, 0),
                          clip_behavior=ft.ClipBehavior.HARD_EDGE)
    titulo = ft.Text("", size=15, weight=ft.FontWeight.W_600)
    sub = ft.Text("", size=12,
                  color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))


    def _pintar_avatar() -> None:
        foto = ruta_foto_destino(canal)
        if foto:
            avatar.bgcolor = None
            avatar.content = ft.Image(src=foto, width=44, height=44,
                                      fit=ft.BoxFit.COVER)
        elif canal.lower() in ("", "me", "self"):
            avatar.bgcolor = _superficie_tarjeta()
            avatar.content = ft.Icon(ft.Icons.BOOKMARK, size=20)
        else:
            inicial = (nombre[:1] or canal.lstrip("@")[:1] or "?").upper()
            avatar.bgcolor = COLOR_ACENTO
            avatar.content = ft.Text(inicial, weight=ft.FontWeight.BOLD,
                                     color=ft.Colors.WHITE)

    def _refrescar_tarjeta() -> None:
        nonlocal canal, nombre, tema
        canal = _leer_canal()
        nombre = texto_resumen_destino(
            _leer_nombre(), canal,
            t("gui_dest_guardados"), t("not_configured"))
        tema = _leer_tema()
        titulo.value = destino_y_tema(nombre, tema)
        sub.value = canal
        _pintar_avatar()

    _refrescar_tarjeta()
    if ruta_foto_destino(canal) is None and canal.lower() not in ("", "me", "self"):
        async def _bajar() -> None:
            foto = await _foto_destino_al_vuelo(config, canal)
            if foto:
                _pintar_avatar()
                actualizar()
        with contextlib.suppress(RuntimeError):
            asyncio.create_task(_bajar())

    campos["canal"].dense = True
    campos["canal"].helper_text = t("gui_canal_manual_ayuda")

    async def _resolver_al_aceptar() -> None:
        titulo_, tema_ = await _resolver_nombre_destino(config, canal)
        if titulo_ and not config.get("canal_nombre"):
            config["canal_nombre"] = titulo_
        if tema_ and not config.get("tema_nombre"):
            config["tema_nombre"] = tema_
        _refrescar_tarjeta()
        marcar_cambios()
        actualizar()

    def _es_foro_actual() -> bool:
        if "es_foro" in pendiente:
            return bool(pendiente["es_foro"])
        if "es_foro" in config:
            return bool(config["es_foro"])
        return bool(pendiente.get("tema_nombre") or config.get("tema_nombre")
                    or pendiente.get("tema_id") or config.get("tema_id"))

    def _tema_actual_txt() -> str:
        t_ = str(pendiente.get("tema_nombre", config.get("tema_nombre")) or "").strip()
        if not t_ and _es_foro_actual() and not (pendiente.get("tema_id", config.get("tema_id")) or ""):
            t_ = t("gui_dest_tema_general")
        return t_ or t("gui_dest_tema_general")

    async def _al_abrir_elegir_tema(_e) -> None:
        canal_actual = _leer_canal()
        estado_paso = {
            "destino_nombre": _leer_nombre(),
            "tema_id": pendiente.get("tema_id", config.get("tema_id")) or None,
            "tema_nombre": str(pendiente.get("tema_nombre", config.get("tema_nombre")) or ""),
            "es_foro": _es_foro_actual(),
        }
        ctx_t = ContextoAsistente(
            config=config, campos=campos, idioma=idioma,
            page=campos["canal"].page, estado_paso=estado_paso,
            sincronizar=lambda: None)
        ctrl_t = ControladorDestino(ctx_t, lambda _ev: None, con_tema=True, permite_crear=True)
        def _al_cambiar_tema(_ev=None) -> None:
            pendiente["tema_id"] = estado_paso.get("tema_id") or ""
            pendiente["tema_nombre"] = str(estado_paso.get("tema_nombre") or "")
            pendiente["es_foro"] = _es_foro_actual()
            pendiente["temas_cerrados"] = dict(estado_paso.get("temas_cerrados", {}))
            pendiente["tema_bloqueado"] = bool(
                pendiente["temas_cerrados"].get(str(pendiente["tema_id"]), False))
            _bloq = bool(pendiente["tema_bloqueado"])
            boton_tema.content = ft.Row([
                ft.Icon(ft.Icons.CIRCLE, size=12,
                         color=ft.Colors.RED if _bloq else ft.Colors.GREEN),
                ft.Text(_tema_actual_txt(), size=14, weight=ft.FontWeight.W_600),
            ], spacing=6)
            aviso_cerrado.visible = _bloq
            marcar_cambios()
            with contextlib.suppress(RuntimeError):
                campos["canal"].page.update()
        ctrl_t.on_cambio_destino = _al_cambiar_tema
        with contextlib.suppress(RuntimeError):
            await ctrl_t._cargar_temas(canal_actual, ctrl_t.tema_ticket)  # noqa: SLF001
        ctrl_t._al_abrir_temas(_e)  # noqa: SLF001

    _tema_bloq = tema_bloqueado(config, str(config.get("tema_id") or ""))
    aviso_cerrado = ft.Text(t("aviso_tema_cerrado_corto"), size=12,
                            color=ft.Colors.AMBER, visible=_tema_bloq)
    boton_tema = ft.TextButton(
        content=ft.Row([
            ft.Icon(ft.Icons.CIRCLE, size=12,
                     color=ft.Colors.RED if _tema_bloq else ft.Colors.GREEN),
            ft.Text(_tema_actual_txt(), size=14, weight=ft.FontWeight.W_600),
        ], spacing=6),
        icon=ft.Icons.LIST, on_click=lambda e: asyncio.create_task(_al_abrir_elegir_tema(e)),
        visible=_es_foro_actual(),
        tooltip=t("gui_dest_elegir_tema"),
        style=ft.ButtonStyle(
            color=ft.Colors.ON_SURFACE,
            bgcolor=ft.Colors.with_opacity(0.08, ft.Colors.ON_SURFACE),
            shape=ft.RoundedRectangleBorder(radius=10),
            padding=ft.padding.Padding(16, 10, 16, 10)))

    if (_es_foro_actual() and not config.get("temas_cerrados")
            and str(config.get("canal") or "").strip()):
        async def _cargar_temas_arranque() -> None:
            try:
                validados = _validados_api_asistente(config, campos)
                temas = await asyncio.wait_for(
                    sesion_para(validados["api_id"], validados["api_hash"]).con(
                        lambda c: temas_de_destino(c, str(config.get("canal") or ""))), 20)
            except (ERRORES_RED, asyncio.TimeoutError):
                return
            config["temas_cerrados"] = {str(x.id): bool(getattr(x, "cerrado", False)) for x in temas}
            _bloq = tema_bloqueado(config, str(config.get("tema_id") or ""))
            config["tema_bloqueado"] = _bloq
            boton_tema.content = ft.Row([
                ft.Icon(ft.Icons.CIRCLE, size=12,
                         color=ft.Colors.RED if _bloq else ft.Colors.GREEN),
                ft.Text(_tema_actual_txt(), size=14, weight=ft.FontWeight.W_600),
            ], spacing=6)
            aviso_cerrado.visible = _bloq
            with contextlib.suppress(RuntimeError):
                campos["canal"].page.update()
        with contextlib.suppress(RuntimeError):
            asyncio.create_task(_cargar_temas_arranque())

    def _recientes_chips() -> list:
        items = list(config.get("destinos_recientes") or [])[:3]
        chips = []
        for it in items:
            did = str(it.get("id") or "").strip()
            tid = str(it.get("tema_id") or "").strip()
            if not did:
                continue
            etiqueta = did[-10:] if did.startswith("-") else did
            def _elegir_reciente(_ev, _d=did, _t=tid) -> None:
                pendiente["canal"] = _d
                pendiente["tema_id"] = _t
                pendiente["es_foro"] = bool(_t) or _es_foro_actual()
                if not pendiente.get("tema_nombre"):
                    pendiente["tema_nombre"] = (
                        t("gui_dest_tema_general") if pendiente["es_foro"] else "")
                campos["canal"].value = _d
                _refrescar_tarjeta()
                marcar_cambios()
                actualizar()
            chips.append(ft.Chip(label=ft.Text(etiqueta),
                                 tooltip=did,
                                 on_select=_elegir_reciente))
        return chips

    def _al_cambiar(_e) -> None:  # noqa: C901, PLR0915
        if _ESTADO_SUBIDA["subiendo"]:
            _p = campos["canal"].page
            try:
                _bar = ft.SnackBar(
                    content=ft.Text(t("gui_cambiar_destino_ocupado")))
                _p.overlay.append(_bar)
                _bar.open = True
                _p.update()
            except RuntimeError:
                _p.update()
            return
        anterior = str(config.get("canal") or "").strip()
        es_foro = bool(config.get("es_foro")) or bool(config.get("tema_id") is not None)
        estado_paso: dict = {
            "destino_nombre": str(config.get("canal_nombre") or "").strip(),
            "tema_id": config.get("tema_id") or None,
            "tema_nombre": str(config.get("tema_nombre") or "").strip(),
            "es_foro": es_foro,
        }
        _abrir_dialogo = bool(_DESTINO_PRESELECCIONADO["canal"]) or _ABRIR_CAMBIAR["abrir"]
        _canal_pres = ""
        if _DESTINO_PRESELECCIONADO["canal"]:
            _canal_pres = _DESTINO_PRESELECCIONADO["canal"]
            estado_paso["destino_nombre"] = _DESTINO_PRESELECCIONADO["canal"]
            estado_paso["tema_id"] = _DESTINO_PRESELECCIONADO["tema_id"] or None
            estado_paso["tema_objetivo"] = _DESTINO_PRESELECCIONADO["tema_id"] or ""
            estado_paso["tema_nombre"] = _DESTINO_PRESELECCIONADO["tema_nombre"]
            estado_paso["es_foro"] = bool(_DESTINO_PRESELECCIONADO["tema_id"])
            _DESTINO_PRESELECCIONADO["canal"] = ""
            _DESTINO_PRESELECCIONADO["tema_id"] = ""
            _DESTINO_PRESELECCIONADO["tema_nombre"] = ""
        _ABRIR_CAMBIAR["abrir"] = False
        def _sincronizar_dialogo(_ev=None) -> None:
            for clave in ("tema_id", "tema_nombre", "es_foro"):
                if clave in estado_paso:
                    pendiente[clave] = estado_paso[clave]
            pendiente["temas_cerrados"] = dict(estado_paso.get("temas_cerrados", {}))
            pendiente["tema_bloqueado"] = bool(pendiente["temas_cerrados"].get(
                str(pendiente.get("tema_id") or ""), False))
            _tema_bloq = bool(pendiente.get("tema_bloqueado", False))
            boton_tema.content = ft.Row([
                ft.Icon(ft.Icons.CIRCLE, size=12,
                         color=ft.Colors.RED if _tema_bloq else ft.Colors.GREEN),
                ft.Text(_tema_actual_txt(), size=14, weight=ft.FontWeight.W_600),
            ], spacing=6)
            _refrescar_tarjeta()
            marcar_cambios()
        ctx = ContextoAsistente(
            config=config, campos=campos, idioma=idioma,
            page=campos["canal"].page, estado_paso=estado_paso,
            sincronizar=actualizar)
        ctrl = ControladorDestino(ctx, _sincronizar_dialogo, con_tema=True, con_recientes=True, permite_crear=False)
        contenido = ctrl.construir()
        cargar = estado_paso.get("cargar_destinos")
        if callable(cargar) and not estado_paso.get("destinos_pedidos"):
            estado_paso["destinos_pedidos"] = True
            with contextlib.suppress(RuntimeError):
                asyncio.create_task(cargar())
        with contextlib.suppress(RuntimeError):
            ctrl._repintar()  # noqa: SLF001
        if _canal_pres:
            async def _preseleccionar() -> None:
                for _ in range(40):
                    if ctrl.cargados or ctrl.destinos:
                        break
                    await asyncio.sleep(0.1)
                _d = next((d for d in ctrl.destinos
                           if str(valor_canal(d)).strip() == str(_canal_pres).strip()), None)
                if _d is not None:
                    ctrl._elegir(_d)  # noqa: SLF001
                    ctrl._repintar()  # noqa: SLF001
                else:
                    campos["canal"].value = _canal_pres
            with contextlib.suppress(RuntimeError):
                asyncio.create_task(_preseleccionar())
        if (_canal_pres is None and config.get("canal")
                and config.get("tema_id") is not None):
            with contextlib.suppress(RuntimeError):
                asyncio.create_task(ctrl._cargar_temas(str(config.get("canal")), ctrl.tema_ticket))  # noqa: SLF001
        if not config.get("canal_nombre") and config.get("canal"):
            async def _resolver_inicial() -> None:
                titulo_, tema_ = await _resolver_nombre_destino(config, str(config.get("canal")))
                if titulo_ and not estado_paso.get("destino_nombre"):
                    estado_paso["destino_nombre"] = titulo_
                if tema_ and not estado_paso.get("tema_nombre"):
                    estado_paso["tema_nombre"] = tema_
                with contextlib.suppress(RuntimeError):
                    ctrl._repintar()  # noqa: SLF001
            with contextlib.suppress(RuntimeError):
                asyncio.create_task(_resolver_inicial())

        def _cancelar(_e) -> None:
            campos["canal"].value = str(config.get("canal") or "").strip()
            for clave in ("canal", "canal_nombre", "tema_id", "tema_nombre", "es_foro"):
                pendiente.pop(clave, None)
            dialogo.open = False
            _refrescar_tarjeta()
            marcar_cambios()
            actualizar()

        def _aceptar(_e) -> None:
            nuevo = str(campos["canal"].value or "").strip()
            pendiente["canal"] = nuevo
            pendiente["canal_nombre"] = nombre_canal_tras_guardar(
                anterior, nuevo, config.get("canal_nombre"),
                estado_paso.get("destino_nombre"))
            pendiente["tema_id"] = tema_tras_guardar(
                anterior, nuevo, config.get("tema_id"),
                estado_paso.get("tema_id"))
            pendiente["es_foro"] = bool(estado_paso.get("es_foro"))
            pendiente["tema_nombre"] = nombre_tema_tras_guardar(
                pendiente["tema_id"], estado_paso.get("tema_id"),
                estado_paso.get("tema_nombre"), config.get("tema_nombre"))
            if pendiente["es_foro"] and not pendiente["tema_id"]:
                pendiente["tema_nombre"] = t("gui_dest_tema_general")
            _rec = {"id": nuevo, "tema_id": str(pendiente.get("tema_id") or "")}
            _lista = [x for x in (config.get("destinos_recientes") or [])
                      if str(x.get("id") or "") != nuevo]
            config["destinos_recientes"] = [_rec, *_lista][:3]
            dialogo.open = False
            _refrescar_tarjeta()
            marcar_cambios()
            actualizar()
            if (not config.get("canal_nombre")
                    or (config.get("tema_id") and not config.get("tema_nombre"))):
                with contextlib.suppress(RuntimeError):
                    asyncio.create_task(_resolver_al_aceptar())

        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text(t("gui_ajustes_cambiar")),
            content=ft.Container(content=contenido, width=560, height=520),
            actions=[
                ft.TextButton(content=ft.Text(t("gui_cerrar_sesion_cancelar")),
                              on_click=_cancelar),
                ft.FilledButton(content=ft.Text(t("gui_confirmar_aceptar")),
                                on_click=_aceptar),
            ],
        )
        page = campos["canal"].page
        if page is None:
            return
        if dialogo not in page.overlay:
            page.overlay.append(dialogo)
        dialogo.open = True
        page.update()
        if _abrir_dialogo:
            with contextlib.suppress(Exception):
                page.open(dialogo)

    boton = ft.OutlinedButton(content=ft.Text(t("gui_ajustes_cambiar")),
                              icon=ft.Icons.EDIT, on_click=_al_cambiar)
    _BOTON_CAMBIAR["boton"] = boton
    if _ABRIR_CAMBIAR["abrir"] or _DESTINO_PRESELECCIONADO["canal"]:
        _ABRIR_CAMBIAR["abrir"] = False
        with contextlib.suppress(RuntimeError):
            asyncio.get_running_loop().call_later(0.05, lambda: _al_cambiar(None))
    return ft.Column([
        ft.Row([avatar, ft.Column([titulo, sub], spacing=2, expand=True), boton],
               spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ft.Row([ft.Text(t("gui_dest_tema"), size=12,
                        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
                boton_tema, aviso_cerrado], spacing=8,
               vertical_alignment=ft.CrossAxisAlignment.CENTER),
    ], spacing=8)

def construir_pantalla_config(config: dict, actualizar, estado_cambios=None) -> ft.Column:  # noqa: C901, PLR0915 - pendiente de dividir
    """Pantalla de configuración. `actualizar` redibuja la ventana."""
    campos = crear_formulario(config)
    pendiente: dict = {}
    idioma = ft.Dropdown(
        label=t("gui_label_idioma"), value=traductor.idioma, expand=True,
        options=[ft.dropdown.Option(clave, nombre) for clave, nombre in IDIOMAS],
    )
    estado = ft.Text("", selectable=True)
    boton_guardar = ft.Button(content=ft.Text(t("gui_btn_guardar")), icon=ft.Icons.SAVE, disabled=True)
    valor_velocidad = acotar_velocidad(config.get("chunks_paralelos"))
    token_estado = [0]

    def _foto_estado() -> tuple:
        return (
            tuple(str(c.value or "") for c in campos.values()),
            str(idioma.value or ""),
            str(pendiente.get("canal", config.get("canal")) or ""),
            str(pendiente.get("canal_nombre", config.get("canal_nombre")) or ""),
            str(pendiente.get("tema_id", config.get("tema_id")) or ""),
            str(pendiente.get("tema_nombre", config.get("tema_nombre")) or ""),
            bool(pendiente.get("es_foro", config.get("es_foro"))),
        )

    snapshot = _foto_estado()

    aviso_global = ft.Text(t("gui_cambios_pendientes"), size=12,
                           color=ft.Colors.AMBER, visible=False)

    def marcar_cambios(_evento=None) -> None:
        hay = _foto_estado() != snapshot
        boton_guardar.disabled = not hay
        aviso_global.visible = hay
        if estado_cambios is not None:
            estado_cambios["pendiente"] = hay

    etiqueta_velocidad = ft.Text(str(valor_velocidad), weight=ft.FontWeight.W_600)

    def al_mover(_evento):
        campos["chunks_paralelos"].value = str(acotar_velocidad(velocidad.value))
        etiqueta_velocidad.value = campos["chunks_paralelos"].value
        _actualizar_perfil()
        marcar_cambios()
        actualizar()

    velocidad = ft.Slider(
        min=VELOCIDAD_MIN, max=VELOCIDAD_MAX, divisions=VELOCIDAD_MAX - VELOCIDAD_MIN,
        value=valor_velocidad, on_change=al_mover, expand=True)
    campos["chunks_paralelos"].value = str(valor_velocidad)
    _sw_albumes = ft.Switch(value=bool(config.get("albumes", False)))
    _sw_programar = ft.Switch(value=bool(config.get("programar", False)))
    _sw_despertar = ft.Switch(value=bool(config.get("despertar", False)))
    _sw_resumen = ft.Switch(value=bool(config.get("resumenFin", True)))
    _dd_alterminar = ft.Dropdown(value=str(config.get("alTerminar", "nada")), options=[
        ft.dropdown.Option("nada", t("gui_al_terminar_nada")),
        ft.dropdown.Option("cerrar", t("gui_al_terminar_cerrar")),
        ft.dropdown.Option("suspender", t("gui_al_terminar_suspender")),
        ft.dropdown.Option("hibernar", t("gui_al_terminar_hibernar")),
        ft.dropdown.Option("apagar", t("gui_al_terminar_apagar")),
    ])
    _dd_espera = ft.Dropdown(value=str(config.get("espera", 30)), options=[
        ft.dropdown.Option("15", t("gui_espera_15")),
        ft.dropdown.Option("30", t("gui_espera_30")),
        ft.dropdown.Option("60", t("gui_espera_60")),
    ])
    _dd_bateria = ft.Dropdown(value=str(config.get("bateria", "avisar")), options=[
        ft.dropdown.Option("avisar", t("gui_bateria_avisar")),
        ft.dropdown.Option("pausar", t("gui_bateria_pausar")),
    ])
    campos["albumes"] = _sw_albumes
    campos["programar"] = _sw_programar
    campos["despertar"] = _sw_despertar
    campos["resumenFin"] = _sw_resumen
    campos["alTerminar"] = _dd_alterminar
    campos["espera"] = _dd_espera
    campos["bateria"] = _dd_bateria

    for _campo in campos.values():
        _previo = getattr(_campo, "on_change", None)
        def _on_cambio(_ev, _c=_campo, _p=_previo):
            if callable(_p):
                _p(_ev)
            marcar_cambios()
        with contextlib.suppress(AttributeError):
            _campo.on_change = _on_cambio
    idioma.on_select = lambda _e: marcar_cambios()

    async def _limpiar_estado(mio: int) -> None:
        await asyncio.sleep(2.5)
        if token_estado[0] == mio:
            estado.value = ""
            estado.color = None
            actualizar()

    def al_guardar(_evento):
        nonlocal snapshot
        if boton_guardar.disabled:
            return
        for clave in ("canal", "canal_nombre", "tema_id", "tema_nombre", "es_foro"):
            if clave in pendiente:
                config[clave] = pendiente[clave]
        if _ESTADO_SUBIDA["subiendo"]:
            _claves_prox = ("chunks_paralelos", "pausa_min", "pausa_max", "api_id", "api_hash")
            _cambio_prox = any(
                _claves_prox_key in campos
                and str(campos[_claves_prox_key].value) != str(config.get(_claves_prox_key))
                for _claves_prox_key in _claves_prox)
            if _cambio_prox:
                _p = campos["canal"].page
                with contextlib.suppress(Exception):
                    _bar = ft.SnackBar(content=ft.Text(t("gui_config_se_aplica_proxima")))
                    _p.overlay.append(_bar)
                    _bar.open = True
                    _p.update()
        config["plantilla"] = str(campos["plantilla"].value or "")
        config["hora"] = str(campos["hora"].value or "02:00")
        config["albumes"] = bool(campos["albumes"].value)
        config["programar"] = bool(campos["programar"].value)
        config["despertar"] = bool(campos["despertar"].value)
        config["resumenFin"] = bool(campos["resumenFin"].value)
        config["alTerminar"] = str(campos["alTerminar"].value or "nada")
        try:
            config["espera"] = int(campos["espera"].value or 30)
        except (TypeError, ValueError):
            config["espera"] = 30
        config["bateria"] = str(campos["bateria"].value or "avisar")
        if not guardar_formulario(config, campos, idioma.value):
            estado.value = ""
            actualizar()
            return
        pendiente.clear()
        snapshot = _foto_estado()
        aviso_global.visible = False
        if estado_cambios is not None:
            estado_cambios["pendiente"] = False
        estado.value = t("gui_config_guardada")
        estado.color = ft.Colors.GREEN
        boton_guardar.disabled = True
        token_estado[0] += 1
        with contextlib.suppress(RuntimeError):
            asyncio.create_task(_limpiar_estado(token_estado[0]))
        actualizar()
    boton_guardar.on_click = al_guardar

    guia = ft.ExpansionTile(
        title=ft.Text(t("gui_guide_api_title"), size=15, weight=ft.FontWeight.W_600),
        expanded=False,
        bgcolor=_superficie_tarjeta(),
        collapsed_bgcolor=_superficie_tarjeta(),
        shape=ft.RoundedRectangleBorder(radius=12),
        collapsed_shape=ft.RoundedRectangleBorder(radius=12),
        controls=[
            ft.Container(content=ft.Column([
                ft.Text(t("gui_guide_api_body"), size=13),
                ft.Text(t("gui_guide_canal_help"), size=13),
            ], spacing=8), padding=ft.Padding(18, 0, 18, 16)),
        ],
    )

    def _insertar_var(texto: str) -> None:
        _c = campos["plantilla"]
        _v = str(_c.value or "").rstrip()
        _sep = " · " if _v else ""
        _c.value = _v + _sep + texto
        _actualizar_vista_previa()
        marcar_cambios()
        actualizar()

    def _fila_switch(titulo: str, ayuda: str, control: ft.Switch) -> ft.Row:
        return ft.Row([
            ft.Column([ft.Text(titulo, size=14),
                       ft.Text(ayuda, size=12,
                               color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))],
                      spacing=2, expand=True),
            control,
        ], vertical_alignment=ft.CrossAxisAlignment.CENTER)

    _texto_vista_previa = ft.Text("", size=12,
                                  color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))

    def _actualizar_vista_previa(_ev=None) -> None:
        _r = render_plantilla(campos["plantilla"].value, "video_01", "Anime", "01 ene 2026")
        if _r and len(_r) > LIMITE_CAPTION_GRATIS:
            _r = _r[:LIMITE_CAPTION_GRATIS] + "…"
        _texto_vista_previa.value = ((t("gui_plantilla_vista") + _r) if _r
                                    else t("gui_plantilla_sin"))
        if _r and len(_r) >= LIMITE_CAPTION_GRATIS:
            _texto_vista_previa.value += " · " + t("gui_plantilla_recorte")
        marcar_cambios()

    campos["plantilla"].on_change = _actualizar_vista_previa

    esenciales = ft.Column([
        ft.Container(content=ft.Text(t("gui_section_esenciales")), visible=False),
        _seccion_ajustes(t("gui_ajustes_cuenta"), [
            _cuenta_seccion(config, estado, actualizar),
        ]),
        _seccion_ajustes(t("gui_ajustes_destino"), [
            _destino_seccion(config, campos, idioma, estado, actualizar, marcar_cambios, pendiente),
            _campo_en_rejilla(campos["canal"], ancho_md=12),
        ]),
        _seccion_ajustes(t("gui_ajustes_general"), [_campo_en_rejilla(idioma, ancho_md=12)]),
        _seccion_ajustes(t("gui_hist_titulo"), [
            ft.TextButton(content=ft.Text(t("gui_hist_titulo")),
                          icon=ft.Icons.HISTORY,
                          on_click=lambda _e: abrir_dialogo_historial(
                              campos["canal"].page, cargar_historial(),
                              t("gui_hist_titulo"))),
        ]),
    _seccion_ajustes(t("gui_sec_descripcion"), [
        _campo_en_rejilla(campos["plantilla"], ancho_md=12),
        ft.Row([
            ft.TextButton(content=ft.Text("{nombre}"), on_click=lambda _e: _insertar_var("{nombre}")),
            ft.TextButton(content=ft.Text("{carpeta}"), on_click=lambda _e: _insertar_var("{carpeta}")),
            ft.TextButton(content=ft.Text("{fecha}"), on_click=lambda _e: _insertar_var("{fecha}")),
            ft.TextButton(content=ft.Text("#{carpeta}"), on_click=lambda _e: _insertar_var("#{carpeta}")),
        ], spacing=6),
        _texto_vista_previa,
    ]),
    _seccion_ajustes(t("gui_sec_envio"), [
        _campo_en_rejilla(_fila_switch(t("gui_opcion_albumes"), t("gui_opcion_albumes_ayuda"), _sw_albumes), ancho_md=12),  # noqa: E501
        _campo_en_rejilla(_fila_switch(t("gui_opcion_programar"), t("gui_opcion_programar_ayuda"), _sw_programar), ancho_md=12),  # noqa: E501
        _campo_en_rejilla(ft.Row([ft.Container(campos["hora"], expand=True), ft.Container(_dd_alterminar, expand=True)], spacing=12), ancho_md=12),  # noqa: E501
        _campo_en_rejilla(_fila_switch(t("gui_opcion_despertar"), t("gui_opcion_despertar_ayuda"), _sw_despertar), ancho_md=12),  # noqa: E501
        _campo_en_rejilla(_dd_espera, ancho_md=6),
        _campo_en_rejilla(_fila_switch(t("gui_opcion_resumen_fin"), t("gui_opcion_resumen_fin_ayuda"), _sw_resumen), ancho_md=12),  # noqa: E501
        _campo_en_rejilla(_dd_bateria, ancho_md=6),
    ]),
    ], spacing=8)
    _texto_perfil = ft.Text("", size=12,
                            color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))

    def _actualizar_perfil() -> None:
        _p = perfil_ritmo(campos["chunks_paralelos"].value,
                          campos["pausa_min"].value, campos["pausa_max"].value)
        if _p == "seguro":
            _texto_perfil.value = t("gui_ritmo_perfil_seguro")
        elif _p == "normal":
            _texto_perfil.value = t("gui_ritmo_perfil_normal")
        elif _p == "rapido":
            _texto_perfil.value = t("gui_ritmo_perfil_rapido")
        else:
            _texto_perfil.value = t("gui_ritmo_perfil_personalizado")

    def _aplicar_perfil(nombre: str) -> None:
        _v = valores_perfil(nombre)
        if not _v:
            return
        _c, _a, _b = _v
        campos["chunks_paralelos"].value = str(_c)
        campos["pausa_min"].value = str(_a)
        campos["pausa_max"].value = str(_b)
        velocidad.value = _c
        etiqueta_velocidad.value = str(_c)
        _actualizar_perfil()
        marcar_cambios()
        actualizar()

    async def _al_abrir_avanzado() -> None:
        await contenido.scroll_to(
            scroll_key=ft.ScrollKey("avanzado_config"), duration=250,
            curve=ft.AnimationCurve.EASE_OUT)

    def _marcar_opcion(clave: str, valor: bool) -> None:
        config[clave] = bool(valor)
        marcar_cambios()
        actualizar()
    avanzado = _seccion_desplegable(
        t("gui_section_avanzados"),
        scroll_key="avanzado_config",
        al_desplegar=_al_abrir_avanzado,
        controles=[
        ft.Text(t("gui_ajustes_velocidad"), size=13),
        ft.Row([velocidad, etiqueta_velocidad]),
        ft.Row([
            ft.OutlinedButton(content=ft.Text(t("gui_ritmo_perfil_seguro")),
                              on_click=lambda _e: _aplicar_perfil("seguro")),
            ft.OutlinedButton(content=ft.Text(t("gui_ritmo_perfil_normal")),
                              on_click=lambda _e: _aplicar_perfil("normal")),
            ft.OutlinedButton(content=ft.Text(t("gui_ritmo_perfil_rapido")),
                              on_click=lambda _e: _aplicar_perfil("rapido")),
            _texto_perfil,
        ], spacing=8, wrap=True),
        ft.Text(t("gui_ajustes_velocidad_ayuda"), size=12,
                color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
        ft.Row([
            ft.Container(campos["pausa_min"], expand=True),
            ft.Container(campos["pausa_max"], expand=True),
        ], spacing=12),
        ft.Text(t("gui_ajustes_pausas_ayuda"), size=12,
                color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
        ft.Text(t("gui_ajustes_claves"), size=13, weight=ft.FontWeight.W_600),
        ft.Container(campos["api_id"], width=220),
        campos["api_hash"],
        ft.Divider(),
        ft.Checkbox(label=t("gui_opcion_simulacion"),
                    value=bool(config.get("dry_run")),
                    on_change=lambda e: _marcar_opcion("dry_run", e.control.value)),
        ft.Text(t("gui_opcion_simulacion_ayuda"), size=12,
                color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
        ft.Checkbox(label=t("gui_opcion_borrar"),
                    value=bool(config.get("borrar_tras_subir")),
                    on_change=lambda e: _marcar_opcion("borrar_tras_subir", e.control.value)),
        ft.Text(t("gui_opcion_borrar_ayuda"), size=12,
                color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
    ])

    contenido = ft.Column(
        [
            ft.Text(t("gui_config_title"), size=26, weight=ft.FontWeight.BOLD),
            guia,
            esenciales,
            avanzado,
        ],
        spacing=18,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
    def descartar() -> None:
        nonlocal snapshot
        disco = cargar_config()
        config.clear()
        config.update(disco)
        frescos = crear_formulario(config)
        for nombre, campo in campos.items():
            if nombre in frescos:
                campo.value = frescos[nombre].value
        idioma.value = str(config.get("idioma") or traductor.idioma)
        campos["plantilla"].value = str(config.get("plantilla", ""))
        campos["hora"].value = str(config.get("hora", "02:00"))
        campos["albumes"].value = bool(config.get("albumes", False))
        campos["programar"].value = bool(config.get("programar", False))
        campos["despertar"].value = bool(config.get("despertar", False))
        campos["resumenFin"].value = bool(config.get("resumenFin", True))
        campos["alTerminar"].value = str(config.get("alTerminar", "nada"))
        campos["espera"].value = str(config.get("espera", 30))
        campos["bateria"].value = str(config.get("bateria", "avisar"))
        try:
            valor_vel = acotar_velocidad(config.get("chunks_paralelos"))
        except (TypeError, ValueError):
            valor_vel = VELOCIDAD_MIN
        velocidad.value = valor_vel
        etiqueta_velocidad.value = str(valor_vel)
        campos["chunks_paralelos"].value = str(valor_vel)
        _actualizar_perfil()
        pendiente.clear()
        snapshot = _foto_estado()
        boton_guardar.disabled = True
        aviso_global.visible = False
        estado.value = ""
        if estado_cambios is not None:
            estado_cambios["pendiente"] = False
        actualizar()

    if estado_cambios is not None:
        estado_cambios["descartar"] = descartar
    barra = ft.Row([boton_guardar, aviso_global, estado], spacing=12)
    return ft.Column([contenido, barra], spacing=12, expand=True)


PREGUNTAS_LOGIN = {
    "telefono": "gui_login_telefono",
    "codigo": "gui_login_codigo",
    "contrasena": "gui_login_contrasena",
}


async def pedir_dato_login(page: ft.Page, clave: str) -> str:
    """Muestra un diálogo y devuelve lo que escriba la persona. Si cancela, lanza ErrorDeUso."""
    respuesta = asyncio.get_running_loop().create_future()
    es_secreto = clave == "contrasena"
    campo = ft.TextField(label=t(PREGUNTAS_LOGIN[clave]), width=420, autofocus=True,
                         password=es_secreto, can_reveal_password=es_secreto)

    def terminar(aceptar: bool):
        def al_pulsar(_evento):
            valor = campo.value if aceptar else None
            page.pop_dialog()
            if not respuesta.done():
                respuesta.set_result(valor)
        return al_pulsar

    campo.on_submit = terminar(True)
    page.show_dialog(ft.AlertDialog(
        modal=True,
        title=ft.Text(t("gui_login_title")),
        content=campo,
        actions=[
            ft.TextButton(content=ft.Text(t("gui_btn_cancelar")), on_click=terminar(False)),
            ft.Button(content=ft.Text(t("gui_btn_aceptar")), on_click=terminar(True)),
        ],
    ))
    valor = await respuesta
    if not valor:
        raise ErrorDeUso("gui_err_login_cancelado")
    return valor.strip()


def dibujar_codigo_qr(url: str) -> ft.Container:
    """Dibuja el QR centrado sobre un marco claro con margen."""
    celda = 6
    cuadricula = ft.Column(
        [ft.Row([ft.Container(width=celda, height=celda,
                              bgcolor=ft.Colors.BLACK if oscura else ft.Colors.WHITE)
                 for oscura in fila], spacing=0)
         for fila in matriz_qr(url)],
        spacing=0,
        tight=True,
    )
    return ft.Container(
        content=cuadricula,
        padding=12,
        bgcolor=ft.Colors.WHITE,
        border_radius=12,
    )


INTERVALO_REDIBUJO = 0.25  # segundos mínimos entre dos redibujos del progreso
MAX_EVENTOS = 300  # mensajes que conserva la lista de eventos
MAX_SEGMENTOS = 75  # máximo de archivos para la barra segmentada


class PantallaSubida:
    """Pantalla de subida: destino, carpeta, resumen automático, progreso y eventos."""

    def __init__(self, config: dict, page: ft.Page, ir_a_config=None):  # noqa: PLR0915 - pendiente de dividir
        self.config = config
        self.page = page
        self._ir_a_config = ir_a_config
        self.carpeta = ft.TextField(visible=False)
        self.selector = ft.FilePicker()
        page.services.append(self.selector)

        self.subiendo = False
        self.pendientes = None
        self._tamano_pendientes = 0
        self._tarea_subida = None
        self.filas_tabla: list = []
        self.seleccionados: set = set()
        self.filtro_nombre = ft.TextField(
            hint_text=t("gui_tabla_buscar"), dense=True, expand=True,
            prefix_icon=ft.Icons.SEARCH,
            on_change=self._al_cambiar_filtro)
        self.modo_mostrar = "todos"
        self.chips_mostrar = {}
        self.tabla_toolbar = ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self.tabla_cabecera = ft.Row(spacing=8)
        self.tabla_lista = ft.ListView(spacing=2, height=300)
        self.contador_tabla = ft.Text("", size=12,
            color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
        self.botones_marcar = ft.Row(spacing=8, controls=[
            ft.OutlinedButton(content=ft.Text(t("gui_tabla_marcar_todo")),
                              icon=ft.Icons.CHECK, on_click=self._al_marcar_todos),
            ft.OutlinedButton(content=ft.Text(t("gui_tabla_marcar_ninguno")),
                              icon=ft.Icons.CLEAR, on_click=self._al_marcar_ninguno),
            ft.OutlinedButton(content=ft.Text(t("gui_tabla_invertir")),
                              icon=ft.Icons.SWAP_HORIZ, on_click=self._al_invertir),
        ])
        self._ticket_resumen = 0
        self._cuenta_cargada = False
        self.cuenta_nombre = ft.Text(t("gui_cuenta_cargando"), weight=ft.FontWeight.W_600, size=16)
        self.cuenta_telefono = ft.Text("", size=13, width=125, no_wrap=True)
        self._telefono_real = ""
        self.ojo_icono = ft.Icon(ft.Icons.VISIBILITY_OFF, size=16)
        self.ojo = ft.GestureDetector(
            content=self.ojo_icono,
            on_tap_down=self._mostrar_telefono,
            on_tap_up=self._ocultar_telefono,
            on_tap_cancel=self._ocultar_telefono,
        )
        self.cuenta_inicial = ft.Text("", weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        self.cuenta_avatar = ft.Container(
            width=44, height=44, border_radius=22, alignment=ft.Alignment(0, 0),
            bgcolor=COLOR_ACENTO, content=self.cuenta_inicial,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        )

        self.destino_titulo = ft.Text("", weight=ft.FontWeight.W_600, size=16)
        self.destino_tema = ft.Text("", size=13, visible=False)
        self.destino_sub = ft.Text(t("gui_label_destino_actual"), size=12)
        self.destino_avatar = ft.Container(
            width=44,
            height=44,
            border_radius=22,
            alignment=ft.Alignment(0, 0),
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        )

        self.texto_carpeta = ft.Text(
            t("gui_subida_elegir_carpeta"),
            size=16,
            weight=ft.FontWeight.W_600,
            text_align=ft.TextAlign.CENTER,
        )
        self.texto_carpeta_sub = ft.Text(
            t("gui_subida_elegir_carpeta_sub"),
            size=12,
            text_align=ft.TextAlign.CENTER,
        )
        self.zona_carpeta = ft.Container(
            content=ft.Column(
                [self.texto_carpeta, self.texto_carpeta_sub],
                spacing=4,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=12,
            border_radius=16,
            expand=True,
            ink=True,
            on_click=self.al_elegir,
            border=ft.Border.all(2, ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE)),
        )

        self.boton_historial = ft.IconButton(
            icon=ft.Icons.HISTORY,
            tooltip=t("gui_hist_carpeta"),
            on_click=self._abrir_historial_carpeta,
            visible=False,
        )
        self.resumen = ft.Text("", weight=ft.FontWeight.W_600)
        self.resumen_sub = ft.Text("", size=12)
        self._aviso_limite = ft.Text("", size=12, color=ft.Colors.ORANGE, visible=False)
        self.bloque_resumen = ft.Container(
            content=ft.Row([
                ft.Column([self.resumen, self.resumen_sub, self._aviso_limite],
                          spacing=2, expand=True),
                self.boton_historial,
            ], vertical_alignment=ft.CrossAxisAlignment.START),
            padding=14,
            border_radius=12,
            bgcolor=_superficie_tarjeta(),
            visible=False,
            expand=True,
        )

        self._destino_previo = ""
        self.texto_previo = ft.Text("", size=13, expand=True)
        self.avatar_previo_actual = ft.Container(width=28, height=28, border_radius=14,
                                                 alignment=ft.Alignment(0, 0),
                                                 clip_behavior=ft.ClipBehavior.HARD_EDGE)
        self.avatar_previo_coincide = ft.Container(width=28, height=28, border_radius=14,
                                                   alignment=ft.Alignment(0, 0),
                                                   clip_behavior=ft.ClipBehavior.HARD_EDGE)
        self.fila_previo = ft.Container(
            content=ft.Row([
                self.avatar_previo_actual,
                ft.Icon(ft.Icons.ARROW_FORWARD, size=16),
                self.avatar_previo_coincide,
                self.texto_previo,
                ft.TextButton(content=ft.Text(t("gui_carpeta_destino_usar")), on_click=self._usar_destino_previo),
            ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.Padding(14, 4, 8, 4),
            border_radius=12,
            bgcolor=_superficie_tarjeta(),
            visible=False,
        )
        guardados = self.config.get("tipos_activos") or []
        validos = {t for t in guardados if t in TIPOS_FILTRO}
        self.tipos_activos = validos or set(TIPOS_FILTRO)
        self.todos_los_archivos: list = []
        self._fechas: dict = {}
        self._filas_todas: list = []
        self._pendientes_por_tipo: dict = {}
        self._firma_tabla = None
        self._estado_archivo: dict = {}
        self._refs_estado: dict = {}
        self._dirty: set = set()
        self._sesion_id = 0
        self.filtro_error = False
        self._pausa = None
        self._ultimo_actual = None
        self._ultima_vel = 0.0
        self._ev_errores = 0
        self._rutas_congeladas: list = []
        self._tarea_resumen = None
        self.chips = {}
        for tipo in TIPOS_FILTRO:
            titulo = ft.Text(
                t(f"gui_tipo_{tipo}"), weight=ft.FontWeight.W_600, size=13,
                no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS)
            subtitulo = ft.Text("", size=11,
                                color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
            check = ft.Icon(ft.Icons.CHECK, size=16, color=COLOR_ACENTO)
            tarjeta = ft.Container(
                content=ft.Row([
                    ft.Column([titulo, subtitulo], spacing=2, expand=True),
                    check,
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=8,
                expand=True,
                border_radius=12,
                border=ft.Border.all(1, ft.Colors.with_opacity(0.2, ft.Colors.ON_SURFACE)),
                bgcolor=_superficie_tarjeta(),
                on_click=lambda _e, tp=tipo: self._al_cambiar_tipo(tp),
            )
            self.chips[tipo] = {"tarjeta": tarjeta, "titulo": titulo,
                                "subtitulo": subtitulo, "check": check}
        self.fila_chips = ft.Row(
            [datos["tarjeta"] for datos in self.chips.values()],
            wrap=False, spacing=8)
        self.boton_olvidar = ft.TextButton(
            content=ft.Text(t("gui_olvidar_boton")),
            on_click=self._al_olvidar_subidos,
            visible=False,
        )
        self._orden_criterio = "fecha"
        self._orden_descendente = False
        self.limite_tf = ft.TextField(
            hint_text=t("gui_limite_placeholder"),
            dense=True, keyboard_type=ft.KeyboardType.NUMBER,
            border=ft.NoInputBorder(), expand=True,
            tooltip=t("gui_limite_tooltip"),
            on_submit=self._al_cambiar_orden,
            on_blur=self._al_cambiar_orden,
        )
        self.boton_max = ft.TextButton(
            content=ft.Text(t("gui_limite_max")),
            on_click=self._al_limite_max,
        )
        self.limite_box = ft.Container(
            content=ft.Row([
                ft.Text(t("gui_limite_label"), size=12,
                        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
                self.limite_tf,
                self.boton_max,
            ], spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            width=190, padding=ft.Padding(10, 4, 4, 4), border_radius=12,
            border=ft.Border.all(1, ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE)),
        )
        self.modo_seg = ft.SegmentedButton(
            segments=[
                ft.Segment(value="todos", label=ft.Text(t("gui_filtro_mostrar_todos"))),
                ft.Segment(value="pendientes", label=ft.Text(t("gui_filtro_pendientes"))),
                ft.Segment(value="subidos", label=ft.Text(t("gui_filtro_subidos"))),
            ],
            selected=["todos"],
            allow_multiple_selection=False,
            show_selected_icon=False,
            on_change=self._al_cambiar_modo_seg,
        )
        self.fila_filtros = ft.Row([
            ft.Text(t("gui_mostrar_etiqueta"), size=12),
            self.modo_seg,
            ft.Container(width=8),
            self.limite_box,
        ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, wrap=True)
        self.ayuda_limite = ft.Text(t("gui_limite_ayuda"), size=11,
                                     color=ft.Colors.with_opacity(0.55, ft.Colors.ON_SURFACE))

        self.simulacion = ft.Checkbox(
            label=t("gui_check_dry"),
            value=False,
            on_change=self._al_cambiar_opciones_boton,
        )
        self.borrar = ft.Checkbox(label=t("gui_check_borrar"), value=False)
        self.aviso_borrar = ft.Text(t("gui_aviso_borrar_local"), size=12, color=ft.Colors.ORANGE)
        self.usar_qr = ft.Checkbox(label=t("gui_check_qr"), value=False)

        self.dialogo_qr = None
        self.qr_cancelado = False
        self._orden_descendente = False
        self.resultado = ft.Text("", selectable=True, key=ft.ScrollKey("resultado_subida"))
        self.texto_total = ft.Text("")
        self.barra_total = ft.ProgressBar(value=0, expand=True)
        self.filas = ft.Column(spacing=4, expand=True)
        self.eventos = ft.ListView(height=180, auto_scroll=True, spacing=2, expand=True)
        self.cab_icono = ft.Icon(ft.Icons.ROCKET_LAUNCH, size=18)
        self.cab_titulo = ft.Text("", weight=ft.FontWeight.W_600)
        self.cab_pct = ft.Text("")
        self.cab_vel = ft.Text("")
        self.cab_falta = ft.Text("")
        self.cab_pausa = ft.Text("", color=ft.Colors.ORANGE)
        self.cab_errores = ft.TextButton(content=ft.Text(""),
                                         on_click=self._al_toggle_filtro_error,
                                         visible=False)
        self.cab_barra = ft.ProgressBar(value=0, expand=True)
        self.seg_barra = ft.Row(spacing=1, controls=[], height=8, visible=False)
        self._segmentos: dict = {}
        self.boton_ir_actual = ft.TextButton(
            content=ft.Text(t("gui_ir_actual")),
            icon=ft.Icons.MY_LOCATION,
            tooltip=t("gui_ir_actual"),
            on_click=self._al_ir_actual,
            visible=False,
            height=46,
        )
        self.cabecera_global = ft.Container(
            content=ft.Column([
                ft.Row([self.cab_icono, self.cab_titulo, self.cab_pct, self.cab_vel, self.cab_falta,
                        ft.Container(expand=True), self.cab_errores, self.cab_pausa,
                        self.boton_ir_actual],
                        spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                self.cab_barra,
                self.seg_barra,
            ], spacing=6),
            padding=ft.Padding(12, 8, 12, 8),
            border_radius=12,
            bgcolor=_superficie_tarjeta(),
            visible=False,
        )
        self.ev_contador = ft.Text("", size=12)
        self.panel_eventos = ft.ExpansionTile(
            title=ft.Row([ft.Text(t("gui_label_eventos"), weight=ft.FontWeight.W_600),
                          self.ev_contador], spacing=8),
            expanded=False,
            bgcolor=_superficie_tarjeta(),
            collapsed_bgcolor=_superficie_tarjeta(),
            shape=ft.RoundedRectangleBorder(radius=12),
            collapsed_shape=ft.RoundedRectangleBorder(radius=12),
            controls=[ft.Container(content=ft.Column([self.eventos], spacing=4),
                                   padding=ft.Padding(12, 0, 12, 10))],
        )
        self.bloque_progreso = ft.Container(
            content=ft.Column([
                self.panel_eventos,
                self.resultado,
            ], spacing=8, expand=True),
            padding=16,
            border_radius=16,
            bgcolor=_superficie_tarjeta(),
            visible=False,
            expand=True,
            key=ft.ScrollKey("bloque_progreso"),
        )
        self.texto_boton_subir = ft.Text("", weight=ft.FontWeight.W_600)
        self.boton_subir = ft.Button(
            content=self.texto_boton_subir,
            icon=ft.Icons.UPLOAD,
            bgcolor=COLOR_ACENTO,
            color=ft.Colors.WHITE,
            height=46,
            expand=True,
            on_click=self.al_subir,
        )
        self.boton_detener = ft.OutlinedButton(
            content=ft.Text(t("gui_subida_detener")),
            icon=ft.Icons.STOP_CIRCLE,
            on_click=self._al_detener,
            visible=False,
            height=46,
        )
        self.boton_pausa = ft.OutlinedButton(
            content=ft.Text(t("gui_pausar")),
            icon=ft.Icons.PAUSE_CIRCLE,
            on_click=self._al_pausar,
            visible=False,
            height=46,
        )
        self.boton_reintentar = ft.OutlinedButton(
            content=ft.Text(t("gui_reintentar_fallidos")),
            icon=ft.Icons.REPLAY,
            on_click=self._al_reintentar_fallidos,
            visible=False,
            height=46,
        )
        self.ultimo_dibujo = 0.0
        self.refrescar_contexto()
        self._actualizar_boton_subir()
        self.vista = self._construir_vista()
        self._pintar_chips(traductor.idioma)

    def establecer_accion_config(self, accion) -> None:
        self._ir_a_config = accion

    def _abrir_historial(self, _evento=None) -> None:
        """Historial global de subidas."""
        abrir_dialogo_historial(self.page, cargar_historial(), t("gui_hist_titulo"))

    def _abrir_historial_carpeta(self, _evento=None) -> None:
        """Historial filtrado por la carpeta y el destino actuales."""
        import os
        carpeta = os.path.normcase(os.path.abspath((self.carpeta.value or "").strip()))
        canal = resumen_destino(self.config)
        destino = clave_destino_de(canal, tema_desde_config(self.config.get("tema_id"), canal))
        entradas = []
        for e in cargar_historial():
            ruta = str(e.get("ruta") or "")
            if not ruta:
                continue
            if os.path.normcase(os.path.abspath(os.path.dirname(ruta))) != carpeta:
                continue
            if str(e.get("destino") or "") != destino:
                continue
            entradas.append(e)
        abrir_dialogo_historial(self.page, entradas, t("gui_hist_carpeta"))

    def _al_cambiar_destino(self, evento) -> None:
        if getattr(self, "subiendo", False):
            self.resultado.value = t("gui_cambiar_destino_ocupado")
            self.resultado.color = ft.Colors.ORANGE
            self.page.update()
            return
        _DESTINO_PRESELECCIONADO["canal"] = ""
        _DESTINO_PRESELECCIONADO["tema_id"] = ""
        _DESTINO_PRESELECCIONADO["tema_nombre"] = ""
        _ABRIR_CAMBIAR["abrir"] = True
        if self._ir_a_config is not None:
            self._ir_a_config(evento)
        _b = _BOTON_CAMBIAR.get("boton")
        if _b is not None and getattr(_b, "on_click", None) is not None:
            with contextlib.suppress(RuntimeError):
                _b.on_click(None)

    def _pintar_telefono(self, visible: bool) -> None:
        self.cuenta_telefono.value = (
            formato_telefono_visible(self._telefono_real) if visible
            else enmascarar_telefono(self._telefono_real))
        self.ojo_icono.name = ft.Icons.VISIBILITY if visible else ft.Icons.VISIBILITY_OFF
        self.ojo.visible = bool(self._telefono_real)

    def _mostrar_telefono(self, _evento=None) -> None:
        self._pintar_telefono(True)
        self.page.update()

    def _ocultar_telefono(self, _evento=None) -> None:
        self._pintar_telefono(False)
        self.page.update()

    def iniciar_cuenta(self) -> None:
        """Lee en segundo plano el nombre y el teléfono de la cuenta (solo se muestran)."""
        if self._cuenta_cargada or self.subiendo or not estado_configuracion_ok(self.config):
            return
        self._cuenta_cargada = True
        self._premium_cuenta = False
        asyncio.create_task(self._cargar_cuenta())

    async def _cargar_cuenta(self) -> None:
        try:
            api_id = int(self.config.get("api_id"))
            cuenta = await asyncio.wait_for(
                sesion_para(api_id, str(self.config.get("api_hash") or "")).con(cuenta_de_cliente), 20)
        except (TypeError, ValueError, OSError, asyncio.TimeoutError):
            cuenta = None
        if cuenta is None:
            self._cuenta_cargada = False
            self.cuenta_nombre.value = t("gui_cuenta_no_disponible")
            self._telefono_real = ""
            self.cuenta_telefono.value = ""
            self.ojo.visible = False
        else:
            self.cuenta_nombre.value = cuenta.nombre or t("gui_cuenta_no_disponible")
            self._premium_cuenta = bool(getattr(cuenta, "premium", False))
            self._telefono_real = cuenta.telefono
            self._pintar_telefono(False)
            self.cuenta_inicial.value = (cuenta.nombre[:1] or "?").upper()
            if getattr(cuenta, "foto", None):
                self.cuenta_avatar.bgcolor = None
                self.cuenta_avatar.content = ft.Image(
                    src=cuenta.foto, width=44, height=44, fit=ft.BoxFit.COVER)
            else:
                self.cuenta_avatar.bgcolor = COLOR_ACENTO
                self.cuenta_avatar.content = self.cuenta_inicial
        self.page.update()

    def _actualizar_avatar_destino(self, canal: str, titulo: str) -> None:
        limpio = canal.strip().lower()
        foto = ruta_foto_destino(canal)
        if foto:
            self.destino_avatar.bgcolor = None
            self.destino_avatar.content = ft.Image(
                src=foto,
                width=44,
                height=44,
                fit=ft.BoxFit.COVER,
            )
        elif limpio in ("", "me", "self"):
            self.destino_avatar.bgcolor = _superficie_tarjeta()
            self.destino_avatar.content = ft.Icon(ft.Icons.BOOKMARK, size=20)
        else:
            inicial = (titulo[:1] or limpio.lstrip("@")[:1] or "?").upper()
            self.destino_avatar.bgcolor = COLOR_ACENTO
            self.destino_avatar.content = ft.Text(
                inicial,
                weight=ft.FontWeight.BOLD,
                color=ft.Colors.WHITE,
            )

    def refrescar_tras_config(self) -> None:
        """Al volver de Configuración: invalidar lo del destino anterior y recalcular."""
        self._ticket_resumen += 1
        for _attr in ("_tarea_resumen", "_tarea_titulo", "_tarea_foto"):
            _t = getattr(self, _attr, None)
            if _t is not None and not _t.done():
                _t.cancel()
        self._estado_archivo = {}
        self.seleccionados = set()
        self._ya_historial = 0
        self._total_historial = 0
        self._proponer_destino()
        self.refrescar_contexto()
        self._iniciar_conteo_carpeta()
        _est = getattr(self, "_estado_actual", None)
        if _est is not None:
            self.dibujar(_est, forzar=True)
        self.page.update()

    def refrescar_contexto(self) -> None:  # noqa: C901
        canal = resumen_destino(self.config)
        nombre = str(self.config.get("canal_nombre") or "").strip()
        if nombre:
            self.destino_titulo.value = nombre
        elif canal.lower() in ("me", "self"):
            self.destino_titulo.value = t("gui_dest_guardados")
        elif canal:
            self.destino_titulo.value = canal
        else:
            self.destino_titulo.value = t("not_configured")
        self.destino_sub.value = t("gui_label_destino_actual")
        tema = "" if canal.lower() in ("me", "self") else str(self.config.get("tema_nombre") or "").strip()
        if not tema and self.config.get("es_foro") and not self.config.get("tema_id"):
            tema = t("gui_dest_tema_general")
        self.destino_tema.value = f"› {tema}" if tema else ""
        self.destino_tema.visible = bool(tema)
        self._actualizar_avatar_destino(canal, self.destino_titulo.value)
        falta_tema = bool(self.config.get("tema_id")) and not self.config.get("tema_nombre")
        if (not nombre or falta_tema) and canal and canal.lower() not in ("me", "self"):
            async def _resolver_titulo() -> None:
                titulo_, tema_ = await _resolver_nombre_destino(self.config, canal)
                if titulo_ and not self.config.get("canal_nombre"):
                    self.config["canal_nombre"] = titulo_
                    self.destino_titulo.value = titulo_
                if tema_ and not self.config.get("tema_nombre"):
                    self.config["tema_nombre"] = tema_
                    self.destino_tema.value = f"› {tema_}"
                    self.destino_tema.visible = True
                self.page.update()
            with contextlib.suppress(RuntimeError):
                tarea_tit = getattr(self, "_tarea_titulo", None)
                if tarea_tit is not None and not tarea_tit.done():
                    tarea_tit.cancel()
                self._tarea_titulo = asyncio.create_task(_resolver_titulo())
        sin_foto = ruta_foto_destino(canal) is None
        if (sin_foto and canal.lower() not in ("me", "self")
                and not getattr(self, "subiendo", False)):
            async def _bajar_foto() -> None:
                foto = await _foto_destino_al_vuelo(self.config, canal)
                if foto:
                    self._actualizar_avatar_destino(canal, self.destino_titulo.value)
                    self.page.update()
            with contextlib.suppress(RuntimeError):
                tarea_foto = getattr(self, "_tarea_foto", None)
                if tarea_foto is not None and not tarea_foto.done():
                    tarea_foto.cancel()
                self._tarea_foto = asyncio.create_task(_bajar_foto())

    def _actualizar_boton_subir(self) -> None:
        tiene_carpeta = bool((self.carpeta.value or "").strip())
        if self.subiendo:
            self.texto_boton_subir.value = t("gui_subida_subiendo")
            self.boton_subir.disabled = True
            self.boton_detener.visible = True
            self.boton_pausa.visible = True
            self.boton_ir_actual.visible = True
            return
        self.boton_detener.visible = False
        self.boton_pausa.visible = False
        self.boton_ir_actual.visible = False
        seleccionados_n, _tam = self._seleccion_actual()
        clave, cant, habilitado = estado_boton_subir(
            tiene_carpeta,
            seleccionados_n if tiene_carpeta else self.pendientes,
            self.config.get("dry_run", False),
        )
        if clave in ("gui_subida_n", "gui_subida_n_sim"):  # texto con tamaño según selección
            seleccionados_n, seleccionados_tam = self._seleccion_actual()
            if seleccionados_tam:
                clave_tam = clave + "_tamano"
                self.texto_boton_subir.value = t(
                    clave_tam, n=seleccionados_n,
                    tamano=formatear_tamano(seleccionados_tam, traductor.idioma))
            elif seleccionados_n:
                self.texto_boton_subir.value = t(clave, n=seleccionados_n)
            elif self._tamano_pendientes:
                clave_tam = clave + "_tamano"
                self.texto_boton_subir.value = t(
                    clave_tam, n=cant,
                    tamano=formatear_tamano(self._tamano_pendientes, traductor.idioma))
            else:
                self.texto_boton_subir.value = t(clave, n=cant)
        else:
            self.texto_boton_subir.value = t(clave)
        self.boton_subir.disabled = not (habilitado and estado_configuracion_ok(self.config))

    def _ajustar_limite_al_maximo(self) -> None:
        texto = (self.limite_tf.value or "").strip()
        if not texto:
            return
        try:
            n = int(texto)
        except ValueError:
            return
        maximo = self._maximo_seleccionable()
        if maximo == 0:
            self.limite_tf.value = ""
        elif n > maximo:
            self.limite_tf.value = str(maximo)

    def _al_cambiar_orden(self, _evento) -> None:
        self._ajustar_limite_al_maximo()
        if (self.carpeta.value or "").strip():
            self._refrescar_tabla(conservar=True)
        else:
            self.page.update()

    def _resetear_cabecera(self) -> None:
        """Pone la cabecera global a cero (olvidar, cambiar destino, reiniciar)."""
        self._parciales_pct = {}
        self._ya_historial = 0
        self._total_historial = 0
        self._estado_archivo = {}
        self.cab_titulo.value = ""
        self.cab_pct.value = ""
        self.cab_vel.value = ""
        self.cab_falta.value = ""
        self.cab_barra.value = 0
        self.seg_barra.value = []
        estado = getattr(self, "_estado_actual", None)
        if estado is not None:
            self.dibujar(estado, forzar=True)
        else:
            self.page.update()

    def _iniciar_conteo_carpeta(self) -> None:
        ruta_str = (self.carpeta.value or "").strip()
        if not ruta_str:
            self.pendientes = None
            self._pendientes_por_tipo = {}
            self.bloque_resumen.visible = False
            self.boton_historial.visible = False
            self.bloque_orden.visible = False
            self.texto_carpeta.value = t("gui_subida_elegir_carpeta")
            self.zona_carpeta.tooltip = None
            self.texto_carpeta_sub.value = t("gui_subida_elegir_carpeta_sub")
            self._actualizar_boton_subir()
            return

        if self._tarea_resumen is not None and not self._tarea_resumen.done():
            self._tarea_resumen.cancel()
        self._ticket_resumen += 1
        ticket = self._ticket_resumen
        self.pendientes = None
        self.texto_carpeta.value = abreviar_ruta(ruta_str)
        self.zona_carpeta.tooltip = ruta_str
        self.zona_carpeta.padding = 12
        self.texto_carpeta_sub.value = t("gui_subida_cambiar_carpeta")
        self.bloque_resumen.visible = True
        self.resumen.value = t("gui_subida_contando")
        self.resumen_sub.value = ""
        self._actualizar_boton_subir()

        idioma = traductor.idioma

        def _escanear() -> list:
            archivos = list(encontrar_archivos(Path(ruta_str), tipos=None))
            fechas = {}
            for archivo in archivos:
                try:
                    fechas[archivo] = obtener_timestamp_orden(archivo)
                except OSError:
                    pass
            return archivos, fechas

        async def _contar_y_mostrar() -> None:
            try:
                self.todos_los_archivos, self._fechas = await asyncio.to_thread(_escanear)
            except (ErrorDeUso, OSError):
                if ticket != self._ticket_resumen:
                    return
                self.pendientes = None
                self.resumen.value = ""
                self.resumen_sub.value = ""
                self._actualizar_boton_subir()
                self.page.update()
                return
            if ticket != self._ticket_resumen:
                return
            await self._resumir(ticket, idioma)

        self._tarea_resumen = asyncio.create_task(_contar_y_mostrar())

    async def _resumir(self, ticket: int, idioma: str) -> None:  # noqa: C901, PLR0915
        """Con los archivos ya escaneados, filtra por los chips activos y cuenta los pendientes."""
        canal = resumen_destino(self.config)
        destino = clave_destino_de(canal, tema_desde_config(self.config.get("tema_id"), canal))
        elegidos = filtrar_por_tipos(self.todos_los_archivos, self.tipos_activos)

        def _pendientes() -> list:
            registro = cargar_registro()
            return [a for a in elegidos if not ya_subido(registro, a, destino)]

        try:
            pend = await asyncio.to_thread(_pendientes)
        except RuntimeError:
            return
        _prem = bool(getattr(self, "_premium_cuenta", False))
        _lim = LIMITE_PREMIUM if _prem else LIMITE_GRATIS
        _clas = clasificar_archivos(pend, _lim)
        _omit = ([(r, t("gui_revision_motivo_vacio")) for r in _clas["vacios"]]
                 + [(r, t("gui_revision_motivo_sin_permiso")) for r in _clas["sin_permiso"]]
                 + [(r, t("gui_revision_motivo_grande")) for r in _clas["grandes"]])
        pend = _clas["ok"]
        if _omit:
            _nombres = ", ".join(r.name for r, _ in _omit[:MAX_NOMBRES_AVISO])
            if len(_omit) > MAX_NOMBRES_AVISO:
                _nombres += " …"
            _plan = "Premium" if _prem else "Gratis"
            self._aviso_limite.value = t("gui_limite_aviso", n=len(_omit),
                                          limite=("4 GB" if _prem else "2 GB"),
                                          plan=_plan, lista=_nombres)
            self._aviso_limite.visible = True
        else:
            self._aviso_limite.visible = False
        if ticket != self._ticket_resumen:
            return
        pend = ordenar_archivos(
            pend, self._orden_criterio, self._orden_descendente)
        limite = None
        try:
            texto_limite = (self.limite_tf.value or "").strip()
            if texto_limite:
                limite = max(1, int(texto_limite))
        except ValueError:
            limite = None
        pend = aplicar_limite(pend, limite)
        self.pendientes = len(pend)
        self._tamano_pendientes = tamano_total(pend)
        self._ya_historial = max(0, len(elegidos) - len(pend))
        self._total_historial = len(elegidos)
        self._filas_todas = filas_tabla(
            elegidos, cargar_registro(), destino,
            raiz=self.carpeta.value, fechas=self._fechas)
        self.filas_tabla = ordenar_filas(
            self._filas_todas,
            self._orden_criterio, self._orden_descendente)
        self.bloque_orden.visible = bool(self._filas_todas)
        por_tipo = {}
        for fila in self._filas_todas:
            if not fila["seleccionable"]:
                continue
            n, tam = por_tipo.get(fila["tipo"], (0, 0))
            por_tipo[fila["tipo"]] = (n + 1, tam + fila["tamano"])
        self._pendientes_por_tipo = por_tipo
        self.seleccionados = {
            str(fila["ruta"]) for fila in self.filas_tabla
            if fila["seleccionable"] and fila["tipo"] in self.tipos_activos
        }
        clave_res, datos_res = resumen_carpeta(len(elegidos), len(pend), tamano_total(pend), idioma)
        self.resumen.value = t(clave_res, **datos_res)
        self.resumen_sub.value = t("gui_subida_resumen_omitidos") if len(pend) > 0 else ""
        self._pintar_chips(idioma)
        self._pintar_tabla()
        self.boton_olvidar.visible = len(pend) >= 0
        self.boton_historial.visible = True
        self._actualizar_boton_subir()
        if not getattr(self, "subiendo", False):
            ya = max(0, len(elegidos) - len(pend))
            rep = getattr(self, "_reporte_actual", None)
            if rep is None:
                rep = ReporteEstado(self.dibujar)
                self._reporte_actual = rep
            rep.estado.total_archivos = ya + len(pend)
            rep.estado.completados = ya
            rep.estado.archivos = {}
            self.dibujar(rep.estado, forzar=True)
        self.page.update()

    def _al_ordenar_por(self, criterio: str) -> None:
        if criterio == self._orden_criterio:
            self._orden_descendente = not self._orden_descendente
        else:
            self._orden_criterio = criterio
            self._orden_descendente = False
        self._al_cambiar_orden(None)

    def _al_cambiar_filtro(self, _evento) -> None:
        self._refrescar_tabla(conservar=True)

    def _al_marcar_todos(self, _evento) -> None:
        if self.subiendo:
            return
        self.seleccionados = {
            str(fila["ruta"]) for fila in self.filas_tabla
            if fila["seleccionable"] and self._fila_visible(fila)
        }
        self._actualizar_resumen_seleccion()
        self._pintar_tabla()
        self._actualizar_boton_subir()
        self.page.update()

    def _al_marcar_ninguno(self, _evento) -> None:
        if self.subiendo:
            return
        self.seleccionados = set()
        self._actualizar_resumen_seleccion()
        self._pintar_tabla()
        self._actualizar_boton_subir()
        self.page.update()

    def _al_invertir(self, _evento) -> None:
        if self.subiendo:
            return
        for fila in self.filas_tabla:
            if fila["seleccionable"] and self._fila_visible(fila):
                clave = str(fila["ruta"])
                if clave in self.seleccionados:
                    self.seleccionados.discard(clave)
                else:
                    self.seleccionados.add(clave)
        self._actualizar_resumen_seleccion()
        self._pintar_tabla()
        self._actualizar_boton_subir()
        self.page.update()

    def _refrescar_tabla(self, conservar: bool = False) -> None:
        """Reordena en memoria y repinta. Los chips marcan/desmarcan, no ocultan."""
        self.filas_tabla = ordenar_filas(
            self._filas_todas,
            self._orden_criterio, self._orden_descendente)
        if not conservar:
            self.seleccionados = {
                str(fila["ruta"]) for fila in self.filas_tabla
                if fila["seleccionable"] and fila["tipo"] in self.tipos_activos
            }
        else:
            validas = {
                str(fila["ruta"]) for fila in self.filas_tabla
                if fila["seleccionable"]
            }
            self.seleccionados &= validas
        self._actualizar_resumen_seleccion()
        self._pintar_chips(traductor.idioma)
        self._pintar_tabla()
        self._actualizar_boton_subir()
        self.page.update()

    def _actualizar_resumen_seleccion(self) -> None:
        seleccionados_n, seleccionados_tam = self._seleccion_actual()
        clave_res, datos_res = resumen_carpeta(
            len(self.filas_tabla), seleccionados_n, seleccionados_tam, traductor.idioma)
        self.resumen.value = t(clave_res, **datos_res)

    def _al_cambiar_modo_seg(self, _evento) -> None:
        valores = list(self.modo_seg.selected or [])
        self.modo_mostrar = str(valores[0]) if valores else "todos"
        self._ajustar_limite_al_maximo()
        self._refrescar_tabla(conservar=True)

    def _al_limite_max(self, _evento) -> None:
        seleccionables = [
            f for f in self.filas_tabla
            if f["seleccionable"] and self._fila_visible(f)
        ]
        self.limite_tf.value = str(len(seleccionables)) if seleccionables else ""
        self._refrescar_tabla(conservar=True)

    def _fila_visible(self, fila) -> bool:
        filtro = (self.filtro_nombre.value or "").strip().lower()
        if filtro and filtro not in fila["nombre"].lower():
            return False
        modo = self.modo_mostrar
        if modo == "pendientes" and fila["ya_subido"]:
            return False
        if modo == "subidos" and not fila["ya_subido"]:
            return False
        if self.filtro_error:
            e = self._estado_archivo.get(str(fila["ruta"]))
            if not e or e.get("estado") != "error":
                return False
        return True

    def _maximo_seleccionable(self) -> int:
        return sum(
            1 for f in self.filas_tabla
            if f["seleccionable"] and self._fila_visible(f)
        )

    def _limite_actual(self) -> int | None:
        try:
            texto = (self.limite_tf.value or "").strip()
            if not texto:
                return None
            n = int(texto)
        except ValueError:
            return None
        maximo = self._maximo_seleccionable()
        if n <= 0:
            self.limite_tf.value = ""
            return None
        if maximo and n > maximo:
            n = maximo
            self.limite_tf.value = str(n)
        return n

    def _rutas_para_subir(self) -> list:
        if self.subiendo and self._rutas_congeladas:
            return list(self._rutas_congeladas)
        seleccionadas = [
            fila["ruta"] for fila in self.filas_tabla
            if (str(fila["ruta"]) in self.seleccionados
                and fila["seleccionable"] and self._fila_visible(fila))
        ]
        limite = self._limite_actual()
        return seleccionadas[:limite] if limite else seleccionadas

    def _seleccion_actual(self) -> tuple[int, int]:
        rutas = self._rutas_para_subir()
        tamano = 0
        for ruta in rutas:
            try:
                tamano += ruta.stat().st_size
            except OSError:
                pass
        return len(rutas), tamano

    def _pintar_tabla(self) -> None:  # noqa: C901, PLR0912, PLR0915
        visibles = [
            fila for fila in self.filas_tabla
            if self._fila_visible(fila)
        ]

        firma = (
            self._limite_actual(),
            self.subiendo,
            self._sesion_id,
            tuple(
                (str(fila["ruta"]), str(fila["ruta"]) in self.seleccionados,
                 fila["nombre"], fila["tamano"], fila["fecha"])
                for fila in visibles
            ),
        )
        if firma == self._firma_tabla:
            return
        rutas_subir = self._rutas_para_subir()
        pos = {str(ruta): i + 1 for i, ruta in enumerate(rutas_subir)}
        seleccionables = [f for f in visibles if f["seleccionable"]]
        total = len(seleccionables)
        marcados = len(rutas_subir)
        parcial = 0 < marcados < total
        maestro = ft.Checkbox(
            label=t("gui_tabla_todos"),
            value=None if parcial else (total > 0 and marcados == total),
            tristate=parcial,
            on_change=lambda _e: self._al_marcar_todos(None)
            if marcados < total else self._al_marcar_ninguno(None),
            disabled=self.subiendo,
        )
        self.tabla_toolbar.controls = [
            maestro,
            ft.Container(expand=True),
            ft.IconButton(icon=ft.Icons.SWAP_HORIZ,
                          tooltip=t("gui_tabla_invertir_tooltip"),
                          on_click=self._al_invertir,
                          disabled=self.subiendo),
            ft.Container(
                content=ft.Text(t("gui_tabla_contador_nm", n=marcados, total=total), size=12),
                padding=ft.Padding(8, 2, 8, 2), border_radius=99,
                border=ft.Border.all(1, ft.Colors.with_opacity(0.2, ft.Colors.ON_SURFACE)),
            ),
        ]
        def _cabecera(clave: str, etiqueta: str, ancho: int | None, expandir: bool) -> ft.Control:
            activo = clave == self._orden_criterio
            texto = t(etiqueta)
            if activo:
                texto += " ▼" if self._orden_descendente else " ▲"
            boton = ft.TextButton(
                content=ft.Text(texto, weight=ft.FontWeight.W_600 if activo else None,
                                color=COLOR_ACENTO if activo else None),
                on_click=lambda _e, k=clave: self._al_ordenar_por(k),
                tooltip=t("gui_tabla_ordenar_tooltip", columna=t(etiqueta)),
            )
            if expandir:
                return ft.Container(content=boton, expand=True)
            return ft.Container(content=boton, width=ancho)
        self.tabla_cabecera.controls = [
            ft.Text("#", width=28, weight=ft.FontWeight.W_600),
            ft.Container(width=28),
            _cabecera("nombre", "gui_col_nombre", None, True),
            _cabecera("tipo", "gui_col_tipo", 70, False),
            _cabecera("tamano", "gui_col_tamano", 76, False),
            _cabecera("fecha", "gui_col_fecha", 84, False),
            ft.Text(t("gui_col_estado"), width=110, weight=ft.FontWeight.W_600),
        ]
        filas_controles = []
        self._parciales_pct = {}
        canal_dest = resumen_destino(self.config)
        clave_dest = clave_destino_de(canal_dest,
                                      tema_desde_config(self.config.get("tema_id"), canal_dest))
        for fila in visibles[:TOPE_FILAS_TABLA]:
            clave = str(fila["ruta"])
            try:
                ruta_obj = Path(fila["ruta"])
                parcial = cargar_parcial(ruta_obj, clave_dest,
                                         int(fila["tamano"]),
                                         int(ruta_obj.stat().st_mtime))
            except (OSError, TypeError, ValueError):
                parcial = None
            if parcial and parcial.get("part_count"):
                self._parciales_pct[clave] = int(
                    100 * len(parcial["completadas"]) / parcial["part_count"])
            marcada = clave in self.seleccionados
            if fila["ya_subido"]:
                casilla = ft.Container(
                    width=30, height=30, alignment=ft.Alignment(0, 0),
                    content=ft.Icon(ft.Icons.CHECK_CIRCLE,
                                   color=ft.Colors.GREEN, size=20),
                )
            else:
                casilla = ft.Checkbox(
                    value=(marcada and fila["seleccionable"]),
                    disabled=self.subiendo or not fila["seleccionable"],
                    on_change=lambda e, k=clave: self._al_marcar_fila(k, e.control.value),
                )
            tamano = formatear_tamano(fila["tamano"], traductor.idioma)
            fecha = formatear_fecha(fila["fecha"], traductor.idioma)
            nombre = fila["nombre"]
            subtitulo = fila["subtitulo"]
            if subtitulo:
                nombre = subtitulo + " / " + nombre
            color_fila = None
            estado_txt = ft.Text("", width=90, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS)
            estado_icon = ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, size=16, color=ft.Colors.GREY)
            estado_bar = ft.ProgressBar(width=110, height=3, value=0, visible=False)
            self._refs_estado[clave] = {"icon": estado_icon, "txt": estado_txt, "bar": estado_bar}
            fila_ctrl = ft.Row([
                ft.Text(str(pos.get(clave, "–")), width=28),
                ft.Container(content=casilla, width=28, alignment=ft.Alignment(0, 0)),
                ft.Text(nombre, expand=True, no_wrap=True,
                         overflow=ft.TextOverflow.ELLIPSIS, tooltip=fila["nombre"],
                         color=color_fila),
                ft.Text(etiqueta_tipo_corta(fila["tipo"]), width=70, color=color_fila),
                ft.Text(tamano, width=76, color=color_fila),
                ft.Text(fecha, width=84, color=color_fila),
                ft.Column([ft.Row([estado_icon, estado_txt], spacing=4), estado_bar], spacing=2, width=110),
            ], spacing=6, key=ft.ScrollKey(f"fila_{clave}"))
            if fila["seleccionable"] and not self.subiendo:
                gestor = ft.GestureDetector(
                    content=fila_ctrl,
                    on_pan_start=lambda _e, k=clave: self._al_marcar_fila(k, k not in self.seleccionados),
                    on_pan_end=lambda _e: None,
                )
                filas_controles.append(gestor)
            else:
                filas_controles.append(fila_ctrl)
        if len(visibles) > TOPE_FILAS_TABLA:
            filas_controles.append(ft.Text(t("gui_tabla_mas", n=len(visibles) - TOPE_FILAS_TABLA), size=12))
        elif visibles:
            filas_controles.append(ft.Text(t("gui_tabla_fin"), size=11,
                                           color=ft.Colors.with_opacity(0.45, ft.Colors.ON_SURFACE)))
        if not filas_controles:
            filas_controles.append(ft.Text(t("gui_tabla_vacia"), size=13))
        self.tabla_lista.controls = filas_controles
        self._firma_tabla = firma
        for _fila in visibles[:TOPE_FILAS_TABLA]:
            self._actualizar_celda_estado(str(_fila["ruta"]))
        seleccionados_n, seleccionados_tam = self._seleccion_actual()
        self.contador_tabla.value = t(
            "gui_tabla_contador", n=seleccionados_n, tam=formatear_tamano(seleccionados_tam, traductor.idioma))

    def _al_marcar_fila(self, ruta: str, marcada: bool) -> None:
        if self.subiendo:
            return
        if marcada:
            self.seleccionados.add(ruta)
        else:
            self.seleccionados.discard(ruta)
        self._actualizar_resumen_seleccion()
        self._pintar_tabla()
        self._actualizar_boton_subir()
        self.page.update()

    def _pintar_chips(self, idioma: str) -> None:
        resumen = self._pendientes_por_tipo or {}
        for tipo, datos in self.chips.items():
            cantidad, tamano = resumen.get(tipo, (0, 0))
            activo = tipo in self.tipos_activos
            hay_carpeta = bool((self.carpeta.value or "").strip())
            datos["subtitulo"].value = (
                t("gui_tipo_pendientes", n=cantidad,
                  tam=formatear_tamano(tamano, idioma)) if hay_carpeta else "")
            datos["check"].color = COLOR_ACENTO if activo else ft.Colors.TRANSPARENT
            datos["tarjeta"].border = ft.Border.all(
                1.5 if activo else 1,
                COLOR_ACENTO if activo else ft.Colors.with_opacity(0.2, ft.Colors.ON_SURFACE))

    def _al_cambiar_tipo(self, tipo: str) -> None:
        if tipo in self.tipos_activos:
            self.tipos_activos.discard(tipo)
        else:
            self.tipos_activos.add(tipo)
        self.config["tipos_activos"] = sorted(self.tipos_activos)
        try:
            guardar_config(self.config)
        except OSError as exc:
            log.debug("No se pudo guardar tipos_activos: %s", exc)
        if not (self.carpeta.value or "").strip():
            self._pintar_chips(traductor.idioma)
            self.page.update()
            return
        self._pintar_chips(traductor.idioma)
        self._refrescar_tabla()

    def _al_cambiar_opciones_boton(self, _evento):
        self._actualizar_boton_subir()
        self.page.update()

    def _proponer_destino(self) -> None:
        """Ofrece el destino con el que se subió antes esta carpeta, sin cambiar nada solo."""
        actual = clave_destino_de(
            resumen_destino(self.config),
            tema_desde_config(self.config.get("tema_id"), resumen_destino(self.config)))
        previo = proponer_destino_carpeta(
            destinos_recordados(self.config.get("destinos_carpeta"), self.carpeta.value),
            actual,
        )
        # Solo sugerir si el canal (sin tema) es distinto del actual.
        canal_actual = str(resumen_destino(self.config) or "").strip()
        canal_previo = str(previo or "").partition("#")[0]
        if canal_previo and canal_previo == canal_actual:
            previo = ""
        self._destino_previo = previo
        self.fila_previo.visible = bool(previo)
        if previo:
            canal_p, _, tema_p = str(previo).partition("#")
            nombre = t("gui_dest_guardados") if previo.lower() == "me" else canal_p
            if tema_p:
                nombre = destino_y_tema(nombre, tema_p)
            self.texto_previo.value = t("gui_carpeta_destino_previo", nombre=nombre)
            actual = str(self.config.get("canal") or "").strip()
            self._pintar_avatar_previo(self.avatar_previo_actual, actual)
            self._pintar_avatar_previo(self.avatar_previo_coincide, previo)
            if previo.lower() != "me" and previo.lstrip("-").isdigit():
                async def _resolver_previo() -> None:
                    titulo_, _tema = await _resolver_nombre_destino(self.config, previo)
                    if titulo_:
                        self.texto_previo.value = t("gui_carpeta_destino_previo", nombre=titulo_)
                    self._pintar_avatar_previo(self.avatar_previo_coincide, previo)
                    self.page.update()
                with contextlib.suppress(RuntimeError):
                    asyncio.create_task(_resolver_previo())

    def _pintar_avatar_previo(self, control: ft.Container, canal: str) -> None:
        limpio = str(canal or "").strip()
        foto = ruta_foto_destino(limpio) if limpio else None
        if foto:
            control.bgcolor = None
            control.content = ft.Image(src=foto, width=28, height=28, fit=ft.BoxFit.COVER)
        elif limpio.lower() in ("", "me", "self"):
            control.bgcolor = _superficie_tarjeta()
            control.content = ft.Icon(ft.Icons.BOOKMARK, size=14)
        else:
            inicial = (limpio.lstrip("-@")[:1] or "?").upper()
            control.bgcolor = COLOR_ACENTO
            control.content = ft.Text(inicial, size=12, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
    def _usar_destino_previo(self, _evento) -> None:
        if not self._destino_previo:
            return
        canal_previo, _, tema_previo = str(self._destino_previo).partition("#")
        _DESTINO_PRESELECCIONADO["canal"] = canal_previo
        _DESTINO_PRESELECCIONADO["tema_id"] = tema_previo
        _DESTINO_PRESELECCIONADO["tema_nombre"] = ""
        _ABRIR_CAMBIAR["abrir"] = True
        if self._ir_a_config is not None:
            self._ir_a_config(None)
        _b = _BOTON_CAMBIAR.get("boton")
        if _b is not None and getattr(_b, "on_click", None) is not None:
            with contextlib.suppress(RuntimeError):
                _b.on_click(None)
        return
        self.config["canal"] = canal_previo
        self.config["tema_id"] = tema_previo
        self.config["tema_nombre"] = ""
        self.config["canal_nombre"] = ""
        try:
            guardar_config(self.config)
        except OSError as exc:
            log.debug("No se pudo guardar el destino: %s", exc)
        self.fila_previo.visible = False
        self._ticket_resumen += 1
        tarea_res = getattr(self, "_tarea_resumen", None)
        if tarea_res is not None and not tarea_res.done():
            tarea_res.cancel()
        tarea_tit = getattr(self, "_tarea_titulo", None)
        if tarea_tit is not None and not tarea_tit.done():
            tarea_tit.cancel()
        tarea_foto = getattr(self, "_tarea_foto", None)
        if tarea_foto is not None and not tarea_foto.done():
            tarea_foto.cancel()
        self._estado_archivo = {}
        self.seleccionados = set()
        self._ya_historial = 0
        self._total_historial = 0
        self.refrescar_contexto()
        self._iniciar_conteo_carpeta()
        self.dibujar(self._estado_actual or ReporteEstado(self.dibujar).estado, forzar=True)
        self.page.update()
    def _construir_vista(self) -> ft.Column:
        fila_destino = [
            self.destino_avatar,
            ft.Column([self.destino_titulo, self.destino_tema], spacing=2, expand=True),
        ]
        fila_destino.append(
            ft.TextButton(content=ft.Text(t("gui_btn_cambiar")), on_click=self._al_cambiar_destino)
        )
        tarjeta_cuenta = _tarjeta([ft.Row(
            [
                self.cuenta_avatar,
                ft.Column(
                    [self.cuenta_nombre,
                     ft.Row([self.cuenta_telefono, self.ojo], spacing=4,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER)],
                    spacing=2, expand=True),
                ft.Icon(ft.Icons.ARROW_FORWARD, size=18),
                *fila_destino,
            ],
            spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )])

        bloque_carpeta = _tarjeta([
            ft.Row([self.zona_carpeta]),
            ft.Row([self.bloque_resumen], expand=True),
            ft.Text(t("gui_tipos_titulo"), size=15, weight=ft.FontWeight.W_600),
            self.fila_chips,
            ft.Row([
                self.boton_olvidar,
            ], alignment=ft.MainAxisAlignment.END),
        ])
        self.bloque_orden = _tarjeta([
            ft.Text(t("gui_orden_filtros_titulo"), size=15, weight=ft.FontWeight.W_600),
            self.filtro_nombre,
            self.fila_filtros,
            self.ayuda_limite,
            ft.Divider(),
            ft.Container(
                content=ft.Column([
                    self.tabla_toolbar,
                    self.tabla_cabecera,
                    ft.Divider(height=1,
                                color=ft.Colors.with_opacity(0.18, ft.Colors.ON_SURFACE)),
                    self.tabla_lista,
                ], spacing=0),
                border=ft.Border.all(1, ft.Colors.with_opacity(0.18, ft.Colors.ON_SURFACE)),
                border_radius=12,
                padding=ft.Padding(8, 8, 8, 8),
            ),
            self.contador_tabla,
            ft.Text(t("gui_tabla_nota"), size=12,
                    color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
        ])
        self.bloque_orden.visible = False


        scroll_col = ft.Column(
            [
                ft.Text(t("gui_subida_titulo"), size=26, weight=ft.FontWeight.BOLD),
                tarjeta_cuenta,
                bloque_carpeta,
                self.fila_previo,
                self.bloque_orden,
                self.bloque_progreso,
            ],
            spacing=16,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )
        barra_acciones = ft.Row(
            [self.boton_subir, self.boton_pausa, self.boton_detener, self.boton_reintentar],
            spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.scroll_col = scroll_col
        return ft.Column([self.cabecera_global, scroll_col, barra_acciones], spacing=8, expand=True)

    def leer_ajustes(self) -> AjustesVentana:

        rutas = self._rutas_para_subir()
        return AjustesVentana(
            tipos=frozenset(self.tipos_activos),
            borrar_local=self.config.get("borrar_tras_subir", False),
            dry_run=self.config.get("dry_run", False),
            orden=self._orden_criterio,
            descendente=self._orden_descendente,
            limite=None,
            archivos=tuple(rutas) if rutas else None,
            tema_id=tema_desde_config(
                self.config.get("tema_id"), resumen_destino(self.config)),
        )

    def mostrar_error(self, error: ErrorDeUso) -> None:
        self.resultado.value = "\n".join([
            t(error.clave, **error.datos),
            *(t(pista) for pista in error.pistas),
        ])
        self.resultado.color = ft.Colors.RED

    def _texto_estado(self, clave: str, fila: dict) -> str:  # noqa: PLR0911
        e = self._estado_archivo.get(clave)
        if e:
            s = e.get("estado")
            if s == "subiendo":
                total = e.get("total") or 0
                pct = int(e.get("hechos", 0) * 100 / total) if total else 0
                return f"{pct}%"
            if s == "listo":
                return t("gui_estado_listo")
            if s == "error":
                return t("gui_estado_error")
            if s == "cancelado":
                return t("gui_estado_cancelado")
            if s == "en_cola":
                pct = self._parciales_pct.get(clave)
                if pct:
                    return t("gui_estado_en_cola") + " · " + str(pct) + "%"
                return t("gui_estado_en_cola")
            if s == "reintento":
                detalle = str(e.get("detalle") or "")
                seg = "".join(ch for ch in detalle if ch.isdigit())
                return f"↻ {seg}s" if seg else "↻"
        if fila.get("ya_subido"):
            return t("gui_estado_subido")
        pct = self._parciales_pct.get(clave)
        return str(pct) + "%" if pct else "—"

    def _texto_estado_largo(self, clave: str, fila: dict) -> str:  # noqa: PLR0911
        e = self._estado_archivo.get(clave)
        if e:
            s = e.get("estado")
            if s == "subiendo":
                total = e.get("total") or 0
                pct = int(e.get("hechos", 0) * 100 / total) if total else 0
                return f"{t('gui_estado_subiendo')} {pct}%"
            if s == "listo":
                return t("gui_estado_listo")
            if s == "error":
                return t("gui_estado_error")
            if s == "cancelado":
                return t("gui_estado_cancelado")
            if s == "en_cola":
                pct = self._parciales_pct.get(clave)
                if pct:
                    return t("gui_estado_en_cola") + " · " + str(pct) + "%"
                return t("gui_estado_en_cola")
            if s == "reintento":
                detalle = str(e.get("detalle") or "")
                return t("gui_estado_reintento") + (f" {detalle}" if detalle else "")
        if fila.get("ya_subido"):
            return t("gui_estado_subido")
        pct = self._parciales_pct.get(clave)
        return t("gui_estado_pendiente_pct", pct=pct) if pct else t("gui_estado_pendiente")
    def _icono_estado(self, clave: str, fila: dict):  # noqa: PLR0911
        e = self._estado_archivo.get(clave)
        s = e.get("estado") if e else None
        if s == "subiendo":
            return ft.Icons.AUTORENEW, ft.Colors.BLUE
        if s == "listo" or fila.get("ya_subido"):
            return ft.Icons.CHECK_CIRCLE, ft.Colors.GREEN
        if s == "error":
            return ft.Icons.ERROR_OUTLINE, ft.Colors.RED
        if s == "cancelado":
            return ft.Icons.STOP_CIRCLE, ft.Colors.ORANGE
        if s == "en_cola":
            return ft.Icons.HOURGLASS_EMPTY, ft.Colors.GREY
        if s == "reintento":
            return ft.Icons.SYNC, ft.Colors.AMBER
        return ft.Icons.RADIO_BUTTON_UNCHECKED, ft.Colors.GREY

    def _actualizar_celda_estado(self, clave: str) -> None:
        ref = self._refs_estado.get(clave)
        if not ref:
            return
        fila = next((f for f in self.filas_tabla if str(f["ruta"]) == clave), None)
        fila = fila or {"ya_subido": False, "ruta": clave}
        e = self._estado_archivo.get(clave)
        ref["txt"].value = self._texto_estado(clave, fila)
        ref["txt"].tooltip = self._texto_estado_largo(clave, fila)
        icono, color = self._icono_estado(clave, fila)
        if ref.get("icon") is not None:
            ref["icon"].name = icono
            ref["icon"].color = color
        ref["txt"].color = color if e and e.get("estado") in ("error", "cancelado") else None
        if ref.get("bar") is not None:
            if e and e.get("estado") == "subiendo" and e.get("total"):
                ref["bar"].visible = True
                ref["bar"].value = min(1.0, e.get("hechos", 0) / e["total"])
            else:
                ref["bar"].visible = False
        if e and e.get("detalle"):
            ref["txt"].tooltip = str(e["detalle"])
        else:
            ref["txt"].tooltip = None
    def _pintar_segmentos(self) -> None:
        rutas = [str(f["ruta"]) for f in self.filas_tabla
                 if self._fila_visible(f) and (str(f["ruta"]) in self.seleccionados or f.get("ya_subido"))]
        if not rutas or len(rutas) > MAX_SEGMENTOS:
            self.seg_barra.visible = False
            self.seg_barra.controls = []
            self._segmentos.clear()
            self.cab_barra.visible = True
            return
        self.cab_barra.visible = False
        self.seg_barra.visible = True
        if list(self._segmentos) == rutas:
            return
        self._segmentos.clear()
        controles = []
        for ruta in rutas:
            fila = next((f for f in self.filas_tabla if str(f["ruta"]) == ruta), None)
            nombre = fila["nombre"] if fila else str(ruta)
            seg = ft.Container(expand=True, height=8, border_radius=2,
                               bgcolor=ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE),
                               on_click=lambda e, k=ruta: asyncio.create_task(self._ir_a_fila(k)),
                               tooltip=nombre)
            self._segmentos[ruta] = seg
            controles.append(seg)
        self.seg_barra.controls = controles

    def _actualizar_segmentos(self) -> None:
        if not self._segmentos:
            return
        for ruta, seg in self._segmentos.items():
            e = self._estado_archivo.get(ruta)
            s = e.get("estado") if e else None
            fila = next((f for f in self.filas_tabla if str(f["ruta"]) == ruta), None)
            if s == "subiendo":
                color = ft.Colors.BLUE
            elif s == "listo" or (fila and fila.get("ya_subido")):
                color = ft.Colors.GREEN
            elif s == "error":
                color = ft.Colors.RED
            elif s == "reintento":
                color = ft.Colors.AMBER
            elif s == "en_cola":
                color = ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE)
            else:
                color = ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE)
            seg.bgcolor = color
    def _al_evento_archivo(self, evento) -> None:
        if not self.subiendo:
            return
        self._estado_archivo[evento.clave] = {
            "estado": evento.estado,
            "hechos": evento.bytes_hechos,
            "total": evento.bytes_total,
            "detalle": evento.detalle,
        }
        self._dirty.add(evento.clave)

    async def _ir_a_fila(self, clave: str) -> None:
        if getattr(self, "scroll_col", None) is None:
            return
        with contextlib.suppress(RuntimeError):
            await self.scroll_col.scroll_to(
                scroll_key=ft.ScrollKey(f"fila_{clave}"),
                duration=250, curve=ft.AnimationCurve.EASE_OUT)

    def dibujar(self, estado, forzar: bool = False) -> None:
        """Redibuja el progreso, con un límite de frecuencia para no saturar la ventana."""
        self._estado_actual = estado
        self.cerrar_qr()
        ahora = time.monotonic()
        if not forzar and ahora - self.ultimo_dibujo < INTERVALO_REDIBUJO:
            return
        self.ultimo_dibujo = ahora
        listos_sesion = sum(1 for e in getattr(self, "_estado_archivo", {}).values()
                            if e.get("estado") == "listo")
        hechos_cab = getattr(self, "_ya_historial", 0) + listos_sesion
        total_cab = getattr(self, "_total_historial", 0)
        if total_cab > 0 or estado.archivos:
            self.bloque_progreso.visible = True
        self.texto_total.value = (
            f"{t('progress_total_label')}  {hechos_cab}/{total_cab}"
        )
        self.barra_total.value = (hechos_cab / total_cab) if total_cab else 0.0
        activos = list(estado.archivos.values())
        self.cab_titulo.value = t("gui_cabecera_progreso",
                                  hechos=hechos_cab, total=total_cab)
        self.cab_pct.value = (f"{int((hechos_cab / total_cab) * 100)}%"
                              if total_cab else "0%")
        en_curso = getattr(self, "subiendo", False) and total_cab > 0
        vel = sum(velocidad_tarea(x, ahora) or 0 for x in activos) if en_curso else 0
        if vel > 0:
            self._ultima_vel = vel
        vel_mostrar = vel or (self._ultima_vel if activos else 0)
        self.cab_vel.value = (formatear_velocidad(vel_mostrar, traductor.idioma)
                              if en_curso and vel_mostrar else "")
        rest = [restante_tarea(x, ahora) for x in activos] if en_curso else []
        rest = [r for r in rest if r is not None]
        if rest:
            self.cab_falta.value = t("gui_cabecera_faltan",
                                     tiempo=formatear_duracion(max(rest)))
        elif en_curso and vel_mostrar and estado.total_archivos > 0:
            faltan_bytes = max(0, estado.total_archivos - estado.completados)
            seg = faltan_bytes * 20 / vel_mostrar  # aprox 20 MB por archivo
            self.cab_falta.value = t("gui_cabecera_faltan",
                                     tiempo=formatear_duracion(seg))
        else:
            self.cab_falta.value = ""
        self.cab_barra.value = fraccion_total(estado)
        self._pintar_segmentos()
        self._actualizar_segmentos()
        for clave in list(self._dirty):
            self._actualizar_celda_estado(clave)
        self._dirty.clear()
        fallidas = sum(1 for e in self._estado_archivo.values()
                       if e.get("estado") == "error")
        self.cab_errores.visible = fallidas > 0
        if fallidas:
            self.cab_errores.content = ft.Text(t("gui_error_chip", n=fallidas))
        self.boton_reintentar.visible = (not self.subiendo) and fallidas > 0
        with contextlib.suppress(RuntimeError):
            self.page.update()

    def _fila_progreso(self, tarea, ahora: float) -> ft.Control:
        """Nombre, barra y detalle (bytes, velocidad y tiempo restante) de un archivo."""
        partes = [f"{formatear_tamano(tarea.hechos, traductor.idioma)} / "
                  f"{formatear_tamano(tarea.total, traductor.idioma)}"]
        velocidad = velocidad_tarea(tarea, ahora)
        if velocidad:
            partes.append(formatear_velocidad(velocidad, traductor.idioma))
        restante = restante_tarea(tarea, ahora)
        if restante is not None:
            partes.append(t("gui_progreso_restante", tiempo=formatear_duracion(restante)))
        return ft.Column([
            ft.Row([
                ft.Text(tarea.nombre, expand=True, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS,
                        tooltip=tarea.nombre),
                ft.Text(f"{tarea.porcentaje:.0f}%"),
            ]),
            ft.ProgressBar(value=tarea.porcentaje / 100),
            ft.Text(" · ".join(partes), size=12, color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE)),
        ], spacing=4)

    def agregar_evento(self, nivel: str, texto: str, tipo: str | None = None) -> None:
        self.bloque_progreso.visible = True
        iconos = {
            "subiendo": (ft.Icons.CLOUD_UPLOAD, ft.Colors.BLUE),
            "ok": (ft.Icons.CHECK_CIRCLE, ft.Colors.GREEN),
            "pausa": (ft.Icons.PAUSE_CIRCLE, ft.Colors.AMBER),
            "fin": (ft.Icons.FLAG, ft.Colors.GREEN),
            "info": (ft.Icons.INFO_OUTLINE, None),
        }
        if tipo in iconos:
            icono, color = iconos[tipo]
        elif nivel in ("ERROR", "CRITICAL"):
            icono, color = ft.Icons.ERROR_OUTLINE, ft.Colors.RED
        elif nivel == "WARNING":
            icono, color = ft.Icons.WARNING_AMBER, ft.Colors.ORANGE
        else:
            icono, color = ft.Icons.INFO_OUTLINE, None
        self.eventos.controls.append(ft.Row(
            [ft.Icon(icono, size=14, color=color),
             ft.Text(texto, size=12, color=color, expand=True)],
            spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ))
        del self.eventos.controls[:-MAX_EVENTOS]
        if nivel in ("ERROR", "CRITICAL"):
            self._ev_errores += 1
        if self._ev_errores:
            self.ev_contador.value = (
                f"{len(self.eventos.controls)} · {self._ev_errores}")
        else:
            self.ev_contador.value = str(len(self.eventos.controls))
        self.page.update()

    async def mostrar_qr(self, url: str) -> None:
        """Abre el diálogo con el QR; si ya está abierto, solo cambia el dibujo."""
        if self.qr_cancelado:
            raise ErrorDeUso("gui_err_login_cancelado")
        dibujo = dibujar_codigo_qr(url)
        if self.dialogo_qr is None:
            self.dialogo_qr = ft.AlertDialog(
                modal=True,
                title=ft.Text(t("gui_qr_title")),
                content=ft.Column(
                    [ft.Text(t("gui_qr_instrucciones"), width=360), dibujo],
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                actions=[
                    ft.TextButton(
                        content=ft.Text(t("gui_btn_cancelar")),
                        on_click=self.al_cancelar_qr,
                    )
                ],
            )
            self.page.show_dialog(self.dialogo_qr)
        else:
            self.dialogo_qr.content.controls[1] = dibujo
            self.page.update()

    def cerrar_qr(self) -> None:
        if self.dialogo_qr is not None:
            self.dialogo_qr = None
            self.page.pop_dialog()

    def al_cancelar_qr(self, _evento):
        self.qr_cancelado = True
        self.cerrar_qr()

    async def pedir_con_qr(self, clave: str) -> str:
        """Pide la contraseña de dos pasos cerrando antes el diálogo del QR."""
        self.cerrar_qr()
        return await pedir_dato_login(self.page, clave)

    async def confirmar_borrado(self) -> bool:
        decision = asyncio.get_running_loop().create_future()

        def decidir(valor: bool):
            def al_pulsar(_evento):
                self.page.pop_dialog()
                if not decision.done():
                    decision.set_result(valor)
            return al_pulsar

        self.page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text(t("gui_confirm_borrar_title")),
            content=ft.Text(t("gui_confirm_borrar_body")),
            actions=[
                ft.TextButton(content=ft.Text(t("gui_btn_cancelar")), on_click=decidir(False)),
                ft.Button(content=ft.Text(t("gui_btn_confirmar_borrar")), on_click=decidir(True)),
            ],
        ))
        return await decision

    async def al_elegir(self, _evento):
        """Explorador de archivos (se ve el contenido); la carpeta sale del archivo elegido."""
        elegidos = await self.selector.pick_files(
            dialog_title=t("gui_elegir_archivo_titulo"),
            initial_directory=(self.carpeta.value or None),
            allow_multiple=True,
        )
        await self._usar_carpeta(carpeta_de_seleccion([f.path for f in elegidos or []]))

    async def _al_olvidar_subidos(self, _evento) -> None:
        """Confirma y borra del registro lo subido de esta carpeta para el destino actual."""
        ruta = (self.carpeta.value or "").strip()
        if not ruta:
            return
        canal = resumen_destino(self.config)
        destino = clave_destino_de(canal, tema_desde_config(self.config.get("tema_id"), canal))
        futuro: list = [None]

        def cerrar(valor: bool) -> None:
            self.page.pop_dialog()
            if futuro[0] is not None and not futuro[0].done():
                futuro[0].set_result(valor)

        self.page.show_dialog(ft.AlertDialog(
            modal=True,
            bgcolor=COLOR_TARJETA,
            title=ft.Text(t("gui_olvidar_titulo")),
            content=ft.Text(t("gui_olvidar_confirmar")),
            actions=[
                ft.TextButton(content=ft.Text(t("gui_btn_cancelar")), on_click=lambda _e: cerrar(False)),
                ft.Button(content=ft.Text(t("gui_olvidar_boton")), on_click=lambda _e: cerrar(True)),
            ],
        ))
        futuro[0] = asyncio.get_running_loop().create_future()
        if not await futuro[0]:
            return
        registro = cargar_registro()
        nuevo, borradas = borrar_para_carpeta(registro, ruta, destino)
        if borradas:
            guardar_registro(nuevo)
            self.resumen_sub.value = t("gui_olvidar_hecho", n=borradas)
            limpiar_parciales_de_carpeta(ruta)
            self._resetear_cabecera()
            self._iniciar_conteo_carpeta()
            self._refrescar_tabla(conservar=True)
        else:
            self.resumen_sub.value = t("gui_olvidar_nada")
        limpiar_parciales_de_carpeta(ruta)
        self._iniciar_conteo_carpeta()

    def _bloquear_controles(self, activo: bool) -> None:
        """Deshabilita filtros, selección, orden y Olvidar mientras se sube."""
        self.filtro_nombre.disabled = activo
        self.modo_seg.disabled = activo
        self.limite_tf.disabled = activo
        self.boton_max.disabled = activo
        self.boton_olvidar.disabled = activo
        self.tabla_toolbar.disabled = activo
        self.tabla_cabecera.disabled = activo
        self.fila_chips.disabled = activo
    def _al_toggle_filtro_error(self, _evento) -> None:
        self.filtro_error = not self.filtro_error
        self._refrescar_tabla(conservar=True)

    async def _al_reintentar_fallidos(self, _evento) -> None:
        fallidas = [clave for clave, e in self._estado_archivo.items()
                    if e.get("estado") == "error"]
        if not fallidas:
            return
        self.seleccionados = set(fallidas)
        self.filtro_error = False
        self.limite_tf.value = ""
        self.modo_mostrar = "todos"
        self.modo_seg.selected = ["todos"]
        self._refrescar_tabla(conservar=True)
        await self.al_subir(None)
    async def _al_ir_actual(self, _evento) -> None:
        for estado in ("subiendo", "reintento", "en_cola"):
            clave = next((k for k, v in self._estado_archivo.items()
                          if v.get("estado") == estado), None)
            if clave is not None:
                break
        else:
            clave = next((k for k, v in self._estado_archivo.items()
                          if v.get("hechos", 0) > 0), None)
        if clave is None:
            return
        with contextlib.suppress(RuntimeError):
            await self.scroll_col.scroll_to(
                scroll_key=ft.ScrollKey(f"fila_{clave}"),
                duration=250, curve=ft.AnimationCurve.EASE_OUT)
    def _al_pausar(self, _evento) -> None:
        if self._pausa is None:
            return
        if self._pausa.is_set():
            self._pausa.clear()
            self.boton_pausa.content = ft.Text(t("gui_reanudar"))
            self.boton_pausa.icon = ft.Icons.PLAY_CIRCLE
            self.cab_pausa.value = t("gui_estado_pausado")
        else:
            self._pausa.set()
            self.boton_pausa.content = ft.Text(t("gui_pausar"))
            self.boton_pausa.icon = ft.Icons.PAUSE_CIRCLE
            self.cab_pausa.value = ""
        self.dibujar(self._estado_actual or ReporteEstado(self.dibujar).estado, forzar=True)
        self.page.update()
    def _al_detener(self, _evento) -> None:
        """Pide cancelar la subida en curso (con confirmación)."""
        if self._tarea_subida is None or self._tarea_subida.done():
            return
        def _cerrar(_e=None) -> None:
            dialogo.open = False
            self.page.update()
        def _confirmar(_e) -> None:
            dialogo.open = False
            self.boton_detener.disabled = True
            self.boton_detener.content = ft.Text(t("gui_subida_deteniendo"))
            self.page.update()
            if self._tarea_subida is not None and not self._tarea_subida.done():
                self._tarea_subida.cancel()
        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text(t("gui_detener_titulo")),
            content=ft.Text(t("gui_detener_texto")),
            actions=[
                ft.TextButton(content=ft.Text(t("gui_detener_cancelar")), on_click=_cerrar),
                ft.FilledButton(content=ft.Text(t("gui_detener_confirmar")), on_click=_confirmar),
            ],
        )
        page = self.page
        if dialogo not in page.overlay:
            page.overlay.append(dialogo)
        dialogo.open = True
        page.update()

    def _al_terminar_subida(self, tarea) -> None:
        """Cuando la tarea acaba (o se cancela), deja el botón Detener en su sitio."""
        if tarea.cancelled():
            self.resultado.value = t("gui_subida_detenida")
            self.resultado.color = ft.Colors.ORANGE
        self.boton_detener.visible = False
        self.boton_detener.disabled = False
        self.boton_detener.content = ft.Text(t("gui_subida_detener"))
        with contextlib.suppress(RuntimeError):
            self.page.update()

    async def _usar_carpeta(self, ruta) -> None:
        if ruta:
            self.carpeta.value = ruta
            self._resetear_cabecera()
            self._proponer_destino()
            self._iniciar_conteo_carpeta()
            self.page.update()

    async def al_subir(self, _evento):
        if not (self.carpeta.value or "").strip():
            self.resultado.value = t("gui_subida_sin_carpeta")
            self.resultado.color = ft.Colors.ORANGE
            self.page.update()
            return
        ajustes = self.leer_ajustes()
        try:
            solicitud = crear_solicitud(self.config, self.carpeta.value or "", ajustes)
        except ErrorDeUso as e:
            self.mostrar_error(e)
            self.page.update()
            return
        if necesita_confirmacion(ajustes) and not await self.confirmar_borrado():
            return
        if self._tarea_subida is not None and not self._tarea_subida.done():
            return
        self._tarea_subida = asyncio.create_task(self._ejecutar(solicitud))
        self._tarea_subida.add_done_callback(self._al_terminar_subida)

    def _recordar_destino_carpeta(self, solicitud) -> None:
        """Guarda el destino usado con esta carpeta (no en simulación)."""
        if self.config.get("dry_run", False):
            return
        destino_completo = clave_destino_de(
            solicitud.canal, solicitud.opciones.tema_id)
        self.config["destinos_carpeta"] = recordar_destino(
            self.config.get("destinos_carpeta"), solicitud.carpeta, destino_completo)
        _rec = {"id": solicitud.canal,
                "tema_id": str(solicitud.opciones.tema_id or "")}
        _lista = [x for x in (self.config.get("destinos_recientes") or [])
                  if str(x.get("id") or "") != solicitud.canal]
        self.config["destinos_recientes"] = [_rec, *_lista][:3]
        try:
            guardar_config(self.config)
        except OSError as exc:
            log.debug("No se pudo guardar el destino por carpeta: %s", exc)

    async def _ejecutar(self, solicitud) -> None:  # noqa: PLR0915
        _ESTADO_SUBIDA["subiendo"] = True
        self.resultado.value = ""
        self.qr_cancelado = False
        self.eventos.controls.clear()
        self._ev_errores = 0
        self.ev_contador.value = ""
        self._estado_archivo = {k: v for k, v in self._estado_archivo.items()
                                if v.get("estado") == "listo"}
        self._dirty.clear()
        self._ultimo_actual = None
        self._ultima_vel = 0.0

        self._sesion_id += 1
        self.filtro_error = False
        self.boton_reintentar.visible = False
        self._rutas_congeladas = list(self._rutas_para_subir())
        self._pausa = asyncio.Event()
        self._pausa.set()
        self.cab_pausa.value = ""
        self.boton_pausa.content = ft.Text(t("gui_pausar"))
        self.boton_pausa.icon = ft.Icons.PAUSE_CIRCLE
        self.subiendo = True
        self._bloquear_controles(True)
        self.cabecera_global.visible = True
        self._actualizar_boton_subir()
        self._pintar_tabla()
        self.page.update()
        await cerrar_todas()
        reporte = ReporteEstado(self.dibujar)
        self._reporte_actual = reporte
        manejador = ManejadorEventos(self.agregar_evento)
        log.addHandler(manejador)
        try:
            if self.usar_qr.value:
                login = PuenteQR(self.mostrar_qr, self.pedir_con_qr).login()
            else:
                login = PuenteLogin(partial(pedir_dato_login, self.page)).callbacks()
            self.bloque_progreso.visible = True
            await self.vista.scroll_to(
                scroll_key=ft.ScrollKey("bloque_progreso"), duration=250,
                curve=ft.AnimationCurve.EASE_OUT)
            resultado = await ejecutar_servicio(
                solicitud, reporte, login,
                al_evento_archivo=self._al_evento_archivo,
                pausa=self._pausa,
            )
            self._recordar_destino_carpeta(solicitud)
            if solicitud.opciones.dry_run:
                self.resultado.value = t("log_dry_finished", total=resultado.pendientes)
                self.resultado.color = COLOR_ACENTO
                self.barra_total.value = 0
                self.texto_total.value = t(
                    "progress_simulated_label", total=resultado.pendientes)
            else:
                self.resultado.value = t(
                    "log_finished", ok=resultado.subidos, total=resultado.pendientes)
                self.resultado.color = ft.Colors.GREEN
            await self.vista.scroll_to(
                scroll_key=ft.ScrollKey("resultado_subida"), duration=250,
                curve=ft.AnimationCurve.EASE_OUT)
        except asyncio.CancelledError:
            self.resultado.value = t("gui_subida_detenida")
            self.resultado.color = ft.Colors.ORANGE
            raise
        except ErrorDeUso as e:
            self.mostrar_error(e)
        except Exception as e:  # noqa: BLE001 - se informa en la ventana en vez de cerrarla
            self.resultado.value = str(e)
            self.resultado.color = ft.Colors.RED
        finally:
            self.cerrar_qr()
            log.removeHandler(manejador)
            _ESTADO_SUBIDA["subiendo"] = False
            self.subiendo = False
            self._bloquear_controles(False)
            self._pausa = None
            self.cab_pausa.value = ""
            self.cabecera_global.visible = bool(self.resultado.value)
            self._estado_archivo = {k: v for k, v in self._estado_archivo.items()
                                    if v.get("estado") in ("listo", "error")}
            for _f in self.filas_tabla:
                if self._estado_archivo.get(str(_f["ruta"]), {}).get("estado") == "listo":
                    _f["ya_subido"] = True
            self._dirty.clear()
            self._ultimo_actual = None
            self._sesion_id += 1
            self._actualizar_boton_subir()
            self._pintar_tabla()
            self.dibujar(reporte.estado, forzar=True)
            if not self.subiendo:
                with contextlib.suppress(RuntimeError):
                    self._iniciar_conteo_carpeta()


def _marcar_nav(activo: ft.Button, *inactivos: ft.Button) -> None:
    activo.bgcolor = COLOR_ACENTO
    activo.color = ft.Colors.WHITE
    for btn in inactivos:
        btn.bgcolor = _superficie_tarjeta()
        btn.color = None


def _mostrar_vista(
    objetivo: ft.Column,
    todas: tuple[ft.Column, ...],
    boton_activo: ft.Button,
    botones_nav: tuple[ft.Button, ...],
    page: ft.Page,
):
    def al_pulsar(_evento):
        for vista in todas:
            vista.visible = vista is objetivo
        _marcar_nav(boton_activo, *(b for b in botones_nav if b is not boton_activo))
        page.update()
    return al_pulsar


async def main(page: ft.Page):  # noqa: C901, PLR0915 - pendiente de dividir
    migrar_datos()
    migrar_datos()
    config = cargar_config()
    if config.get("idioma") in ("es", "en"):
        traductor.idioma = config["idioma"]
    else:
        traductor.idioma = idioma_del_sistema()
    page.title = f"Telegram Uploader v{VERSION}"
    page.theme = ft.Theme(color_scheme_seed=COLOR_ACENTO)
    page.dark_theme = ft.Theme(
        color_scheme_seed=COLOR_ACENTO,
        color_scheme=ft.ColorScheme(primary=COLOR_ACENTO, surface=COLOR_FONDO_OSCURO),
    )
    page.theme_mode = ft.ThemeMode.SYSTEM
    page.padding = 28
    page.scroll = None

    def construir() -> None:  # noqa: C901, PLR0915 - pendiente de dividir
        subida_ctrl = PantallaSubida(config, page)
        subida = subida_ctrl.vista
        subida_ctrl.iniciar_cuenta()
        def _tras_guardar_ajustes() -> None:
            nuevo = config.get("idioma")
            if nuevo in ("es", "en") and nuevo != traductor.idioma:
                reconstruir(nuevo)
                return
            subida_ctrl.refrescar_contexto()
            page.update()

        estado_cambios = {"pendiente": False, "descartar": None}
        ajustes = construir_pantalla_config(config, _tras_guardar_ajustes, estado_cambios)

        boton_subida = ft.Button(content=ft.Text(t("gui_nav_subida")), icon=ft.Icons.UPLOAD)
        boton_ajustes = ft.Button(content=ft.Text(t("gui_config_title")), icon=ft.Icons.SETTINGS)
        botones_nav = (boton_subida, boton_ajustes)

        barra_nav_fila = ft.Row([boton_subida, boton_ajustes], spacing=10)
        separador_nav = ft.Divider()

        def _aplicar_estado_navegacion() -> None:
            visible_nav = mostrar_navegacion_principal(config)
            barra_nav_fila.visible = visible_nav
            separador_nav.visible = visible_nav

        def _preguntar_descartar(al_continuar) -> None:
            if not estado_cambios.get("pendiente"):
                al_continuar()
                return
            def _cancelar(_e) -> None:
                dialogo.open = False
                page.update()
            def _descartar(_e) -> None:
                dialogo.open = False
                descartar = estado_cambios.get("descartar")
                if callable(descartar):
                    descartar()
                al_continuar()
            dialogo = ft.AlertDialog(
                modal=True,
                title=ft.Text(t("gui_cambios_sin_guardar_titulo")),
                content=ft.Text(t("gui_cambios_sin_guardar_texto")),
                actions=[
                    ft.TextButton(content=ft.Text(t("gui_btn_cancelar")), on_click=_cancelar),
                    ft.FilledButton(content=ft.Text(t("gui_cambios_descartar")), on_click=_descartar),
                ],
            )
            if dialogo not in page.overlay:
                page.overlay.append(dialogo)
            dialogo.open = True
            page.update()

        def _ir_subida(ev):
            def _continuar():
                subida_ctrl.refrescar_tras_config()
                subida_ctrl.iniciar_cuenta()
                _aplicar_estado_navegacion()
                _mostrar_vista(subida, (subida, asistente, ajustes), boton_subida, botones_nav, page)(ev)
            _preguntar_descartar(_continuar)

        def _al_guardar_asistente() -> None:
            subida_ctrl.refrescar_tras_config()
            _aplicar_estado_navegacion()

        asistente = construir_pantalla_asistente(
            config, page, _ir_subida, al_guardar_ok=_al_guardar_asistente,
            al_cambiar_idioma=reconstruir,
        )
        todas_vistas = (subida, asistente, ajustes)

        boton_subida.on_click = _ir_subida
        ir_a_config_base = _mostrar_vista(ajustes, todas_vistas, boton_ajustes, botones_nav, page)
        def ir_a_config(ev):
            _preguntar_descartar(lambda: ir_a_config_base(ev))
        boton_ajustes.on_click = ir_a_config
        subida_ctrl.establecer_accion_config(ir_a_config)

        _aplicar_estado_navegacion()
        if not mostrar_navegacion_principal(config):
            subida.visible = False
            ajustes.visible = False
            asistente.visible = True
        else:
            asistente.visible = False
            ajustes.visible = False
            subida.visible = True
            _marcar_nav(boton_subida, boton_ajustes)

        lienzo = ft.Container(
            content=ft.Column(
                [
                    barra_nav_fila,
                    separador_nav,
                    subida,
                    asistente,
                    ajustes,
                ],
                spacing=16,
                expand=True,
            ),
            width=ANCHO_CONTENIDO,
        )
        page.add(ft.Row([lienzo], alignment=ft.MainAxisAlignment.CENTER, expand=True))

    def reconstruir(nuevo: str) -> None:
        traductor.idioma = nuevo
        config["idioma"] = nuevo
        page.controls.clear()
        construir()
        page.update()

    async def _al_cerrar(_ev=None) -> None:
        await cerrar_todas()

    page.on_close = _al_cerrar
    construir()


def ejecutar() -> None:
    ft.run(main)


if __name__ == "__main__":
    ejecutar()
