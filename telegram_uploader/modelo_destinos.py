"""Lógica de destinos, temas y carpetas recordadas, sin Flet."""
import os
import re
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path

from .servicio import Destino


def resumen_destino(config: dict) -> str:
    """Devuelve el canal configurado limpio o una cadena vacía si aún no existe."""
    return str(config.get("canal") or "").strip()


def normalizar_texto(texto) -> str:
    """Minúsculas y sin tildes, para comparar búsquedas."""
    descompuesto = unicodedata.normalize("NFKD", str(texto or "")).casefold()
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def filtrar_destinos(destinos, texto, tipo=None) -> list:
    """Destinos cuyo título o ID contiene el texto (sin mayúsculas ni tildes).

    tipo: "canal", "grupo" o None/"todos" para no filtrar por tipo.
    """
    consulta = normalizar_texto(texto).strip()
    return [
        d for d in destinos
        if tipo in (None, "todos", d.tipo)
        and (not consulta or consulta in normalizar_texto(d.titulo) or consulta in str(d.id))
    ]


@dataclass(frozen=True)
class DestinoManual:
    """Destino escrito a mano ya reconocido."""
    tipo: str   # "id", "usuario" o "invitacion"
    valor: str  # forma normalizada que se le pasa a Telethon


_RE_ID = re.compile(r"^-?\d{5,}$")


_RE_USUARIO = re.compile(r"^@([A-Za-z][A-Za-z0-9_]{4,31})$")


_RE_ENLACE = re.compile(r"^(?:https?://)?(?:www\.)?(?:t|telegram)\.me/(.+?)/?$", re.IGNORECASE)


_RE_INVITACION = re.compile(r"^(?:\+|joinchat/)([A-Za-z0-9_-]{8,})$")


def parsear_destino_manual(texto) -> DestinoManual | None:
    """Reconoce @usuario, t.me/usuario, enlaces de invitación e IDs numéricos. None si no es válido."""
    limpio = str(texto or "").strip()
    if _RE_ID.match(limpio):
        return DestinoManual("id", limpio)
    usuario = _RE_USUARIO.match(limpio)
    if usuario:
        return DestinoManual("usuario", f"@{usuario.group(1)}")
    enlace = _RE_ENLACE.match(limpio)
    if not enlace:
        return None
    ruta = enlace.group(1)
    invitacion = _RE_INVITACION.match(ruta)
    if invitacion:
        return DestinoManual("invitacion", f"https://t.me/+{invitacion.group(1)}")
    usuario = _RE_USUARIO.match(f"@{ruta}")
    if usuario:
        return DestinoManual("usuario", f"@{usuario.group(1)}")
    return None


def ordenar_ultimo_usado(destinos, ultimo) -> list:
    """Pone primero el destino usado la última vez (por ID) y conserva el orden del resto."""
    ultimo = str(ultimo or "").strip()
    return sorted(destinos, key=lambda d: valor_canal(d) != ultimo)


def clave_reconocimiento(texto) -> str | None:
    """Clave de i18n que describe lo escrito a mano; None si el campo está vacío."""
    if not str(texto or "").strip():
        return None
    reconocido = parsear_destino_manual(texto)
    return "gui_dest_rec_invalido" if reconocido is None else f"gui_dest_rec_{reconocido.tipo}"


def abrir_manual(cargados: bool, visibles: int) -> bool:
    """True si ya se cargó la lista y no hay nada que mostrar: conviene abrir el destino manual."""
    return cargados and visibles == 0


def filtrar_por_rol(destinos, incluir_miembro: bool) -> list:
    """Solo donde se es administrador, o todos si incluir_miembro."""
    return list(destinos) if incluir_miembro else [d for d in destinos if d.admin]


def aplicar_fotos(destinos, fotos: dict) -> list:
    """Copia de la lista con las fotos nuevas ({id: ruta}); conserva las que ya tenían."""
    return [replace(d, foto=fotos.get(d.id, d.foto)) for d in destinos]


