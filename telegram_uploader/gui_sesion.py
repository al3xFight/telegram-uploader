"""Verificación de credenciales e inicio de sesión desde el asistente."""
import flet as ft
from telethon.errors import RPCError

from .errores import ErrorDeUso
from .gui_comun import (
    COLOR_TARJETA,
    OpcionesLoginAsistente,
    _mostrar_error_asistente,
    _validados_api_asistente,
)
from .gui_dialogos import dibujar_codigo_qr, pedir_dato_login
from .gui_modelo import PuenteLogin, PuenteQR, credenciales_api_completas
from .i18n import t
from .servicio import crear_cliente, verificar_credenciales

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
