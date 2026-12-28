"""Los archivos para la nube no llevan datos personales, y la barrera de verdad detiene."""
import gzip
import importlib
import json

import duckdb
import pytest
from conftest import EMPRESA, NOMBRE_PERSONA, PERSONA

import config

nube = importlib.import_module("06_preparar_nube")
controles = importlib.import_module("04_controles")


def con_sobrantes(procesos):
    """Agrega lo que la fuente real trae y no debe salir: contactos, documentos y perdedores."""
    for p in procesos:
        p["parties"].append({"id": f"PE-RUC-{PERSONA}", "name": NOMBRE_PERSONA, "roles": ["tenderer"],
                             "contactPoint": {"email": "alguien@ejemplo.test", "telephone": "9" + "8" * 8}})
        p["tender"]["tenderers"] = [{"id": f"PE-RUC-{PERSONA}", "name": NOMBRE_PERSONA}]
        p["tender"]["documents"] = [{"title": NOMBRE_PERSONA, "url": "http://ejemplo.test"}]
        p["campo_nuevo_de_la_fuente"] = NOMBRE_PERSONA
    return procesos


@pytest.fixture
def aprobada(mundo, procesos):
    mundo(con_sobrantes(procesos))
    controles.main()


def leer():
    return {r.name: gzip.decompress(r.read_bytes()).decode() for r in config.NUBE.glob("*.jsonl.gz")}


def test_solo_salen_campos_permitidos_y_sin_personas(aprobada):
    nube.main()
    texto = "".join(leer().values())
    for prohibido in (PERSONA, PERSONA[2:10], "FULANITO", "ejemplo.test", "tenderers\"", "documents", "campo_nuevo"):
        assert prohibido not in texto
    for p in map(json.loads, texto.splitlines()):  # las descripciones son texto libre: no salen
        assert "description" not in p["tender"] and all("description" not in i for i in p["tender"]["items"])
    assert EMPRESA in texto  # el RUC de una empresa si es publicable


def test_conserva_ceros_y_estructura(aprobada):
    nube.main()
    archivos = leer()
    assert sorted(archivos) == ["procesos_2026-03.jsonl.gz", "procesos_2026-05.jsonl.gz"]
    [cero] = map(json.loads, archivos["procesos_2026-05.jsonl.gz"].splitlines())
    assert cero["tender"]["value"]["amount"] == 0 and "awards" not in cero
    primero = json.loads(archivos["procesos_2026-03.jsonl.gz"].splitlines()[0])
    assert [k["awardID"] for k in primero["contracts"]] == [primero["awards"][0]["id"]] * 2


def test_mismos_seudonimos_que_plata(aprobada):
    nube.main()
    en_nube = {a["suppliers"][0]["id"] for t in leer().values() for p in map(json.loads, t.splitlines())
               for a in p.get("awards", [])}
    with duckdb.connect(str(config.BASE), read_only=True) as con:
        assert en_nube == {f[0] for f in con.execute("SELECT id_proveedor FROM plata.proveedores").fetchall()}


def test_totales_esperados(aprobada):
    nube.main()
    t = json.loads((config.NUBE / "totales_esperados.json").read_text(encoding="utf-8"))["total"]
    assert (t["procesos"], t["items"], t["adjudicaciones"], t["contratos"]) == (4, 4, 3, 2)
    assert (t["monto_procesos_pen"], t["procesos_sin_monto"]) == (640.0, 1)


def test_una_fuga_detiene_y_conserva_lo_anterior(aprobada):
    nube.main()
    antes = leer()
    with duckdb.connect(str(config.BASE)) as con:  # simula que la limpieza de plata fallo
        con.execute("UPDATE plata.procesos SET nomenclatura = ? WHERE ocid = 'ocds-prueba-3'", [f"PAGO A {NOMBRE_PERSONA}"])
    with pytest.raises(SystemExit, match="datos personales"):
        nube.main()
    assert leer() == antes


@pytest.mark.parametrize("tipo, fuga", [
    ("ruc_persona", f"RUC:{PERSONA}, contratado"), ("ruc_persona", f"RUC{PERSONA}"),
    ("dni", f"DNI {PERSONA[2:10]}"), ("nombre", "para Fulanito Inventado PRUEBAPATERNO Pruebamaterno"),
    ("correo", "escribir a alguien@ejemplo.test"), ("telefono", "llamar al " + "9" + "8" * 8),
    ("telefono", "TELF. 123-4567")])
def test_la_barrera_detecta_cada_tipo(tipo, fuga):
    frases = {"FULANITO INVENTADO PRUEBAPATERNO PRUEBAMATERNO"}
    texto = json.dumps({"tender": {"description": fuga}}, ensure_ascii=False)
    assert nube.barrera(texto, frases, {PERSONA[2:10]}, set())[tipo] == 1


def test_la_barrera_no_confunde_identificadores_ni_montos():
    dni = PERSONA[2:10]
    texto = json.dumps({"items": [{"id": dni, "totalValue": {"amount": float(PERSONA)}}], "x": "PN-10555555551abcde"})
    assert not any(nube.barrera(texto, set(), {dni}, {dni}).values())       # id de item conocido
    assert nube.barrera(texto, set(), {dni}, set())["id_desconocido"] == 1  # el mismo numero, sin origen conocido
