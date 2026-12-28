"""Lógica de la interfaz gráfica que no necesita pantalla.

No importa Flet: así se prueba con pytest y en la integración continua.
Solo `gui.py` dibuja la ventana.
"""
import locale
import logging
import math
import os
import re
import time
import unicodedata
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path
from typing import Callable

from .config import config_incompleta
from .constantes import TIPOS_ARCHIVO
from .errores import ErrorDeUso
from .medios import tipo_de_archivo
from .progreso import ReporteProgreso
from .servicio import CallbacksLogin, Destino, LoginQR, Solicitud, resolver_ajustes, validar_carpeta


@dataclass
class TareaArchivo:
    """Avance de un archivo que se está subiendo."""

    nombre: str
    total: int
    hechos: int = 0
    inicio: float = field(default_factory=time.monotonic)

    @property
    def porcentaje(self) -> float:
        if self.total <= 0:
            return 0.0
        return self.hechos * 100 / self.total


@dataclass
class EstadoProgreso:
    """Lo que la pantalla necesita para dibujar el avance."""

    total_archivos: int = 0
    completados: int = 0
    archivos: dict = field(default_factory=dict)  # id de tarea -> TareaArchivo

def fraccion_total(estado: EstadoProgreso) -> float:
    """Avance global entre 0 y 1, para la barra de progreso total."""
    if estado.total_archivos <= 0:
        return 0.0
    return min(1.0, estado.completados / estado.total_archivos)


class ReporteEstado(ReporteProgreso):
    """Guarda el avance en datos simples y avisa a la pantalla cada vez que cambia."""

    def __init__(self, al_cambiar: Callable):
        self.estado = EstadoProgreso()
        self._al_cambiar = al_cambiar
        self._siguiente_id = 0

    def _avisar(self) -> None:
        self._al_cambiar(self.estado)

    def iniciar_total(self, total, completados=0):
        self.estado.total_archivos = total
        self.estado.completados = completados
        self._avisar()

    def iniciar_archivo(self, nombre, total_bytes):
        self._siguiente_id += 1
        self.estado.archivos[self._siguiente_id] = TareaArchivo(nombre, total_bytes)
        self._avisar()
        return self._siguiente_id

    def actualizar_archivo(self, id_tarea, bytes_hechos):
        self.estado.archivos[id_tarea].hechos = bytes_hechos
        self._avisar()

    def terminar_archivo(self, id_tarea):
        self.estado.archivos.pop(id_tarea, None)
        self._avisar()

    def avanzar_total(self):
        self.estado.completados += 1
        self._avisar()

class PuenteLogin:
    """Conecta los datos que pide Telethon al iniciar sesión con los diálogos de la pantalla.

    `pedir` es una función asíncrona que recibe la clave del dato ("telefono", "codigo"
    o "contrasena") y devuelve lo que escribió la persona. El puente no guarda ni
    registra esos valores: solo los entrega a Telethon (riesgo R11).
    """

    def __init__(self, pedir: Callable):
        self._pedir = pedir

    def callbacks(self) -> CallbacksLogin:
        return CallbacksLogin(
            telefono=partial(self._pedir, "telefono"),
            codigo=partial(self._pedir, "codigo"),
            contrasena=partial(self._pedir, "contrasena"),
        )

class PuenteQR:
    """Como PuenteLogin, pero para iniciar sesión con un QR.

    `mostrar` dibuja el QR en la pantalla (recibe su URL) y `pedir` pide la contraseña
    de dos pasos si hace falta. No guarda esos valores (riesgo R11).
    """

    def __init__(self, mostrar: Callable, pedir: Callable):
        self._mostrar = mostrar
        self._pedir = pedir

    def login(self) -> LoginQR:
        return LoginQR(mostrar_qr=self._mostrar,
                       contrasena=partial(self._pedir, "contrasena"))

def _texto_obligatorio(campos: dict, campo: str) -> str:
    valor = str(campos.get(campo, "")).strip()
    if not valor:
        raise ErrorDeUso("err_required", campo=campo)
    return valor


