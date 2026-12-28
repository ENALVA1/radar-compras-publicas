"""El proyecto de Power BI es coherente y no lleva rutas personales ni datos."""
import importlib
import json
import re

import config

pbi = importlib.import_module("11_tablero")
tablero = importlib.import_module("07_exportar_tablero")
MODELO = pbi.REPO / "radar.SemanticModel" / "definition"
VISUALES = sorted(pbi.REPO.glob("radar.Report/definition/pages/*/visuals/*/visual.json"))


def nombres_del_modelo():
    columnas, medidas = set(), set()
    for ruta in (MODELO / "tables").glob("*.tmdl"):
        texto = ruta.read_text(encoding="utf-8")
        columnas |= {(ruta.stem, x) for x in re.findall(r"^\tcolumn (\S+)", texto, re.M)}
        medidas |= {("Medidas", a or b) for a, b in re.findall(r"^\tmeasure (?:'([^']+)'|(\S+)) =", texto, re.M)}
    return columnas, medidas


def referencias(nodo):
    if isinstance(nodo, dict):
        for tipo in ("Column", "Measure"):
            if tipo in nodo and "Entity" in nodo[tipo]["Expression"]["SourceRef"]:
                yield tipo, (nodo[tipo]["Expression"]["SourceRef"]["Entity"], nodo[tipo]["Property"])
        for v in nodo.values():
            yield from referencias(v)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from referencias(v)


def test_cada_campo_usado_en_un_grafico_existe():
    columnas, medidas = nombres_del_modelo()
    assert len(VISUALES) > 30
    for ruta in VISUALES:
        for tipo, ref in referencias(json.loads(ruta.read_text(encoding="utf-8"))):
            assert ref in (columnas if tipo == "Column" else medidas), (ruta.parent.name, ref)


def test_cada_medida_usa_campos_que_existen():
    columnas, medidas = nombres_del_modelo()
    texto = (MODELO / "tables" / "Medidas.tmdl").read_text(encoding="utf-8")
    for tabla, columna in re.findall(r"(\w+)\[([^\]]+)\]", texto):
        assert (tabla, columna) in columnas, (tabla, columna)
    for medida in re.findall(r"(?<!\w)\[([^\]]+)\]", texto):
        assert ("Medidas", medida) in medidas or medida == "vacia", medida


def test_el_modelo_lee_exactamente_las_tablas_exportadas():
    assert {r.stem for r in (MODELO / "tables").glob("*.tmdl")} == {*tablero.TABLAS, "Medidas"}


def test_git_no_lleva_rutas_personales_ni_datos():
    assert pbi.NEUTRA in (pbi.REPO / pbi.PARAMETRO).read_text(encoding="utf-8")
    for ruta in pbi.REPO.rglob("*"):
        if ruta.is_file():
            assert ruta.suffix not in (".abf", ".pbix")
            assert not re.search(r"[A-Z]:\\+Users", ruta.read_text(encoding="utf-8"), re.I), ruta


def test_ida_y_vuelta_deja_el_repositorio_igual(tmp_path, monkeypatch):
    def leer(carpeta):
        return {r.relative_to(carpeta): r.read_text(encoding="utf-8") for r in carpeta.rglob("*") if r.is_file()}
    original = leer(pbi.REPO)
    monkeypatch.setattr(pbi, "LOCAL", tmp_path / "local")
    monkeypatch.setattr(config, "TABLERO", tmp_path / "datos")
    pbi.copiar(pbi.REPO, tmp_path / "powerbi")
    monkeypatch.setattr(pbi, "REPO", tmp_path / "powerbi")
    pbi.preparar()
    assert str(tmp_path / "datos") in (pbi.LOCAL / pbi.PARAMETRO).read_text(encoding="utf-8")
    (pbi.LOCAL / "radar.SemanticModel" / ".pbi").mkdir()
    (pbi.LOCAL / "radar.SemanticModel" / ".pbi" / "cache.abf").write_text("datos")
    pbi.guardar()
    assert leer(pbi.REPO) == original
