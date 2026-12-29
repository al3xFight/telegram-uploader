"""Diálogos de historial, datos de inicio de sesión y código QR."""
import asyncio

import flet as ft

from .errores import ErrorDeUso
from .gui_modelo import matriz_qr
from .i18n import t
from .registro import enlace_historial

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


def avisar_migracion(page, fallidos: list) -> None:
    """Muestra el aviso de migración en la ventana; el ejecutable no tiene consola."""
    if not fallidos:
        return
    dialogo = ft.AlertDialog(content=ft.Text(t("log_migracion_fallo", n=len(fallidos))))
    page.overlay.append(dialogo)
    dialogo.open = True
