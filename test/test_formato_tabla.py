"""Formato de fecha y tipo corto para la tabla de archivos."""
from telegram_uploader.gui_modelo import etiqueta_tipo_corta, formatear_fecha


def test_formatear_fecha_es():
    # 2025-07-12 00:00 UTC aproximadamente; solo comprobamos el formato
    texto = formatear_fecha(1752278400, "es")
    assert texto.endswith("2025")
    assert "jul" in texto or "Jul" in texto


def test_formatear_fecha_invalida():
    assert formatear_fecha(None) == ""
    assert formatear_fecha("no es fecha") == ""


def test_etiqueta_tipo_corta():
    assert etiqueta_tipo_corta("video") == "Video"
    assert etiqueta_tipo_corta("foto") == "Foto"
    assert etiqueta_tipo_corta("audio") == "Audio"
    assert etiqueta_tipo_corta("documento") == "Documento"
    assert etiqueta_tipo_corta("otro") == "Otro"
    assert etiqueta_tipo_corta("") == "Otro"