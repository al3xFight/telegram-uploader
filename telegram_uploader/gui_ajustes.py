"""Pantalla de ajustes."""
import asyncio
import contextlib

import flet as ft

from .config import cargar_config
from .gui_comun import (
    IDIOMAS,
    LIMITE_CAPTION_GRATIS,
    _ESTADO_SUBIDA,
    _campo_en_rejilla,
    _seccion_desplegable,
    _superficie_tarjeta,
    crear_formulario,
    guardar_formulario,
)
from .gui_cuenta_destino import _cuenta_seccion, _destino_seccion, _seccion_ajustes
from .gui_dialogos import abrir_dialogo_historial
from .gui_modelo import (
    VELOCIDAD_MAX,
    VELOCIDAD_MIN,
    acotar_velocidad,
    perfil_ritmo,
    render_plantilla,
    valores_perfil,
)
from .i18n import t, traductor
from .registro import cargar_historial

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
