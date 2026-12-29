"""Interfaz gráfica de escritorio con Flet.

Los módulos gui* (menos gui_modelo) son los únicos que importan Flet. La lógica que no necesita pantalla vive en
gui_modelo.py, que sí se prueba con pytest. Requiere: pip install -r requirements-gui.txt
"""
import flet as ft

from .config import cargar_config, migrar_y_avisar
from .constantes import VERSION
from .gui_ajustes import construir_pantalla_config
from .gui_asistente import construir_pantalla_asistente
from .gui_comun import ANCHO_CONTENIDO, COLOR_ACENTO, COLOR_FONDO_OSCURO, _superficie_tarjeta
from .gui_dialogos import avisar_migracion
from .gui_modelo import idioma_del_sistema, mostrar_navegacion_principal
from .gui_subida import PantallaSubida
from .i18n import t, traductor
from .sesion import cerrar_todas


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


def _preguntar_descartar(page: ft.Page, estado_cambios: dict, al_continuar) -> None:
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


async def main(page: ft.Page):  # noqa: C901, PLR0915 - pendiente de dividir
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
    avisar_migracion(page, migrar_y_avisar())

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

        def _al_cerrar_sesion() -> None:
            _aplicar_estado_navegacion()
            subida.visible = False
            ajustes.visible = False
            asistente.visible = True
            page.update()

        estado_cambios = {"pendiente": False, "descartar": None}
        ajustes = construir_pantalla_config(config, _tras_guardar_ajustes, estado_cambios, _al_cerrar_sesion)

        boton_subida = ft.Button(content=ft.Text(t("gui_nav_subida")), icon=ft.Icons.UPLOAD)
        boton_ajustes = ft.Button(content=ft.Text(t("gui_config_title")), icon=ft.Icons.SETTINGS)
        botones_nav = (boton_subida, boton_ajustes)

        barra_nav_fila = ft.Row([boton_subida, boton_ajustes], spacing=10)
        separador_nav = ft.Divider()

        def _aplicar_estado_navegacion() -> None:
            visible_nav = mostrar_navegacion_principal(config)
            barra_nav_fila.visible = visible_nav
            separador_nav.visible = visible_nav

        def _ir_subida(ev):
            def _continuar():
                subida_ctrl.refrescar_tras_config()
                subida_ctrl.iniciar_cuenta()
                _aplicar_estado_navegacion()
                _mostrar_vista(subida, (subida, asistente, ajustes), boton_subida, botones_nav, page)(ev)
            _preguntar_descartar(page, estado_cambios, _continuar)

        def _al_guardar_asistente() -> None:
            subida_ctrl.refrescar_tras_config()
            _aplicar_estado_navegacion()
            page.controls.clear()
            construir()
            page.update()

        asistente = construir_pantalla_asistente(
            config, page, _ir_subida, al_guardar_ok=_al_guardar_asistente,
            al_cambiar_idioma=reconstruir,
        )
        todas_vistas = (subida, asistente, ajustes)

        boton_subida.on_click = _ir_subida
        ir_a_config_base = _mostrar_vista(ajustes, todas_vistas, boton_ajustes, botones_nav, page)
        def ir_a_config(ev):
            _preguntar_descartar(page, estado_cambios, lambda: ir_a_config_base(ev))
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
