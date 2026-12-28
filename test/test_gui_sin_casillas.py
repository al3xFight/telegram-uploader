"""El código usa un solo campo: no deben quedar las casillas viejas."""
from fuentes import fuente_gui


def test_gui_sin_casillas_viejas():
    codigo = fuente_gui()
    assert "casillas_codigo" not in codigo
