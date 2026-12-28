"""Lógica de la tabla de archivos: tamaños, filtros, orden y velocidad, sin Flet."""
from pathlib import Path

from .constantes import TIPOS_ARCHIVO
from .medios import tipo_de_archivo

BASE_TAMANO = 1024


UMBRAL_DECIMAL = 10


def formatear_tamano(n, idioma: str = "es") -> str:
    """Tamaño legible (por ejemplo «3,1 GB»), con coma decimal en español."""
    valor = float(max(0, n))
    unidades = ("B", "KB", "MB", "GB", "TB")
    i = 0
    while valor >= BASE_TAMANO and i < len(unidades) - 1:
        valor /= BASE_TAMANO
        i += 1
    texto = f"{valor:.0f}" if i == 0 or valor >= UMBRAL_DECIMAL else f"{valor:.1f}"
    if idioma == "es":
        texto = texto.replace(".", ",")
    return f"{texto} {unidades[i]}"


def _tamano_o_cero(ruta) -> int:
    try:
        return Path(ruta).stat().st_size
    except OSError:
        return 0


def tamano_total(rutas) -> int:
    """Suma el tamaño de los archivos; los que ya no existen cuentan como 0."""
    return sum(_tamano_o_cero(r) for r in rutas)


def resumen_carpeta(encontrados: int, pendientes: int, tamano: int, idioma: str = "es"):
    """(clave de i18n, datos) del resumen que se muestra al elegir la carpeta."""
    if pendientes == 0:
        return "gui_subida_resumen_nada", {"n": encontrados}
    return "gui_subida_resumen", {
        "n": encontrados,
        "p": pendientes,
        "tam": formatear_tamano(tamano, idioma),
    }


def estado_boton_subir(tiene_carpeta: bool, pendientes, simulacion: bool = False):
    """(clave de i18n, cantidad, habilitado) del botón de subir."""
    if not tiene_carpeta:
        return "gui_subida_elige_carpeta", 0, False
    if pendientes is None:
        return "gui_subida_contando", 0, False
    if pendientes <= 0:
        return "gui_subida_nada", 0, False
    return ("gui_subida_n_sim" if simulacion else "gui_subida_n"), pendientes, True


def abreviar_ruta(ruta, maximo: int = 60) -> str:
    """Recorta una ruta larga con «…» en el medio, conservando el inicio y el final."""
    ruta = str(ruta or "").strip()
    if len(ruta) <= maximo:
        return ruta
    resto = maximo - 1
    inicio = resto // 3
    return ruta[:inicio] + "…" + ruta[len(ruta) - (resto - inicio):]


MIN_SEGUNDOS_VELOCIDAD = 1.0


def velocidad_tarea(tarea, ahora: float):
    """Bytes por segundo del archivo, o None si aún no hay datos suficientes."""
    transcurrido = ahora - tarea.inicio
    if transcurrido < MIN_SEGUNDOS_VELOCIDAD or tarea.hechos <= 0:
        return None
    return tarea.hechos / transcurrido


def restante_tarea(tarea, ahora: float):
    """Segundos que faltan para terminar el archivo, o None si no se puede estimar."""
    velocidad = velocidad_tarea(tarea, ahora)
    if not velocidad:
        return None
    return max(0.0, (tarea.total - tarea.hechos) / velocidad)


def formatear_duracion(segundos) -> str:
    """Duración como m:ss, o h:mm:ss si pasa de una hora."""
    total = max(0, int(segundos))
    horas, resto = divmod(total, 3600)
    minutos, seg = divmod(resto, 60)
    return f"{horas}:{minutos:02d}:{seg:02d}" if horas else f"{minutos}:{seg:02d}"


def formatear_velocidad(bytes_por_segundo, idioma: str = "es") -> str:
    """Velocidad legible, por ejemplo «5,0 MB/s»."""
    valor = float(max(0, bytes_por_segundo))
    unidades = ("B", "KB", "MB", "GB")
    i = 0
    while valor >= BASE_TAMANO and i < len(unidades) - 1:
        valor /= BASE_TAMANO
        i += 1
    texto = f"{valor:.1f}" if i else f"{valor:.0f}"
    if idioma == "es":
        texto = texto.replace(".", ",")
    return f"{texto} {unidades[i]}/s"


TIPOS_FILTRO = (*TIPOS_ARCHIVO, "otro")


TIPOS_POR_DEFECTO = frozenset(TIPOS_ARCHIVO)


def resumen_por_tipo(rutas) -> dict:
    """{tipo: (cantidad, bytes)} para todos los tipos del filtro; un archivo ilegible cuenta 0 bytes."""
    resumen = {tipo: [0, 0] for tipo in TIPOS_FILTRO}
    for ruta in rutas:
        try:
            tam = ruta.stat().st_size
        except OSError:
            tam = 0
        fila = resumen[tipo_de_archivo(ruta)]
        fila[0] += 1
        fila[1] += tam
    return {tipo: (n, tam) for tipo, (n, tam) in resumen.items()}


