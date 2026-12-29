"""Reglas del botón de destino según la comprobación de permisos."""

from telegram_uploader.gui_modelo import PASO_DESTINO, EstadoPasoAsistente, puede_avanzar_paso


def test_destino_permitido_por_defecto():
    st = EstadoPasoAsistente(canal_texto="-1001", idioma_texto="es")
    assert st.destino_permitido is True
    assert puede_avanzar_paso(PASO_DESTINO, st)


def test_destino_sin_permiso_bloquea():
    st = EstadoPasoAsistente(canal_texto="-1001", idioma_texto="es", destino_permitido=False)
    assert not puede_avanzar_paso(PASO_DESTINO, st)


def test_sin_canal_sigue_bloqueado():
    st = EstadoPasoAsistente(canal_texto="", idioma_texto="es", destino_permitido=True)
    assert not puede_avanzar_paso(PASO_DESTINO, st)
