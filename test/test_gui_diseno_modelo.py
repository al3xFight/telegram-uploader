"""Helpers de presentación sin Flet y paridad de claves de i18n para la GUI."""
from fuentes import fuente_gui

from telegram_uploader.gui_modelo import (
    estado_configuracion_ok,
    etiqueta_filtro_archivos,
    resumen_destino,
)
from telegram_uploader.i18n import STRINGS

CLAVES_NUEVAS_GUI = (
    "gui_guide_api_title",
    "gui_guide_api_body",
    "gui_guide_canal_help",
    "gui_section_esenciales",
    "gui_section_avanzados",
    "gui_label_destino_actual",
    "gui_estado_config_ok",
    "gui_estado_config_pendiente",
    "gui_btn_ir_config",
    "gui_filtro_solo_videos",
    "gui_filtro_todos",
    "gui_aviso_borrar_local",
)


def test_resumen_destino_y_estado_configuracion():
    assert resumen_destino({"canal": "  @mi_canal  "}) == "@mi_canal"
    assert resumen_destino({}) == ""
    assert estado_configuracion_ok({"api_id": 123, "api_hash": "abc", "canal": "@c"}) is True
    assert estado_configuracion_ok({"api_id": "", "api_hash": "abc", "canal": "@c"}) is False


def test_etiqueta_filtro_archivos_segun_modo_real():
    assert etiqueta_filtro_archivos(True) == "gui_filtro_solo_videos"
    assert etiqueta_filtro_archivos(False) == "gui_filtro_todos"


def test_claves_nuevas_existen_en_espanol_e_ingles():
    for clave in CLAVES_NUEVAS_GUI:
        assert clave in STRINGS["es"], f"Falta {clave} en es"
        assert clave in STRINGS["en"], f"Falta {clave} en en"
        assert STRINGS["es"][clave].strip()
        assert STRINGS["en"][clave].strip()


def test_gui_usa_helpers_y_claves_de_guia_del_diseno_base():
    codigo_gui = fuente_gui()
    for simbolo in (
        "resumen_destino",
        "estado_configuracion_ok",
        "gui_guide_api_title",
        "gui_guide_canal_help",
        "gui_section_esenciales",
        "gui_section_avanzados",
        "gui_aviso_borrar_local",
    ):
        assert simbolo in codigo_gui, f"Falta {simbolo} en telegram_uploader/gui.py"


def test_gui_incorpora_estructura_visual_de_maqueta():
    codigo_gui = fuente_gui()
    for pieza in (
        "ResponsiveRow",
        "ExpansionTile",
        "ThemeMode",
    ):
        assert pieza in codigo_gui, f"Falta {pieza} en telegram_uploader/gui.py"


def test_helpers_asistente_y_conexion_gui():
    from telegram_uploader import gui_modelo

    assert hasattr(gui_modelo, "TOTAL_PASOS_ASISTENTE")
    assert gui_modelo.TOTAL_PASOS_ASISTENTE == 5
    assert gui_modelo.avanzar_paso(1) == 2
    assert gui_modelo.avanzar_paso(3) == 4
    assert gui_modelo.retroceder_paso(2) == 1
    assert gui_modelo.retroceder_paso(1) == 1
    assert gui_modelo.fraccion_paso(1) > 0
    assert gui_modelo.fraccion_paso(3) == 0.6

    codigo_gui = fuente_gui()
    assert "TOTAL_PASOS_ASISTENTE" in codigo_gui
    assert "gui_wizard_nav" in codigo_gui
    assert "gui_wizard_welcome_title" in codigo_gui


def test_navegacion_principal_oculta_cuando_config_incompleta(monkeypatch):
    monkeypatch.delenv("TU_PASO", raising=False)
    from telegram_uploader import gui_modelo
    from telegram_uploader.gui_modelo import mostrar_navegacion_principal

    assert mostrar_navegacion_principal({}) is False
    assert mostrar_navegacion_principal({"api_id": "", "api_hash": "x", "canal": "@c"}) is False
    monkeypatch.setattr(gui_modelo, "sesion_existe", lambda: True)
    assert mostrar_navegacion_principal({"api_id": 123, "api_hash": "abc", "canal": "@c"}) is True

    codigo_gui = fuente_gui()
    assert "mostrar_navegacion_principal" in codigo_gui

def test_navegacion_principal_oculta_sin_sesion(monkeypatch):
    monkeypatch.delenv("TU_PASO", raising=False)
    from telegram_uploader import gui_modelo
    from telegram_uploader.gui_modelo import mostrar_navegacion_principal

    monkeypatch.setattr(gui_modelo, "sesion_existe", lambda: False)
    assert mostrar_navegacion_principal({"api_id": 123, "api_hash": "abc", "canal": "@c"}) is False