def _entero(campos: dict, campo: str, clave_error: str = "err_invalid_number") -> int:
    try:
        return int(str(campos.get(campo, "")).strip())
    except ValueError:
        raise ErrorDeUso(clave_error, campo=campo) from None


def _decimal(campos: dict, campo: str) -> float:
    try:
        valor = float(str(campos.get(campo, "")).strip())
    except ValueError:
        raise ErrorDeUso("err_invalid_number", campo=campo) from None
    if not math.isfinite(valor):  # rechaza "nan" e "inf"
        raise ErrorDeUso("err_invalid_number", campo=campo)
    return valor


def validar_formulario(campos: dict) -> dict:
    """Convierte y valida lo escrito en el formulario de configuración.

    Devuelve los valores con su tipo; lanza ErrorDeUso (con el nombre del campo en
    `datos["campo"]`) si algo es inválido. El api_hash nunca aparece en un error.
    """
    api_id = _entero(campos, "api_id", "err_api_id_numeric")
    api_hash = _texto_obligatorio(campos, "api_hash")
    canal = _texto_obligatorio(campos, "canal")
    chunks = _entero(campos, "chunks_paralelos")
    if chunks < 1:
        raise ErrorDeUso("err_chunks_min1", campo="chunks_paralelos")

    pausas = {nombre: _decimal(campos, nombre) for nombre in ("pausa_min", "pausa_max")}
    for nombre, valor in pausas.items():
        if valor < 0:
            raise ErrorDeUso("err_pausas_negative", campo=nombre)

    return {"api_id": api_id, "api_hash": api_hash, "canal": canal,
            "chunks_paralelos": chunks, **pausas}

class ManejadorEventos(logging.Handler):
    """Entrega cada mensaje del registro (nivel y texto ya formateado) a la pantalla."""

    def __init__(self, al_mensaje: Callable):
        super().__init__()
        self._al_mensaje = al_mensaje

    def emit(self, record: logging.LogRecord) -> None:
        tipo = getattr(record, "tipo", None)
        try:
            self._al_mensaje(record.levelname, record.getMessage(), tipo)
        except TypeError:
            self._al_mensaje(record.levelname, record.getMessage())

@dataclass(frozen=True)
class AjustesVentana:
    """Lo que se elige en la pantalla de subida. Cumple lo que pide `resolver_ajustes`."""

    solo_videos: bool = True
    tipos: frozenset | None = None  # si se indica, tiene prioridad sobre solo_videos
    borrar_local: bool = False
    dry_run: bool = False
    paralelo: int = 1
    chunks_paralelos: int | None = None  # None: usar la configuración guardada
    pausa_min: float | None = None
    pausa_max: float | None = None
    orden: str = "fecha"
    descendente: bool = False
    limite: int | None = None
    archivos: tuple | None = None
    tema_id: int | None = None


def necesita_confirmacion(ajustes: AjustesVentana) -> bool:
    """Borrar archivos de verdad exige confirmación explícita; en simulación no."""
    return ajustes.borrar_local and not ajustes.dry_run


def crear_solicitud(config: dict, carpeta: str, ajustes: AjustesVentana) -> Solicitud:
    """Arma la solicitud de subida con las mismas validaciones que la consola."""
    if config_incompleta(config):
        raise ErrorDeUso("gui_err_config_incompleta")
    if not str(carpeta).strip():
        raise ErrorDeUso("gui_err_sin_carpeta")
    ruta = validar_carpeta(str(carpeta).strip())
    api_id, api_hash, canal, opciones = resolver_ajustes(ajustes, config)
    return Solicitud(
        api_id, api_hash, canal, ruta, ajustes.solo_videos, opciones, ajustes.tipos,
        ajustes.orden, ajustes.descendente, ajustes.limite, ajustes.archivos,
    )

def matriz_qr(url: str) -> list[list[bool]]:
    """Convierte una URL en la matriz del QR (True = cuadro oscuro), con borde claro.

    Se importa `qrcode` aquí para que el resto del módulo funcione sin esa biblioteca.
    No genera imágenes, así que no necesita Pillow.
    """
    import qrcode

    codigo = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    codigo.add_data(url)
    codigo.make(fit=True)
    return codigo.get_matrix()


