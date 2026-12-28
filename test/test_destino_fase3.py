"""Mensajes guardados, destino manual en la lista y texto del botón de continuar."""
from telegram_uploader.gui_modelo import (
    DestinoManual,
    abreviar,
    destino_desde_manual,
    destino_guardados,
    etiquetas_destino,
    filtrar_destinos,
    ordenar_ultimo_usado,
    valor_canal,
)
from telegram_uploader.i18n import STRINGS
from telegram_uploader.servicio import Destino


def test_guardados_usa_me():
    g = destino_guardados("Mensajes guardados")
    assert (g.tipo, g.titulo, valor_canal(g)) == ("guardados", "Mensajes guardados", "me")


def test_valor_canal_normal():
    assert valor_canal(Destino(-5, "A", "canal")) == "-5"


def test_guardados_sin_etiquetas_y_solo_en_todos():
    g = destino_guardados("X")
    assert etiquetas_destino(g) == []
    assert filtrar_destinos([g], "", "canal") == []
    assert filtrar_destinos([g], "", "todos") == [g]


def test_ultimo_usado_puede_ser_guardados():
    lista = [Destino(-1, "A", "canal"), destino_guardados("G")]
    assert [valor_canal(d) for d in ordenar_ultimo_usado(lista, "me")] == ["me", "-1"]


def test_destino_manual_id_y_usuario():
    a = destino_desde_manual(DestinoManual("id", "-1004395327760"))
    assert (a.id, a.tipo, valor_canal(a)) == (-1004395327760, "manual", "-1004395327760")
    b = destino_desde_manual(DestinoManual("usuario", "@mi_nube"))
    assert (b.titulo, valor_canal(b)) == ("@mi_nube", "@mi_nube")
    assert etiquetas_destino(b) == []


def test_abreviar():
    assert abreviar("Corto") == "Corto"
    largo = abreviar("x" * 30)
    assert len(largo) == 24 and largo.endswith("…")
    assert abreviar(None) == ""


def test_claves_existen_en_ambos_idiomas():
    for idioma in ("es", "en"):
        for clave in ("gui_dest_guardados", "gui_dest_guardados_desc", "gui_dest_manual_tipo",
                      "gui_dest_usar", "gui_wizard_btn_continuar_con"):
            assert STRINGS[idioma].get(clave), (idioma, clave)