def etiquetas_destino(destino) -> list:
    """Claves de i18n con los datos extra del destino, en orden de importancia."""
    if destino.tipo in ("guardados", "manual"):
        return []
    claves = []
    if destino.foro:
        claves.append("gui_dest_et_foro")
    claves.append("gui_dest_et_publico" if destino.publico else "gui_dest_et_privado")
    if destino.creador:
        claves.append("gui_dest_et_creador")
    return claves


def tema_bloqueado(config: dict, tema_id: str) -> bool:
    """True si el tema está cerrado según temas_cerrados del config."""
    return bool((config.get("temas_cerrados") or {}).get(str(tema_id or ""), False))


def valor_canal(destino) -> str:
    """Valor que se guarda en la configuración: "me" para Mensajes guardados; si no, el ID."""
    return "me" if destino.tipo == "guardados" else str(destino.id)


def destino_guardados(titulo: str) -> Destino:
    """Opción «Mensajes guardados»: subir solo a la propia cuenta."""
    return Destino(0, titulo, "guardados", admin=True)


def destino_desde_manual(manual) -> Destino:
    """Convierte un destino escrito a mano (ya reconocido) en un elemento de la lista."""
    ident = int(manual.valor) if manual.tipo == "id" else manual.valor
    return Destino(ident, manual.valor, "manual", admin=True)


def abreviar(texto, maximo: int = 24) -> str:
    """Recorta el texto con «…» si pasa del máximo."""
    texto = str(texto or "").strip()
    return texto if len(texto) <= maximo else texto[: maximo - 1].rstrip() + "…"


def resumen_permiso(estado: str, clave: str = "") -> tuple[str, str]:
    """(nivel, clave de texto corto) del resultado de permisos, para mostrar en la fila del destino."""
    if estado == "comprobando":
        return "comprobando", "gui_dest_perm_corto_checking"
    if estado == "sin_permiso":
        return "error", "gui_dest_perm_corto_no"
    if estado == "no_comprobado":
        return "aviso", "gui_dest_perm_corto_no_comprobado"
    if clave == "gui_dest_perm_foro":
        return "aviso", "gui_dest_perm_corto_foro"
    return "ok", "gui_dest_perm_corto_ok"


def texto_resumen_destino(nombre, canal, guardados: str, vacio: str) -> str:
    """Texto del destino para «Todo listo»: nombre del chat, «Mensajes guardados» o lo escrito."""
    canal = str(canal or "").strip()
    if canal.lower() == "me":
        return guardados
    return str(nombre or "").strip() or canal or vacio


def ruta_foto_destino(canal, carpeta=None):
    """Ruta de la foto ya descargada del destino (si el canal es un ID y existe), o None."""
    valor = str(canal or "").strip()
    if not valor.lstrip("-").isdigit():
        return None
    if carpeta is None:
        from .servicio import carpeta_fotos_destinos
        carpeta = carpeta_fotos_destinos()
    ruta = Path(carpeta) / f"{abs(int(valor))}.jpg"
    return str(ruta) if ruta.is_file() else None


def nombre_canal_tras_guardar(canal_anterior, canal_nuevo, nombre_actual, nombre_elegido=None) -> str:
    """Nombre del destino que se guarda: el elegido; si no hay, el anterior solo si el canal no cambió."""
    if nombre_elegido is not None:
        return str(nombre_elegido).strip()
    if str(canal_anterior or "").strip() == str(canal_nuevo or "").strip():
        return str(nombre_actual or "").strip()
    return ""


MAX_CARPETAS_RECORDADAS = 50


def clave_carpeta(carpeta) -> str:
    """Ruta de carpeta en forma comparable (absoluta, sin barra final); vacío si no hay."""
    texto = str(carpeta or "").strip()
    return os.path.normcase(os.path.abspath(texto)) if texto else ""


def destinos_recordados(mapa, carpeta) -> list:
    """Lista de destinos guardados para esa carpeta (más reciente al final). Migra str -> list."""
    clave = clave_carpeta(carpeta)
    if not clave:
        return []
    valor = (mapa or {}).get(clave, [])
    if isinstance(valor, str):
        return [valor] if valor else []
    if isinstance(valor, (list, tuple)):
        return [str(x).strip() for x in valor if str(x or "").strip()]
    return []


