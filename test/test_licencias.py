"""El aviso de terceros incluye las banderas que se distribuyen."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_aviso_de_flag_icons():
    aviso = (RAIZ / "THIRD_PARTY_NOTICES.txt").read_text(encoding="utf-8")
    assert "flag-icons" in aviso
    assert "Panayiotis Lipiridis" in aviso
