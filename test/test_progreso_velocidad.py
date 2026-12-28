"""Velocidad y tiempo restante de un archivo en subida."""
from telegram_uploader.gui_modelo import (
    TareaArchivo,
    formatear_duracion,
    formatear_velocidad,
    restante_tarea,
    velocidad_tarea,
)
from telegram_uploader.i18n import STRINGS

MB = 1024 ** 2


def test_velocidad_y_restante():
    tarea = TareaArchivo("a.mp4", 100 * MB, 50 * MB, inicio=0.0)
    assert velocidad_tarea(tarea, 10.0) == 5 * MB
    assert restante_tarea(tarea, 10.0) == 10.0


def test_sin_datos_suficientes():
    assert velocidad_tarea(TareaArchivo("a", 100, 0, inicio=0.0), 10.0) is None
    assert velocidad_tarea(TareaArchivo("a", 100, 50, inicio=0.0), 0.5) is None
    assert restante_tarea(TareaArchivo("a", 100, 0, inicio=0.0), 10.0) is None


def test_formatear_duracion():
    assert formatear_duracion(5) == "0:05"
    assert formatear_duracion(125) == "2:05"
    assert formatear_duracion(3725) == "1:02:05"
    assert formatear_duracion(-3) == "0:00"


def test_formatear_velocidad():
    assert formatear_velocidad(5 * MB, "es") == "5,0 MB/s"
    assert formatear_velocidad(5 * MB, "en") == "5.0 MB/s"


def test_clave_en_ambos_idiomas():
    assert STRINGS["es"].get("gui_progreso_restante")
    assert STRINGS["en"].get("gui_progreso_restante")