def destino_recordado(mapa, carpeta) -> str:
    """Destino más reciente guardado para esa carpeta, o cadena vacía si no se conoce."""
    lista = destinos_recordados(mapa, carpeta)
    return lista[-1] if lista else ""


def recordar_destino(mapa, carpeta, canal) -> dict:
    """Copia del mapa con la lista de destinos de la carpeta (más reciente al final); conserva las más recientes."""
    clave = clave_carpeta(carpeta)
    canal = str(canal or "").strip()
    nuevo = dict(mapa or {})
    if not clave or not canal:
        return nuevo
    lista = destinos_recordados(nuevo, carpeta)
    lista = [x for x in lista if x.lower() != canal.lower()]
    lista.append(canal)
    nuevo.pop(clave, None)
    nuevo[clave] = lista
    while len(nuevo) > MAX_CARPETAS_RECORDADAS:
        nuevo.pop(next(iter(nuevo)))
    return nuevo


def proponer_destino_carpeta(recordado, actual) -> str:
    """Último destino recordado de la carpeta que difiera del configurado; si no, cadena vacía."""
    if isinstance(recordado, str):
        lista = [recordado] if recordado.strip() else []
    else:
        lista = [str(x).strip() for x in (recordado or []) if str(x or "").strip()]
    act = str(actual or "").strip().lower()
    for previo in reversed(lista):
        if previo.strip().lower() != act:
            return previo.strip()
    return ""


def opciones_tema(temas, titulo_general: str) -> list:
    """Opciones del selector: (None, General) primero y luego los temas (el tema 1 es General)."""
    return [(None, titulo_general), *[(t.id, t.titulo) for t in temas if t.id != 1]]


def tema_tras_guardar(canal_anterior, canal_nuevo, tema_actual, tema_elegido=None) -> str:
    """tema_id a guardar: el elegido; si no, el actual, salvo que el destino cambie o sea «me»."""
    nuevo = str(canal_nuevo or "").strip()
    if nuevo.lower() == "me":
        return ""
    if tema_elegido is not None:
        return str(tema_elegido).strip()
    if nuevo != str(canal_anterior or "").strip():
        return ""
    return str(tema_actual or "").strip()


def destino_y_tema(nombre, tema=None) -> str:
    """«Destino › tema» para la línea de resumen; vacío si aún no hay destino."""
    nombre = str(nombre or "").strip()
    tema = str(tema or "").strip()
    if not nombre:
        return ""
    return f"{nombre} › {tema}" if tema else nombre


def nombre_tema_tras_guardar(tema_final, tema_elegido, nombre_elegido, nombre_actual) -> str:
    """Nombre del tema a guardar: vacío si no hay tema; el elegido si se tocó el selector; si no, el actual."""
    if not str(tema_final or "").strip():
        return ""
    if tema_elegido is not None:
        return str(nombre_elegido or "").strip()
    return str(nombre_actual or "").strip()


def buscar_en_lista(destinos, valor):
    """Destino de la lista cuyo valor coincide con el escrito, o None."""
    valor = str(valor or "").strip()
    if not valor:
        return None
    return next((d for d in destinos if d.tipo != "guardados" and valor_canal(d) == valor), None)


@dataclass(frozen=True)
class ElegidoDestino:
    """Lo que la persona eligió en el paso Destino (nombre, tema y si es un foro)."""

    nombre: str | None = None
    tema_id: str | None = None
    tema_nombre: str | None = None
    es_foro: bool = False


def elegido_desde_estado(estado: dict) -> ElegidoDestino:
    """Arma el ElegidoDestino a partir del estado del asistente."""
    return ElegidoDestino(
        estado.get("destino_nombre"), estado.get("tema_id"),
        estado.get("tema_nombre"), bool(estado.get("es_foro")))


def filtrar_temas(temas: list, consulta: str) -> list:
    """Pares (id, nombre) cuyo nombre contiene la consulta, sin distinguir mayúsculas."""
    buscado = consulta.lower()
    return [(i, n) for i, n in temas if buscado in n.lower()]
