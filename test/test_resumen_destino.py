"""Texto del destino en la pantalla «Todo listo»."""
from telegram_uploader.gui_modelo import texto_resumen_destino

G, V = "Mensajes guardados", "(sin configurar)"


def test_mensajes_guardados():
    assert texto_resumen_destino("", " ME ", G, V) == G


def test_usa_el_nombre_si_existe():
    assert texto_resumen_destino("Grupo falso 78", "-1001", G, V) == "Grupo falso 78"


def test_sin_nombre_usa_lo_escrito():
    assert texto_resumen_destino("", "@mi_nube", G, V) == "@mi_nube"
    assert texto_resumen_destino(None, "-1001", G, V) == "-1001"


def test_vacio():
    assert texto_resumen_destino("", "", G, V) == V
    assert texto_resumen_destino(None, None, G, V) == V
