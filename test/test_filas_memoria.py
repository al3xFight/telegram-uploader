"""Filtrado y orden en memoria de filas de la tabla."""
from telegram_uploader.gui_modelo import filtrar_filas, ordenar_filas


def _fila(nombre, tipo="video", fecha=0, tamano=0):
    return {"nombre": nombre, "tipo": tipo, "fecha": fecha, "tamano": tamano}


def test_filtrar_filas():
    filas = [_fila("a", "video"), _fila("b", "foto"), _fila("c", "audio")]
    assert [f["nombre"] for f in filtrar_filas(filas, {"video", "audio"})] == ["a", "c"]
    assert filtrar_filas(filas, None) == filas


def test_ordenar_filas_por_nombre_natural():
    filas = [_fila("video10"), _fila("video2"), _fila("video1")]
    assert [f["nombre"] for f in ordenar_filas(filas, "nombre")] == [
        "video1", "video2", "video10"]


def test_ordenar_filas_por_fecha_y_descendente():
    filas = [_fila("a", fecha=2), _fila("b", fecha=1), _fila("c", fecha=3)]
    assert [f["nombre"] for f in ordenar_filas(filas, "fecha")] == ["b", "a", "c"]
    assert [f["nombre"] for f in ordenar_filas(filas, "fecha", descendente=True)] == [
        "c", "a", "b"]