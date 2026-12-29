"""La migración de datos de la raíz a datos/ conserva los registros y no pisa nada."""
from telegram_uploader import constantes


def _preparar(tmp_path, monkeypatch):
    base = tmp_path / "base"
    base.mkdir()
    datos = base / "datos"
    monkeypatch.setattr(constantes, "DIRECTORIO_BASE", base)
    monkeypatch.setattr(constantes, "DATOS", datos)
    return base, datos


def _crear_antiguos(base):
    (base / "subidos.json").write_text('{"a": 1}', encoding="utf-8")
    (base / "parciales.json").write_text('{"b": 2}', encoding="utf-8")
    (base / "cache").mkdir()
    (base / "cache" / "destinos.json").write_text('{"c": 3}', encoding="utf-8")


def test_mueve_los_datos_antiguos_a_datos(tmp_path, monkeypatch):
    base, datos = _preparar(tmp_path, monkeypatch)
    _crear_antiguos(base)

    assert constantes.migrar_datos() == []

    assert (datos / "subidos.json").read_text(encoding="utf-8") == '{"a": 1}'
    assert (datos / "parciales.json").read_text(encoding="utf-8") == '{"b": 2}'
    assert (datos / "cache" / "destinos.json").read_text(encoding="utf-8") == '{"c": 3}'
    assert not (base / "subidos.json").exists()


def test_no_pisa_un_archivo_que_ya_esta_en_datos(tmp_path, monkeypatch):
    base, datos = _preparar(tmp_path, monkeypatch)
    datos.mkdir()
    (datos / "subidos.json").write_text("nuevo", encoding="utf-8")
    (base / "subidos.json").write_text("viejo", encoding="utf-8")

    constantes.migrar_datos()

    assert (datos / "subidos.json").read_text(encoding="utf-8") == "nuevo"
    assert (base / "subidos.json").read_text(encoding="utf-8") == "viejo"


def test_se_puede_ejecutar_dos_veces(tmp_path, monkeypatch):
    base, datos = _preparar(tmp_path, monkeypatch)
    _crear_antiguos(base)
    constantes.migrar_datos()

    assert constantes.migrar_datos() == []
    assert (datos / "subidos.json").exists()


def test_sin_datos_antiguos_solo_crea_la_carpeta(tmp_path, monkeypatch):
    _base, datos = _preparar(tmp_path, monkeypatch)

    assert constantes.migrar_datos() == []
    assert datos.is_dir()
    assert list(datos.iterdir()) == []


def test_si_la_carpeta_base_no_existe_no_falla(tmp_path, monkeypatch):
    monkeypatch.setattr(constantes, "DIRECTORIO_BASE", tmp_path / "no_existe")
    monkeypatch.setattr(constantes, "DATOS", tmp_path / "no_existe" / "datos")

    assert constantes.migrar_datos() == []


def test_informa_de_lo_que_no_pudo_mover(tmp_path, monkeypatch):
    base, _datos = _preparar(tmp_path, monkeypatch)
    _crear_antiguos(base)

    def mover_falla(_origen, _destino):
        raise OSError("bloqueado")

    monkeypatch.setattr("shutil.move", mover_falla)

    fallidos = constantes.migrar_datos()

    assert sorted(p.name for p in fallidos) == ["destinos.json", "parciales.json", "subidos.json"]
    assert (base / "subidos.json").exists()