def filtrar_por_tipos(rutas, tipos) -> list:
    """Rutas cuyo tipo está en `tipos`; None no filtra."""
    if tipos is None:
        return list(rutas)
    return [ruta for ruta in rutas if tipo_de_archivo(ruta) in tipos]


def etiqueta_filtro_archivos(solo_videos: bool) -> str:
    """Devuelve la clave de i18n correspondiente al filtro real de archivos."""
    return "gui_filtro_solo_videos" if solo_videos else "gui_filtro_todos"


def etiqueta_tipo(nombre: str, cantidad: int, tamano: int, idioma: str = "es") -> str:
    """Texto de un chip: «Videos · 12 · 1,2 GB»; sin archivos, solo «Videos · 0»."""
    if not cantidad:
        return f"{nombre} · 0"
    return f"{nombre} · {cantidad} · {formatear_tamano(tamano, idioma)}"


def carpeta_de_seleccion(rutas) -> str:
    """Carpeta del primer archivo elegido en el explorador; vacío si no hay ninguno."""
    for ruta in rutas or []:
        if ruta:
            return str(Path(ruta).parent)
    return ""


VELOCIDAD_MIN = 1


VELOCIDAD_MAX = 8


def acotar_velocidad(valor) -> int:
    """Velocidad de subida entre 1 y 8; un valor inválido vale el máximo recomendado (8)."""
    try:
        numero = round(float(valor))
    except (TypeError, ValueError):
        return VELOCIDAD_MAX
    return max(VELOCIDAD_MIN, min(VELOCIDAD_MAX, numero))


def formatear_fecha(timestamp, idioma: str = "es") -> str:
    """Fecha corta legible (por ejemplo «12 jul 2025») a partir de un timestamp."""
    import datetime as _dt
    try:
        momento = _dt.datetime.fromtimestamp(float(timestamp))
    except (TypeError, ValueError, OSError):
        return ""
    meses = (
        ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
        if idioma != "en" else
        ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    )
    return f"{momento.day:02d} {meses[momento.month - 1]} {momento.year}"


def etiqueta_tipo_corta(tipo: str) -> str:
    """Nombre corto del tipo para la columna «Tipo» de la tabla."""
    return {
        "video": "Video",
        "foto": "Foto",
        "audio": "Audio",
        "documento": "Documento",
        "otro": "Otro",
    }.get(str(tipo or "").lower(), "Otro")


def filtrar_filas(filas, tipos) -> list:
    """Filas cuyo tipo está en `tipos`; si `tipos` es None, todas."""
    if tipos is None:
        return list(filas)
    return [fila for fila in filas if fila.get("tipo") in tipos]


def ordenar_filas(filas, criterio: str = "fecha", descendente: bool = False) -> list:
    """Ordena filas ya construidas usando sus campos (sin tocar disco)."""
    from .medios import _ORDEN_TIPO, clave_natural

    criterio = str(criterio or "fecha").lower()
    if criterio == "nombre":
        clave = lambda f: clave_natural(f.get("nombre", ""))  # noqa: E731
    elif criterio == "tamano":
        clave = lambda f: f.get("tamano", 0)  # noqa: E731
    elif criterio == "tipo":
        clave = lambda f: (  # noqa: E731
            _ORDEN_TIPO.get(f.get("tipo"), 4), clave_natural(f.get("nombre", "")))
    else:
        clave = lambda f: f.get("fecha", 0)  # noqa: E731
    return sorted(filas, key=clave, reverse=bool(descendente))


PERFILES_RITMO = {
    "seguro": (1, 6.0, 12.0),
    "normal": (3, 3.0, 6.0),
    "rapido": (5, 1.0, 3.0),
}


TOLERANCIA_PAUSA = 0.01


def valores_perfil(nombre: str):
    """Tupla (chunks_paralelos, pausa_min, pausa_max) del perfil, o None si no existe."""
    return PERFILES_RITMO.get(str(nombre or "").strip().lower())


def perfil_ritmo(chunks, pausa_min, pausa_max) -> str:
    """Nombre del perfil que coincide con los valores, o cadena vacía si es personalizado."""
    try:
        ch = int(chunks)
        pmin = float(pausa_min)
        pmax = float(pausa_max)
    except (TypeError, ValueError):
        return ""
    for nombre, (c_, a_, b_) in PERFILES_RITMO.items():
        if ch == c_ and abs(pmin - a_) < TOLERANCIA_PAUSA and abs(pmax - b_) < TOLERANCIA_PAUSA:
            return nombre
    return ""