def test_asistente_cinco_pasos_y_paridad_claves_nuevas():
    from telegram_uploader.gui_modelo import (
        TOTAL_PASOS_ASISTENTE,
        avanzar_paso,
        fraccion_paso,
        retroceder_paso,
    )

    assert TOTAL_PASOS_ASISTENTE == 5
    assert avanzar_paso(1) == 2
    assert avanzar_paso(5) == 5
    assert retroceder_paso(3) == 2
    assert retroceder_paso(1) == 1
    assert fraccion_paso(1) == 0.2
    assert fraccion_paso(5) == 1.0

    claves_asistente = (
        "gui_wizard_hero_title",
        "gui_wizard_hero_body",
        "gui_wizard_btn_open_api_url",
        "gui_wizard_secret_note",
        "gui_wizard_step_login_title",
        "gui_wizard_step_login_body",
        "gui_wizard_phone_label",
        "gui_wizard_btn_qr",
        "gui_wizard_done_title",
        "gui_wizard_done_body",
        "gui_wizard_btn_go_upload",
    )
    for clave in claves_asistente:
        assert clave in STRINGS["es"], f"Falta {clave} en es"
        assert clave in STRINGS["en"], f"Falta {clave} en en"
        assert STRINGS["es"][clave].strip()
        assert STRINGS["en"][clave].strip()


def test_bandera_iso_y_respaldo_paises(monkeypatch):
    import builtins

    from telegram_uploader import gui_modelo

    assert gui_modelo._bandera_iso("ve") == "🇻🇪"
    assert gui_modelo._bandera_iso("  us ") == "🇺🇸"
    assert gui_modelo._bandera_iso("") == ""
    assert gui_modelo._bandera_iso("V") == ""
    assert gui_modelo._bandera_iso("VEN") == ""
    assert gui_modelo._bandera_iso("12") == ""

    real_import = builtins.__import__

    def _bloquear_deps(name, *args, **kwargs):
        if name in ("phonenumbers", "pycountry"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _bloquear_deps)
    paises = gui_modelo.obtener_paises_telegram()
    assert any(iso == "VE" and pref == "+58" for _etq, iso, pref in paises)


def test_helpers_telefono_asistente_y_claves_i18n():
    from telegram_uploader.gui_modelo import (
        clave_opcion_pais,
        detectar_prefijo_telefono,
        formatear_telefono_internacional,
        obtener_prefijo_por_defecto,
        validar_telefono_asistente,
    )

    assert "gui_wizard_phone_invalid" in STRINGS["es"]
    assert "gui_wizard_phone_invalid" in STRINGS["en"]
    assert STRINGS["es"]["gui_wizard_phone_invalid"].strip()
    assert STRINGS["en"]["gui_wizard_phone_invalid"].strip()

    assert obtener_prefijo_por_defecto((("México", "MX", "+52"), ("Venezuela", "VE", "+58"))) == "+58"
    assert obtener_prefijo_por_defecto((("México", "MX", "+52"),)) == "+52"
    assert clave_opcion_pais("VE", "+58") == "VE|+58"

    pref, resto = detectar_prefijo_telefono("+584121234567", "+52")
    assert pref == "+58"
    assert resto == "4121234567"

    assert validar_telefono_asistente("+58", "") is None
    assert validar_telefono_asistente("+58", "abc") is None
    assert validar_telefono_asistente("+58", "0412 123 4567") == "+584121234567"
    assert formatear_telefono_internacional("+58", "4121234567") == "+584121234567"


def test_resolucion_prefijo_y_longitud_minima_telefono():
    from telegram_uploader.gui_modelo import (
        buscar_pais_por_prefijo,
        telefono_tiene_minimo_digitos,
    )

    muestra = (
        ("🇻🇪 Venezuela", "VE", "+58"),
        ("🇨🇴 Colombia", "CO", "+57"),
        ("🇲🇽 México", "MX", "+52"),
    )
    assert buscar_pais_por_prefijo("+58", muestra) == ("🇻🇪 Venezuela", "VE", "+58")
    assert buscar_pais_por_prefijo("+999", muestra) is None

    assert telefono_tiene_minimo_digitos("") is False
    assert telefono_tiene_minimo_digitos("412-123") is False
    assert telefono_tiene_minimo_digitos("412 123 4567") is True


def test_unir_digitos_codigo_y_claves_vistas_login():
    from telegram_uploader.gui_modelo import unir_digitos_codigo

    assert unir_digitos_codigo(["1", "2", "3", "4", "5"]) == "12345"
    assert unir_digitos_codigo([" 1 ", "", "3", "4", "5"]) == "1345"
    assert unir_digitos_codigo(["", "", ""]) == ""

    claves_vistas = (
        "gui_code_title",
        "gui_code_sent_to",
        "gui_code_verify_btn",
        "gui_code_change_phone",
        "gui_2fa_title",
        "gui_2fa_body",
        "gui_2fa_label",
        "gui_2fa_submit_btn",
        "gui_qr_step_1",
        "gui_qr_step_2",
        "gui_qr_step_3",
        "gui_qr_auto_refresh",
        "gui_qr_prefer_phone",
    )
    for clave in claves_vistas:
        assert clave in STRINGS["es"], f"Falta {clave} en es"
        assert clave in STRINGS["en"], f"Falta {clave} en en"
        assert STRINGS["es"][clave].strip()
        assert STRINGS["en"][clave].strip()