def resumen_destino(config: dict) -> str:
    """Devuelve el canal configurado limpio o una cadena vacía si aún no existe."""
    return str(config.get("canal") or "").strip()


def estado_configuracion_ok(config: dict) -> bool:
    """Indica si los datos básicos de configuración están completos."""
    return not config_incompleta(config)



TOTAL_PASOS_ASISTENTE = 5


def avanzar_paso(paso_actual: int) -> int:
    """Avanza un paso dentro del asistente sin superar el total."""
    return min(TOTAL_PASOS_ASISTENTE, max(1, paso_actual + 1))


def retroceder_paso(paso_actual: int) -> int:
    """Retrocede un paso dentro del asistente sin bajar de 1."""
    return max(1, min(TOTAL_PASOS_ASISTENTE, paso_actual - 1))


def fraccion_paso(paso_actual: int) -> float:
    """Devuelve el avance relativo del asistente entre 0.0 y 1.0."""
    paso_acotado = max(1, min(TOTAL_PASOS_ASISTENTE, paso_actual))
    return paso_acotado / TOTAL_PASOS_ASISTENTE


def mostrar_navegacion_principal(config: dict) -> bool:
    """Indica si debe mostrarse la navegación principal o solo el asistente inicial.

    El atajo de desarrollo (TU_PASO válido) fuerza el asistente aunque la configuración esté completa.
    """
    return not config_incompleta(config) and not atajo_desarrollo_activo()



PASO_BIENVENIDA = 1
PASO_API = 2
PASO_LOGIN = 3
PASO_DESTINO = 4
PASO_LISTO = 5


_PAISES_FIJOS: tuple[tuple[str, str, str], ...] = (
    ("Venezuela", "VE", "+58"),
    ("Colombia", "CO", "+57"),
    ("México", "MX", "+52"),
    ("Argentina", "AR", "+54"),
    ("Chile", "CL", "+56"),
    ("Perú", "PE", "+51"),
    ("Ecuador", "EC", "+593"),
    ("Bolivia", "BO", "+591"),
    ("Paraguay", "PY", "+595"),
    ("Uruguay", "UY", "+598"),
    ("Brasil", "BR", "+55"),
    ("Panamá", "PA", "+507"),
    ("Costa Rica", "CR", "+506"),
    ("Guatemala", "GT", "+502"),
    ("Honduras", "HN", "+504"),
    ("El Salvador", "SV", "+503"),
    ("Nicaragua", "NI", "+505"),
    ("Cuba", "CU", "+53"),
    ("Estados Unidos", "US", "+1"),
    ("Canadá", "CA", "+1"),
    ("Puerto Rico", "PR", "+1"),
    ("República Dominicana", "DO", "+1"),
    ("España", "ES", "+34"),
    ("Portugal", "PT", "+351"),
    ("Francia", "FR", "+33"),
    ("Italia", "IT", "+39"),
    ("Alemania", "DE", "+49"),
    ("Reino Unido", "GB", "+44"),
    ("Países Bajos", "NL", "+31"),
    ("Suiza", "CH", "+41"),
    ("Irlanda", "IE", "+353"),
    ("Rusia", "RU", "+7"),
    ("Ucrania", "UA", "+380"),
    ("Turquía", "TR", "+90"),
    ("India", "IN", "+91"),
    ("China", "CN", "+86"),
    ("Japón", "JP", "+81"),
    ("Corea del Sur", "KR", "+82"),
    ("Australia", "AU", "+61"),
    ("Marruecos", "MA", "+212"),
    ("Egipto", "EG", "+20"),
    ("Sudáfrica", "ZA", "+27"),
    ("Israel", "IL", "+972"),
    ("Emiratos Árabes Unidos", "AE", "+971"),
    ("Filipinas", "PH", "+63"),
)


LARGO_CODIGO_ISO2 = 2


def _bandera_iso(iso2: str) -> str:
    codigo = (iso2 or "").strip().upper()
    if len(codigo) != LARGO_CODIGO_ISO2 or not codigo.isalpha():
        return ""
    return chr(127397 + ord(codigo[0])) + chr(127397 + ord(codigo[1]))


