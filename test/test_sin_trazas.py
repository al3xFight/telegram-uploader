"""La ventana no escribe en la consola: las trazas exponían destinos (ver #24)."""
import ast

from fuentes import arboles_gui


def test_gui_no_usa_print():
    lineas = [(nombre, n.lineno) for nombre, arbol in arboles_gui() for n in ast.walk(arbol)
              if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print"]
    assert lineas == []
