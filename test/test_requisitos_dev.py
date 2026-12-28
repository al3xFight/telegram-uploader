"""La CI instala requirements-dev.txt: debe traer lo que las pruebas importan."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_desarrollo_incluye_las_dependencias_de_la_interfaz():
    lineas = (RAIZ / "requirements-dev.txt").read_text(encoding="utf-8").split()
    assert "requirements-gui.txt" in lineas
