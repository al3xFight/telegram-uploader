"""La ventana no escribe en la consola: las trazas exponían destinos (ver #24)."""
import ast
from pathlib import Path

GUI = Path(__file__).resolve().parent.parent / "telegram_uploader" / "gui.py"


def test_gui_no_usa_print():
    arbol = ast.parse(GUI.read_text(encoding="utf-8"))
    lineas = [n.lineno for n in ast.walk(arbol)
              if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print"]
    assert lineas == []
