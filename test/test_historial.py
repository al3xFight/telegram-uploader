"""Tests de persistencia y enlaces del historial de subidas."""
from telegram_uploader import constantes, registro


def test_enlace_con_tema():
    assert registro.enlace_historial("-1001234567890", "11", 845) == "https://t.me/c/1234567890/11/845"


def test_enlace_sin_tema():
    assert registro.enlace_historial("-1001234567890", "", 845) == "https://t.me/c/1234567890/845"


def test_enlace_me_vacio():
    assert registro.enlace_historial("me", "", 845) == ""
    assert registro.enlace_historial("@canal", "", 845) == ""


def test_agregar_y_cargar_historial(tmp_path, monkeypatch):
    ruta = tmp_path / "historial.json"
    monkeypatch.setattr(constantes, "HISTORIAL_SUBIDA", str(ruta))
    monkeypatch.setattr(registro, "HISTORIAL_SUBIDA", str(ruta), raising=False)
    assert registro.cargar_historial() == []
    registro.agregar_historial({"archivo": "a.mp4", "mensaje": 1})
    registro.agregar_historial({"archivo": "b.mp4", "mensaje": 2})
    datos = registro.cargar_historial()
    assert [d["archivo"] for d in datos] == ["a.mp4", "b.mp4"]