"""Texto corto del resultado de permisos que se muestra en la fila del destino."""
from telegram_uploader.gui_modelo import resumen_permiso
from telegram_uploader.i18n import STRINGS


def test_resumen_por_estado():
    assert resumen_permiso("comprobando") == ("comprobando", "gui_dest_perm_corto_checking")
    assert resumen_permiso("sin_permiso", "gui_dest_perm_canal_admin") == ("error", "gui_dest_perm_corto_no")
    assert resumen_permiso("no_comprobado", "gui_dest_perm_no_comprobado") == (
        "aviso", "gui_dest_perm_corto_no_comprobado")
    assert resumen_permiso("ok", "gui_dest_perm_foro") == ("aviso", "gui_dest_perm_corto_foro")
    assert resumen_permiso("ok") == ("ok", "gui_dest_perm_corto_ok")


def test_claves_cortas_en_ambos_idiomas():
    for clave in ("gui_dest_perm_corto_checking", "gui_dest_perm_corto_ok", "gui_dest_perm_corto_no",
                  "gui_dest_perm_corto_foro", "gui_dest_perm_corto_no_comprobado"):
        assert STRINGS["es"].get(clave), clave
        assert STRINGS["en"].get(clave), clave