_NOMBRES_EN = {
    "VE": "Venezuela", "CO": "Colombia", "MX": "Mexico", "AR": "Argentina",
    "CL": "Chile", "PE": "Peru", "EC": "Ecuador", "BO": "Bolivia",
    "PY": "Paraguay", "UY": "Uruguay", "BR": "Brazil", "PA": "Panama",
    "CR": "Costa Rica", "GT": "Guatemala", "HN": "Honduras", "SV": "El Salvador",
    "NI": "Nicaragua", "CU": "Cuba", "US": "United States", "CA": "Canada",
    "PR": "Puerto Rico", "DO": "Dominican Republic", "ES": "Spain", "PT": "Portugal",
    "FR": "France", "IT": "Italy", "DE": "Germany", "GB": "United Kingdom",
    "NL": "Netherlands", "CH": "Switzerland", "IE": "Ireland", "RU": "Russia",
    "UA": "Ukraine", "TR": "Turkey", "IN": "India", "CN": "China", "JP": "Japan",
    "KR": "South Korea", "AU": "Australia", "MA": "Morocco", "EG": "Egypt",
    "ZA": "South Africa", "IL": "Israel", "AE": "United Arab Emirates",
    "PH": "Philippines",
}


def nombre_pais(iso2: str, idioma: str = "es") -> str:
    """Nombre corto del país en el idioma indicado (\"es\" o \"en\")."""
    if idioma == "en":
        return _NOMBRES_EN.get(iso2, iso2)
    for nombre, iso, _pref in _PAISES_FIJOS:
        if iso == iso2:
            return nombre
    return iso2


def obtener_paises_telegram(idioma: str = "es") -> tuple[tuple[str, str, str], ...]:
    """Lista fija de países (etiqueta con bandera, región ISO, prefijo), sin dependencias extra."""
    return tuple(
        (f"{_bandera_iso(iso)} {nombre_pais(iso, idioma)}".strip(), iso, pref)
        for _nombre, iso, pref in _PAISES_FIJOS
    )


DIRECTORIO_BANDERAS = Path(__file__).resolve().parent / "assets" / "banderas"


def ruta_bandera(iso2: str) -> Path | None:
    """Ruta del SVG de la bandera de una región ISO, o None si no existe."""
    codigo = (iso2 or "").strip().lower()
    if not codigo:
        return None
    ruta = DIRECTORIO_BANDERAS / f"{codigo}.svg"
    return ruta if ruta.is_file() else None


PAISES_TELEFONO: tuple[tuple[str, str, str], ...] = obtener_paises_telegram()


def detectar_prefijo_telefono(texto: str | None, prefijo_actual: str) -> tuple[str, str]:
    """Detecta si el texto inicia con un prefijo internacional conocido y separa el número."""
    limpio = (texto or "").strip()
    if not limpio.startswith("+"):
        return prefijo_actual, texto or ""
    sin_mas = limpio[1:].replace(" ", "").replace("-", "")
    if not sin_mas.isdigit():
        return prefijo_actual, texto or ""
    prefijos_ordenados = sorted(
        {pref[1:] for _etq, _iso, pref in PAISES_TELEFONO if pref.startswith("+") and pref[1:].isdigit()},
        key=len,
        reverse=True,
    )
    for digitos_pref in prefijos_ordenados:
        if sin_mas.startswith(digitos_pref) and len(sin_mas) > len(digitos_pref):
            resto = sin_mas[len(digitos_pref):]
            return f"+{digitos_pref}", resto
    return prefijo_actual, texto or ""


PREFIJO_POR_DEFECTO = "+58"


def clave_opcion_pais(iso2: str, prefijo: str) -> str:
    """Clave única por región y prefijo para evitar valores duplicados en el selector."""
    region = (iso2 or "").strip().upper()
    cod = (prefijo or "").strip()
    return f"{region}|{cod}"


