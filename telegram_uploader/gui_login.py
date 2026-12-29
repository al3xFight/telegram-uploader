"""Paso de inicio de sesión del asistente: teléfono, código, 2FA y QR."""
import asyncio

import flet as ft
from telethon.errors import RPCError

from .consola import log
from .errores import ErrorDeUso
from .gui_comun import (
    COLOR_ACENTO,
    ContextoAsistente,
    _mostrar_error_asistente,
    _pintar_boton,
    _superficie_tarjeta,
    _validados_api_asistente,
)
from .gui_dialogos import dibujar_codigo_qr
from .gui_modelo import (
    PAISES_TELEFONO,
    PuenteLogin,
    PuenteQR,
    buscar_pais_por_prefijo,
    clave_envio_codigo,
    clave_opcion_pais,
    codigo_completo,
    detectar_prefijo_telefono,
    formatear_espera,
    limpiar_codigo,
    longitud_telefono_valida,
    nombre_pais,
    obtener_prefijo_por_defecto,
    ruta_bandera,
    validar_telefono_asistente,
)
from .i18n import t, traductor
from .servicio import (
    crear_cliente,
    firmar_con_contrasena,
    pedir_codigo,
    pista_contrasena,
    sesion_es_de,
    verificar_codigo,
)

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
