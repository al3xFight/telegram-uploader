"""Ruta abreviada para la fila compacta de carpeta."""
import pytest

from telegram_uploader.gui_modelo import abreviar_ruta


@pytest.mark.parametrize(("ruta", "esperado"), [
    ("C:\\a\\b", "C:\\a\\b"),
    ("", ""),
    (None, ""),
])
def test_ruta_corta_no_cambia(ruta, esperado):
    assert abreviar_ruta(ruta) == esperado


def test_ruta_larga_se_recorta_en_el_medio():
    ruta = "C:\\Users\\Pablo\\Desktop\\carpeta muy larga\\con subcarpetas\\videos finales"
    r = abreviar_ruta(ruta, 40)
    assert len(r) == 40
    assert r.startswith("C:\\Users")
    assert r.endswith("videos finales")
    assert "…" in r