def obtener_prefijo_por_defecto(paises: tuple[tuple[str, str, str], ...] = PAISES_TELEFONO) -> str:
    """Devuelve +58 si está disponible en la lista de países o el primer prefijo válido."""
    for _etq, _iso, pref in paises:
        if pref == PREFIJO_POR_DEFECTO:
            return pref
    return paises[0][2] if paises else PREFIJO_POR_DEFECTO


MIN_DIGITOS_TELEFONO = 7


def buscar_pais_por_prefijo(
    prefijo: str,
    paises: tuple[tuple[str, str, str], ...] = PAISES_TELEFONO,
) -> tuple[str, str, str] | None:
    """Busca el primer país que coincida con el prefijo indicado (ej. +58)."""
    objetivo = (prefijo or "").strip()
    if not objetivo:
        return None
    for item in paises:
        if item[2] == objetivo:
            return item
    return None


def telefono_tiene_minimo_digitos(numero: str | None, minimo: int = MIN_DIGITOS_TELEFONO) -> bool:
    """Indica si el texto contiene al menos `minimo` dígitos."""
    digitos = "".join(ch for ch in (numero or "") if ch.isdigit())
    return len(digitos) >= minimo


def unir_digitos_codigo(casillas: list[str] | tuple[str, ...]) -> str:
    """Une los caracteres ingresados en las casillas del código de verificación."""
    return "".join((c or "").strip() for c in casillas)


def validar_telefono_asistente(prefijo: str, numero: str | None) -> str | None:
    """Valida que haya dígitos reales y devuelve el teléfono internacional o None."""
    limpio = formatear_telefono_internacional(prefijo, numero)
    if not limpio:
        return None
    digitos = limpio[1:] if limpio.startswith("+") else limpio
    if not digitos.isdigit():
        return None
    return limpio


def formatear_telefono_internacional(prefijo: str, numero: str | None) -> str | None:
    """Construye un número en formato internacional limpio o devuelve None si está vacío."""
    _pref, sin_pref = detectar_prefijo_telefono(numero, prefijo)
    limpio = sin_pref.strip().lstrip("0").replace(" ", "").replace("-", "")
    if not limpio:
        return None
    codigo = (prefijo or "").strip()
    if not codigo.startswith("+"):
        codigo = f"+{codigo}"
    return f"{codigo}{limpio}"


@dataclass(frozen=True)
class EstadoPasoAsistente:
    """Datos de entrada y verificación necesarios para evaluar un paso del asistente."""

    api_id_texto: str = ""
    api_hash_texto: str = ""
    api_verificado: bool = False
    sesion_verificada: bool = False
    canal_texto: str = ""
    idioma_texto: str = "es"
    destino_permitido: bool = True


def api_id_valido(api_id_texto: str | None) -> bool:
    """Indica si api_id es un número entero positivo."""
    raw_id = (api_id_texto or "").strip()
    return raw_id.isdigit() and int(raw_id) > 0


def api_hash_valido(api_hash_texto: str | None) -> bool:
    """Indica si api_hash tiene contenido no vacío."""
    return bool((api_hash_texto or "").strip())

def credenciales_api_completas(api_id_texto: str | None, api_hash_texto: str | None) -> bool:
    """Indica si api_id (entero > 0) y api_hash (no vacío) tienen formato válido."""
    raw_id = (api_id_texto or "").strip()
    raw_hash = (api_hash_texto or "").strip()
    if not raw_id.isdigit() or int(raw_id) <= 0:
        return False
    return bool(raw_hash)


def destino_paso_completo(canal_texto: str | None, idioma_texto: str | None) -> bool:
    """Indica si el destino y el idioma del paso de destino están completos."""
    return bool((canal_texto or "").strip()) and (idioma_texto or "").strip() in ("es", "en")


def puede_avanzar_paso(paso: int, estado: EstadoPasoAsistente | None = None) -> bool:
    """Determina si se permite avanzar desde el paso indicado del asistente."""
    if paso == PASO_BIENVENIDA:
        return True
    st = estado if estado is not None else EstadoPasoAsistente()
    if paso == PASO_API:
        return credenciales_api_completas(st.api_id_texto, st.api_hash_texto) and st.api_verificado
    if paso == PASO_LOGIN:
        return st.sesion_verificada
    if paso == PASO_DESTINO:
        return destino_paso_completo(st.canal_texto, st.idioma_texto) and st.destino_permitido
    return False

