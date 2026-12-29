"""Lógica de la interfaz gráfica que no necesita pantalla.

No importa Flet: así se prueba con pytest y en la integración continua.
Solo `gui.py` dibuja la ventana.
"""
import logging
import math
import os
import time
from dataclasses import dataclass, field
from functools import partial
from typing import Callable

from .constantes import sesion_existe
from .config import config_incompleta
from .errores import ErrorDeUso
from .medios import render_plantilla  # noqa: F401
from .modelo_archivos import (  # noqa: F401
    TIPOS_FILTRO,
    TIPOS_POR_DEFECTO,
    VELOCIDAD_MAX,
    VELOCIDAD_MIN,
    abreviar_ruta,
    acotar_velocidad,
    carpeta_de_seleccion,
    estado_boton_subir,
    etiqueta_filtro_archivos,
    etiqueta_tipo,
    etiqueta_tipo_corta,
    filtrar_filas,
    filtrar_por_tipos,
    formatear_duracion,
    formatear_fecha,
    formatear_tamano,
    formatear_velocidad,
    ordenar_filas,
    perfil_ritmo,
    restante_tarea,
    resumen_carpeta,
    resumen_por_tipo,
    tamano_total,
    valores_perfil,
    velocidad_tarea,
)
from .modelo_asistente import (  # noqa: F401
    PAISES_TELEFONO,
    PASO_API,
    PASO_BIENVENIDA,
    PASO_DESTINO,
    PASO_LISTO,
    PASO_LOGIN,
    TOTAL_PASOS_ASISTENTE,
    EstadoPasoAsistente,
    _bandera_iso,
    api_hash_formato_valido,
    api_id_valido,
    avanzar_paso,
    buscar_pais_por_prefijo,
    clave_aviso_paso,
    clave_envio_codigo,
    clave_opcion_pais,
    codigo_completo,
    continuar_visible,
    credenciales_api_completas,
    debe_soltar_login,
    detectar_prefijo_telefono,
    digitos_nacionales,
    enmascarar_telefono,
    formatear_espera,
    formatear_telefono_internacional,
    formato_telefono_visible,
    fraccion_paso,
    idioma_del_sistema,
    idioma_desde_codigo,
    idioma_desde_langid,
    limpiar_codigo,
    longitud_telefono_valida,
    nombre_pais,
    obtener_paises_telegram,
    obtener_prefijo_por_defecto,
    puede_avanzar_paso,
    retroceder_paso,
    ruta_bandera,
    telefono_tiene_minimo_digitos,
    unir_digitos_codigo,
    validar_telefono_asistente,
)
from .modelo_destinos import (  # noqa: F401
    MAX_CARPETAS_RECORDADAS,
    DestinoManual,
    ElegidoDestino,
    abreviar,
    abrir_manual,
    aplicar_fotos,
    buscar_en_lista,
    clave_carpeta,
    clave_reconocimiento,
    destino_desde_manual,
    destino_guardados,
    destino_recordado,
    destino_y_tema,
    destinos_recordados,
    elegido_desde_estado,
    etiquetas_destino,
    filtrar_destinos,
    filtrar_por_rol,
    filtrar_temas,
    nombre_canal_tras_guardar,
    nombre_tema_tras_guardar,
    opciones_tema,
    ordenar_ultimo_usado,
    parsear_destino_manual,
    proponer_destino_carpeta,
    recordar_destino,
    resumen_destino,
    resumen_permiso,
    ruta_foto_destino,
    tema_bloqueado,
    tema_tras_guardar,
    texto_resumen_destino,
    valor_canal,
)
from .progreso import ReporteProgreso
from .servicio import CallbacksLogin, LoginQR, Solicitud, resolver_ajustes, validar_carpeta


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


def estado_configuracion_ok(config: dict) -> bool:
    """Indica si los datos básicos de configuración están completos."""
    return not config_incompleta(config)


def mostrar_navegacion_principal(config: dict) -> bool:
    """Indica si debe mostrarse la navegación principal o solo el asistente inicial.

    El atajo de desarrollo (TU_PASO válido) fuerza el asistente aunque la configuración esté completa.
    """
    return not config_incompleta(config) and sesion_existe() and not atajo_desarrollo_activo()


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
