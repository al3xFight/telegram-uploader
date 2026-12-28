"""Código fuente de la ventana, esté en uno o en varios módulos."""
import ast
from pathlib import Path

PAQUETE = Path(__file__).resolve().parent.parent / "telegram_uploader"


def modulos_gui() -> list:
    return sorted(p for p in PAQUETE.glob("gui*.py") if p.stem != "gui_modelo")


def fuente_gui() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in modulos_gui())


def arboles_gui() -> list:
    return [(p.name, ast.parse(p.read_text(encoding="utf-8"))) for p in modulos_gui()]
