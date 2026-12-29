"""Guardia de tamaño: nada nuevo supera el límite y lo antiguo no crece."""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MAX_MODULO = 600  # líneas no vacías
MAX_FUNCION = 80  # líneas no vacías, con sus funciones internas

# Deuda conocida con su tamaño actual. Solo puede bajar; al cumplir el límite, se borra.
MODULOS_PENDIENTES = {
    "telegram_uploader/gui_subida.py": 1873,
}
FUNCIONES_PENDIENTES = {
    "telegram_uploader/gui.py::main": 121,
    "telegram_uploader/gui.py::main.construir": 94,
    "telegram_uploader/gui_ajustes.py::construir_pantalla_config": 335,
    "telegram_uploader/gui_asistente.py::construir_pantalla_asistente": 148,
    "telegram_uploader/gui_cuenta_destino.py::_cuenta_seccion": 95,
    "telegram_uploader/gui_cuenta_destino.py::_destino_seccion": 341,
    "telegram_uploader/gui_cuenta_destino.py::_destino_seccion._al_cambiar": 147,
    "telegram_uploader/gui_login.py::_paso_login_widget": 493,
    "telegram_uploader/gui_subida.py::PantallaSubida.__init__": 328,
    "telegram_uploader/gui_subida.py::PantallaSubida._resumir": 83,
    "telegram_uploader/gui_subida.py::PantallaSubida._pintar_tabla": 142,
    "telegram_uploader/gui_subida.py::PantallaSubida._ejecutar": 92,
}


def _lineas(texto: list) -> int:
    return sum(1 for linea in texto if linea.strip())


def _funciones(nodo, prefijo: str, texto: list):
    for hijo in ast.iter_child_nodes(nodo):
        nombre = prefijo
        if isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            nombre = prefijo + ("" if prefijo.endswith("::") else ".") + hijo.name
            if not isinstance(hijo, ast.ClassDef):
                yield nombre, _lineas(texto[hijo.lineno - 1:hijo.end_lineno])
        yield from _funciones(hijo, nombre, texto)


def _medir():
    modulos, funciones = {}, {}
    rutas = [*RAIZ.glob("telegram_uploader/*.py"), *RAIZ.glob("herramientas/*.py"),
             *RAIZ.glob("subir_a_*.py")]
    for ruta in rutas:
        fuente = ruta.read_text(encoding="utf-8")
        texto = fuente.split("\n")
        clave = ruta.relative_to(RAIZ).as_posix()
        if ruta.name != "i18n.py":  # solo textos traducidos: crece con cada mensaje
            modulos[clave] = _lineas(texto)
        for nombre, largo in _funciones(ast.parse(fuente), clave + "::", texto):
            funciones[nombre] = max(largo, funciones.get(nombre, 0))
    return modulos, funciones


def _revisar(medidas: dict, limite: int, pendientes: dict) -> list:
    fallos = [f"{n}: {v} líneas (máximo {pendientes.get(n, limite)})"
              for n, v in medidas.items() if v > pendientes.get(n, limite)]
    fallos += [f"{n}: ya cumple o no existe; quítalo de pendientes"
               for n in pendientes if medidas.get(n, 0) <= limite]
    return fallos


def test_tamano_de_los_modulos():
    assert _revisar(_medir()[0], MAX_MODULO, MODULOS_PENDIENTES) == []


def test_tamano_de_las_funciones():
    assert _revisar(_medir()[1], MAX_FUNCION, FUNCIONES_PENDIENTES) == []


def test_la_ci_revisa_el_lanzador_de_la_ventana():
    ci = (RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "subir_a_telegram_gui.py" in ci
