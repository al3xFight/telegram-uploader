"""La matriz del QR que dibuja la ventana: cuadrada, con borde claro y los tres localizadores."""
import pytest

pytest.importorskip("qrcode")

from telegram_uploader.gui_modelo import matriz_qr  # noqa: E402

URL = "tg://login?token=abc123"


def test_la_matriz_es_cuadrada_y_tiene_cuadros_claros_y_oscuros():
    matriz = matriz_qr(URL)
    lado = len(matriz)
    assert lado > 20
    assert all(len(fila) == lado for fila in matriz)
    plano = [celda for fila in matriz for celda in fila]
    assert True in plano and False in plano


def test_tiene_un_borde_claro_y_el_localizador_en_la_esquina():
    matriz = matriz_qr(URL)
    assert not any(matriz[0]) and not any(fila[0] for fila in matriz)
    assert matriz[2][2] is True  # esquina del localizador superior izquierdo


def test_urls_distintas_dan_matrices_distintas():
    assert matriz_qr(URL) != matriz_qr("tg://login?token=otro")
