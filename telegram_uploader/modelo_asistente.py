"""Lógica del asistente: pasos, países, teléfono, código e idioma, sin Flet."""
import locale
import re
from dataclasses import dataclass
from pathlib import Path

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


LARGO_CODIGO = 6  # el código de Telegram tiene 6 dígitos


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


def debe_soltar_login(paso_origen: int, paso_destino: int) -> bool:
    """Indica si hay que soltar el inicio de sesión a medias al cambiar de paso.

    Solo al retroceder desde el paso de login: así no queda un cliente conectado ni una espera pendiente.
    """
    return paso_origen == PASO_LOGIN and paso_destino < paso_origen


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
