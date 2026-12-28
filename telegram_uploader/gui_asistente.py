"""Asistente de primer uso y sus pasos."""
import asyncio
import webbrowser

import flet as ft

from .gui_comun import (
    ANCHO_ASISTENTE,
    ANCHO_CONTENIDO,
    COLOR_ACENTO,
    ContextoAsistente,
    DEBOUNCE_API_SEG,
    IDIOMAS,
    _campo_en_rejilla,
    _mostrar_error_asistente,
    _pintar_botones,
    _tarjeta,
    crear_formulario,
    guardar_formulario,
)
from .gui_destino import _paso_destino_widget
from .gui_login import _paso_login_widget
from .gui_modelo import (
    ElegidoDestino,
    EstadoPasoAsistente,
    PASO_BIENVENIDA,
    PASO_DESTINO,
    PASO_LISTO,
    PASO_LOGIN,
    TOTAL_PASOS_ASISTENTE,
    abreviar,
    api_hash_formato_valido,
    api_id_valido,
    avanzar_paso,
    clave_aviso_paso,
    continuar_visible,
    credenciales_api_completas,
    debe_soltar_login,
    destino_y_tema,
    elegido_desde_estado,
    paso_inicial_desarrollo,
    puede_avanzar_paso,
    retroceder_paso,
    ruta_foto_destino,
    texto_resumen_destino,
)
from .gui_sesion import _verificar_api_asistente
from .gui_tarjetas import _pintar_avatar
from .i18n import t, traductor
from .servicio import cuenta_de_cliente
from .sesion import cerrar_todas, sesion_para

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
