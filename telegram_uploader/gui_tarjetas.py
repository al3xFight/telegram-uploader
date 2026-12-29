"""Avatares, insignias y tarjetas de destino."""
import contextlib
from pathlib import Path

import flet as ft
from telethon.errors import RPCError

from .errores import ErrorDeUso
from .gui_comun import COLOR_ACENTO, _superficie_tarjeta
from .gui_modelo import etiquetas_destino, ruta_foto_destino, valor_canal
from .i18n import t
from .servicio import carpeta_fotos_destinos, temas_de_destino
from .sesion import sesion_para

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