def continuar_visible(paso: int, habilitado: bool) -> bool:
    """Indica si se muestra el botón «Continuar» del asistente en este paso.

    El paso de inicio de sesión ya tiene su propio botón: el del asistente solo
    aparece cuando la sesión ya está verificada.
    """
    if paso == PASO_LOGIN:
        return habilitado
    return PASO_API <= paso < PASO_LOGIN


def clave_aviso_paso(paso: int, habilitado: bool) -> str | None:
    """Clave de i18n del aviso que explica por qué no se puede avanzar, o None."""
    if habilitado:
        return None
    return {
        PASO_API: "gui_wizard_api_need_verify",
        PASO_DESTINO: "gui_wizard_dest_need_canal",
    }.get(paso)


def api_hash_formato_valido(api_hash_texto: str | None) -> bool:
    """El api_hash de Telegram tiene 32 caracteres hexadecimales."""
    return re.fullmatch(r"[0-9a-fA-F]{32}", (api_hash_texto or "").strip()) is not None


LARGO_CODIGO = 5  # el código de Telegram tiene 5 dígitos


def limpiar_codigo(texto) -> str:
    """Deja solo los dígitos del texto (por ejemplo al pegar) y los recorta al largo del código."""
    return "".join(ch for ch in (texto or "") if ch in "0123456789")[:LARGO_CODIGO]


def codigo_completo(texto) -> bool:
    """Indica si el texto ya contiene todos los dígitos del código."""
    return len(limpiar_codigo(texto)) == LARGO_CODIGO


def formatear_espera(segundos: int) -> str:
    """Formatea segundos como m:ss para el contador de reenvío."""
    segundos = max(0, int(segundos))
    return f"{segundos // 60}:{segundos % 60:02d}"


_CLAVES_ENVIO = {
    "app": "gui_code_sent_app",
    "sms": "gui_code_sent_sms",
    "llamada": "gui_code_sent_call",
}


def clave_envio_codigo(tipo: str) -> str:
    """Clave de i18n del texto que dice por dónde llegó el código."""
    return _CLAVES_ENVIO.get(tipo, "gui_code_sent_other")


LONGITUD_NACIONAL_DEFECTO = (7, 15)

# Dígitos del número nacional (sin prefijo ni 0 inicial): (mínimo, máximo) por región.
# Son valores orientativos; la validación definitiva la hace Telegram.
_LONGITUD_NACIONAL = {
    "VE": (10, 10), "CO": (10, 10), "MX": (10, 10), "AR": (10, 11), "CL": (9, 9),
    "PE": (9, 9), "EC": (9, 9), "BO": (8, 8), "PY": (9, 9), "UY": (8, 9),
    "BR": (10, 11), "PA": (7, 8), "CR": (8, 8), "GT": (8, 8), "HN": (8, 8),
    "SV": (8, 8), "NI": (8, 8), "CU": (8, 8), "US": (10, 10), "CA": (10, 10),
    "PR": (10, 10), "DO": (10, 10), "ES": (9, 9), "PT": (9, 9), "FR": (9, 9),
    "IT": (9, 11), "DE": (10, 11), "GB": (9, 10), "NL": (9, 9), "CH": (9, 9),
    "IE": (7, 9), "RU": (10, 10), "UA": (9, 9), "TR": (10, 10), "IN": (10, 10),
    "CN": (11, 11), "JP": (10, 10), "KR": (9, 10), "AU": (9, 9), "MA": (9, 9),
    "EG": (10, 10), "ZA": (9, 9), "IL": (8, 9), "AE": (8, 9), "PH": (10, 10),
}


def digitos_nacionales(numero) -> str:
    """Dígitos del número sin separadores ni ceros iniciales (el 0 de marcación nacional)."""
    return "".join(ch for ch in (numero or "") if ch.isdigit()).lstrip("0")


