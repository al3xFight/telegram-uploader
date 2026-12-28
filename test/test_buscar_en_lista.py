"""Un destino manual que ya está en la lista no se duplica."""
from telegram_uploader.gui_modelo import buscar_en_lista, destino_guardados
from telegram_uploader.servicio import Destino

LISTA = [Destino(-1001, "A", "grupo"), Destino(-1002, "B", "canal")]


def test_encuentra_por_id():
    assert buscar_en_lista(LISTA, "-1002") == LISTA[1]
    assert buscar_en_lista(LISTA, " -1001 ") == LISTA[0]


def test_no_encuentra():
    assert buscar_en_lista(LISTA, "-9") is None
    assert buscar_en_lista(LISTA, "@usuario") is None
    assert buscar_en_lista(LISTA, "") is None


def test_ignora_mensajes_guardados():
    assert buscar_en_lista([destino_guardados("G"), *LISTA], "me") is None
