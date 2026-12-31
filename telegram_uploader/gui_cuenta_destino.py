"""Secciones de cuenta y destino de la pantalla de ajustes."""
import asyncio
import contextlib
import os
import tempfile

import flet as ft

from telethon.errors import AuthKeyUnregisteredError
from .constantes import SESSION_NAME
from .gui_comun import (
    COLOR_ACENTO,
    ContextoAsistente,
    ERRORES_RED,
    _ABRIR_CAMBIAR,
    _BOTON_CAMBIAR,
    _DESTINO_PRESELECCIONADO,
    _ESTADO_SUBIDA,
    _superficie_tarjeta,
    _tarjeta,
    _validados_api_asistente,
)
from .gui_destino import ControladorDestino
from .gui_modelo import (
    destino_y_tema,
    enmascarar_telefono,
    nombre_canal_tras_guardar,
    nombre_tema_tras_guardar,
    ruta_foto_destino,
    tema_bloqueado,
    tema_tras_guardar,
    texto_resumen_destino,
    valor_canal,
)
from .gui_tarjetas import _foto_destino_al_vuelo, _resolver_nombre_destino
from .i18n import t
from .servicio import cuenta_de_cliente, temas_de_destino
from .sesion import cerrar_todas, sesion_para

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


def _avisar_ocupado(control) -> None:
    """Muestra un aviso de «ocupado» sobre el control si tiene página."""
    page = getattr(control, "page", None)
    if page is None:
        return
    with contextlib.suppress(RuntimeError):
        barra = ft.SnackBar(content=ft.Text(t("gui_cerrar_sesion_ocupado")))
        page.overlay.append(barra)
        barra.open = True
        page.update()


def _cuenta_seccion(config: dict, estado: ft.Text, actualizar, al_cerrar_sesion=None) -> ft.Column:  # noqa: C901, PLR0915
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
        _api_id = config.get("api_id") or api_id
        if not _api_id:
            return
        try:
            cuenta = await asyncio.wait_for(
                sesion_para(int(_api_id), api_hash).con(cuenta_de_cliente), 20)
        except (TypeError, ValueError, OSError, asyncio.TimeoutError):
            cuenta = None
        if cuenta is None:
            nombre.value = t("gui_cuenta_no_disponible")
        else:
            nombre.value = str(getattr(cuenta, "nombre", "") or "") or str(_api_id)
            telefono = str(getattr(cuenta, "telefono", "") or "")
            _plan = t("gui_cuenta_premium") if getattr(cuenta, "premium", False) else t("gui_cuenta_gratis")
            if getattr(cuenta, "restricted", False):
                _plan += " · " + t("gui_cuenta_restringida")
            sub.value = ((enmascarar_telefono(telefono) + " · " if telefono else "")
                         + f"api_id {_api_id} · " + _plan)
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
            _avisar_ocupado(nombre)
            return
        with contextlib.suppress(RuntimeError):
            await cerrar_todas()
        _borrar_sesion_local(api_id)
        dialogo.open = False
        boton.disabled = True
        estado.value = t("gui_cerrar_sesion_hecho")
        estado.color = ft.Colors.GREEN
        actualizar()
        if callable(al_cerrar_sesion):
            al_cerrar_sesion()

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
            _avisar_ocupado(nombre)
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


def _manejar_error_temas(exc: Exception, al_cerrar_sesion) -> None:
    """Si la sesión ya no vale, redirige al asistente."""
    if isinstance(exc, AuthKeyUnregisteredError) and callable(al_cerrar_sesion):
        al_cerrar_sesion()


def _destino_seccion(config: dict, campos: dict, idioma, estado: ft.Text, actualizar, marcar_cambios, pendiente: dict, al_cerrar_sesion=None) -> ft.Control:  # noqa: C901, E501, PLR0913, PLR0915, PLR0917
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
            except ERRORES_RED as exc:
                _manejar_error_temas(exc, al_cerrar_sesion)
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
            with contextlib.suppress(RuntimeError):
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