def longitud_telefono_valida(iso2: str, numero) -> bool:
    """Indica si el número tiene un largo razonable para la región indicada."""
    minimo, maximo = _LONGITUD_NACIONAL.get((iso2 or "").upper(), LONGITUD_NACIONAL_DEFECTO)
    return minimo <= len(digitos_nacionales(numero)) <= maximo


_MASCARA_IDIOMA_PRIMARIO = 0x3FF
_LANGID_ESPANOL = 0x0A


def idioma_desde_langid(langid: int) -> str:
    """Devuelve "es" si el identificador de idioma de Windows es español; si no, "en"."""
    return "es" if (int(langid) & _MASCARA_IDIOMA_PRIMARIO) == _LANGID_ESPANOL else "en"


def idioma_desde_codigo(codigo) -> str:
    """Devuelve "es" si un código tipo es_VE o es-MX es español; si no, "en"."""
    base = (codigo or "").lower().replace("-", "_").split("_")[0]
    return "es" if base == "es" else "en"


def idioma_del_sistema() -> str:
    """Idioma de la interfaz del sistema: "es" o "en"."""
    try:
        import ctypes
        return idioma_desde_langid(ctypes.windll.kernel32.GetUserDefaultUILanguage())
    except (AttributeError, OSError):
        pass
    try:
        return idioma_desde_codigo(locale.getlocale()[0])
    except (ValueError, TypeError):
        return "en"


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


def _paso_desde_entorno() -> int | None:
    try:
        paso = int(os.environ.get("TU_PASO", ""))
    except ValueError:
        return None
    return paso if 1 <= paso <= TOTAL_PASOS_ASISTENTE else None


def atajo_desarrollo_activo() -> bool:
    """True si la variable de entorno TU_PASO (solo para desarrollo) tiene un paso válido."""
    return _paso_desde_entorno() is not None


def paso_inicial_desarrollo() -> int:
    """Paso con el que abre el asistente. Atajo de desarrollo: variable TU_PASO (1 a 5)."""
    paso = _paso_desde_entorno()
    return PASO_BIENVENIDA if paso is None else paso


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


def debe_soltar_login(paso_origen: int, paso_destino: int) -> bool:
    """Indica si hay que soltar el inicio de sesión a medias al cambiar de paso.

    Solo al retroceder desde el paso de login: así no queda un cliente conectado ni una espera pendiente.
    """
    return paso_origen == PASO_LOGIN and paso_destino < paso_origen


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


def formato_telefono_visible(telefono) -> str:
    """Teléfono internacional separado en prefijo y número, por ejemplo «+58 4121234567»."""
    texto = str(telefono or "").strip()
    if not texto:
        return ""
    prefijo, resto = detectar_prefijo_telefono(texto, "")
    return f"{prefijo} {resto}".strip() if prefijo and resto != texto else texto


def enmascarar_telefono(telefono) -> str:
    """Teléfono con el número tapado (por ejemplo «+58 **********»); el prefijo se conserva."""
    texto = formato_telefono_visible(telefono)
    if " " not in texto:
        return "".join("*" if ch.isdigit() else ch for ch in texto)
    prefijo, resto = texto.split(" ", 1)
    return f"{prefijo} " + "".join("*" if ch.isdigit() else ch for ch in resto)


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


def abreviar_ruta(ruta, maximo: int = 60) -> str:
    """Recorta una ruta larga con «…» en el medio, conservando el inicio y el final."""
    ruta = str(ruta or "").strip()
    if len(ruta) <= maximo:
        return ruta
    resto = maximo - 1
    inicio = resto // 3
    return ruta[:inicio] + "…" + ruta[len(ruta) - (resto - inicio):]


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


# ---- Ritmo de subida (perfiles) y plantilla de descripción ----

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

from .medios import _hashtag_carpeta, render_plantilla  # noqa: E402,F401 (reexport)


def filtrar_temas(temas: list, consulta: str) -> list:
    """Pares (id, nombre) cuyo nombre contiene la consulta, sin distinguir mayúsculas."""
    buscado = consulta.lower()
    return [(i, n) for i, n in temas if buscado in n.lower()]
