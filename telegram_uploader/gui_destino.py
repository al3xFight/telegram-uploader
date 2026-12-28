"""Selector de destino: lista, filtros, temas de foro y destino manual."""
import asyncio
import contextlib
import sqlite3

import flet as ft
from telethon.errors import RPCError

from .cache_destinos import cargar_destinos_cache, guardar_destinos_cache
from .errores import ErrorDeUso
from .gui_comun import (
    COLOR_ACENTO,
    ContextoAsistente,
    ERRORES_RED,
    _campo_en_rejilla,
    _mostrar_error_asistente,
    _seccion_desplegable,
    _tarjeta,
    _validados_api_asistente,
)
from .gui_modelo import (
    abrir_manual,
    aplicar_fotos,
    buscar_en_lista,
    clave_reconocimiento,
    destino_desde_manual,
    destino_guardados,
    destino_y_tema,
    filtrar_destinos,
    filtrar_por_rol,
    filtrar_temas,
    opciones_tema,
    ordenar_ultimo_usado,
    parsear_destino_manual,
    resumen_permiso,
    tema_bloqueado,
    valor_canal,
)
from .gui_tarjetas import COLORES_PERMISO, _insignia_permiso, _tarjeta_destino
from .i18n import t
from .servicio import (
    carpeta_fotos_destinos,
    completar_destino_manual,
    crear_tema,
    listar_destinos,
    temas_de_destino,
    verificar_destino,
)
from .sesion import sesion_para

ETIQUETAS_TIPO_DESTINO = (
    ("todos", "gui_dest_tab_todos"), ("canal", "gui_dest_tab_canales"), ("grupo", "gui_dest_tab_grupos"),
)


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

        def _elegir(tid: str, nombre: str) -> None:
            dialogo.open = False
            self._al_elegir_tema(tid, nombre)
            with contextlib.suppress(RuntimeError):
                self._repintar()
            page.update()

        def _cerrar() -> None:
            dialogo.open = False
            page.update()

        buscador.on_change = lambda e: self._pintar_temas(e.control.value or "", lista, contador, _elegir)
        bloque_crear = self._bloque_crear_tema(_cerrar)
        dialogo = ft.AlertDialog(
            modal=True, title=ft.Text(t("gui_dest_elegir_tema")),
            content=ft.Container(
                content=ft.Column([buscador, contador, lista, bloque_crear], spacing=8, tight=True),
                width=520, height=520),
            actions=[ft.TextButton(content=ft.Text(t("gui_btn_cancelar")), on_click=lambda _e: _cerrar())],
        )
        self._pintar_temas("", lista, contador, _elegir)
        if dialogo not in page.overlay:
            page.overlay.append(dialogo)
        dialogo.open = True
        page.update()

    def _pintar_temas(self, consulta: str, lista, contador, al_elegir) -> None:
        visibles = filtrar_temas(self._temas_actuales, consulta)
        activo = str(self.ctx.estado_paso.get("tema_id") or "")
        lista.controls = [
            ft.TextButton(
                content=ft.Row([ft.Text(n + ("  \u2713" if activo == i else ""), size=14)],
                               alignment=ft.MainAxisAlignment.START),
                style=ft.ButtonStyle(color=ft.Colors.ON_SURFACE),
                on_click=lambda _e, _i=i, _n=n: al_elegir(_i, _n))
            for i, n in visibles
        ]
        contador.value = t("gui_dest_temas_contador", n=len(visibles), t=len(self._temas_actuales))
        self.ctx.page.update()

    def _bloque_crear_tema(self, cerrar):
        """Interruptor «Nuevo tema» y su formulario, dentro del diálogo de temas."""
        interruptor = ft.Switch(label=t("gui_dest_nuevo_tema"), value=False)
        campo = ft.TextField(hint_text=t("gui_dest_nuevo_tema"), dense=True, expand=True)
        boton = ft.FilledButton(content=ft.Text(t("gui_dest_crear_tema")), disabled=True)
        ayuda = ft.Text(t("gui_dest_crear_tema_ayuda"), size=12,
                        color=ft.Colors.with_opacity(0.6, ft.Colors.ON_SURFACE))
        error = ft.Text("", size=12, color=ft.Colors.RED, visible=False)
        fila = ft.Column([ft.Row([campo, boton], spacing=8), ayuda, error], spacing=6, visible=False)

        def _al_cambiar_interruptor(e) -> None:
            fila.visible = bool(e.control.value)
            self.ctx.page.update()

        interruptor.on_change = _al_cambiar_interruptor
        campo.on_change = lambda e: setattr(boton, "disabled", not bool((e.control.value or "").strip()))
        boton.on_click = lambda _e: asyncio.create_task(self._crear_tema_desde_dialogo(campo, error, cerrar))
        return ft.Container(
            content=ft.Column([interruptor, fila], spacing=6, tight=True),
            visible=self._permite_crear)

    async def _crear_tema_desde_dialogo(self, campo, error, cerrar) -> None:
        nombre = str(campo.value or "").strip()
        if not nombre:
            return
        error.visible = False
        valor = str(self.ctx.campos["canal"].value or "").strip()
        try:
            validados = _validados_api_asistente(self.ctx.config, self.ctx.campos)
            nuevo_id = await asyncio.wait_for(
                self._con_sesion(validados, lambda c: crear_tema(c, valor, nombre)), 20)
        except ERRORES_RED as exc:
            error.value = t(exc.clave, **exc.datos)
            error.visible = True
            self.ctx.page.update()
            return
        except asyncio.TimeoutError:
            error.value = t("err_crear_tema", error="timeout")
            error.visible = True
            self.ctx.page.update()
            return
        if nuevo_id:
            self.ctx.estado_paso["tema_objetivo"] = str(nuevo_id)
            cerrar()
            # Defecto conocido (falta await); se corrige aparte, con su propia prueba.
            self._cargar_temas(valor, self.tema_ticket)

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
