"""El código usa un solo campo: no deben quedar las casillas viejas."""
from pathlib import Path


def test_gui_sin_casillas_viejas():
    codigo = Path("telegram_uploader/gui.py").read_text(encoding="utf-8")
    assert "casillas_codigo" not in codigo
