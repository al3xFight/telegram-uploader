"""ElegidoDestino: lo que la persona eligió en el paso Destino."""
from telegram_uploader.gui_modelo import ElegidoDestino, elegido_desde_estado


def test_valores_por_defecto():
    e = ElegidoDestino()
    assert (e.nombre, e.tema_id, e.tema_nombre, e.es_foro) == (None, None, None, False)


def test_desde_estado_completo():
    estado = {"destino_nombre": "Grupo", "tema_id": "7", "tema_nombre": "Videos", "es_foro": True}
    assert elegido_desde_estado(estado) == ElegidoDestino("Grupo", "7", "Videos", True)


def test_desde_estado_vacio():
    assert elegido_desde_estado({}) == ElegidoDestino()


def test_es_foro_se_convierte_a_bool():
    assert elegido_desde_estado({"es_foro": None}).es_foro is False