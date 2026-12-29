"""El QR usa corrección de errores M para tolerar el logo central."""
import qrcode

from telegram_uploader.gui_modelo import matriz_qr

URL = "tg://login?token=" + "A" * 43


def test_matriz_usa_correccion_m():
    esperado = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    esperado.add_data(URL)
    esperado.make(fit=True)
    assert matriz_qr(URL) == esperado.get_matrix()
