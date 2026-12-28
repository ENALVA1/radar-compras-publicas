"""Las tablas del tablero concilian con oro y no identifican a ningun ganador."""
import importlib

import duckdb
import pytest
from conftest import CONSORCIO, EMPRESA, NOMBRE_PERSONA, PERSONA, proceso

import config

controles = importlib.import_module("04_controles")
tablero = importlib.import_module("07_exportar_tablero")


def leer(tabla, columnas="*"):
    return duckdb.sql(f"SELECT {columnas} FROM '{(config.TABLERO / tabla).as_posix()}.parquet' ORDER BY ALL").fetchall()


@pytest.fixture
def exportado(mundo, procesos):
    mundo(procesos)
    controles.main()
    return tablero.exportar(tablero.conectar())


def test_ningun_ganador_es_identificable(exportado):
    volcado = " ".join(str(leer(r.stem)) for r in config.TABLERO.glob("*.parquet"))
    for prohibido in (PERSONA, PERSONA[2:10], NOMBRE_PERSONA, EMPRESA, "EMPRESA FICTICIA", CONSORCIO, "PN-", "CON-"):
        assert prohibido not in volcado


def test_adjudicaciones_sumadas_por_tipo(exportado):
    assert leer("resumen_adjudicacion", "tipo_ganador, adjudicaciones, monto_pen") == [
        ("Consorcio", 1, 500.0), ("Empresa", 1, 100.0), ("Persona natural", 1, 40.0)]


@pytest.mark.parametrize("estado, cerrado", [
    ("CONTRATADO", True), ("DESIERTO", True), ("NULO", True), ("ADJUDICADO", True),
    ("CONVOCADO", False), ("APELADO", False), ("RETROTRAIDO_POR_RESOLUCION", False), (None, False)])
def test_definicion_de_proceso_cerrado(mundo, estado, cerrado):
    p = proceso(1, estado=estado)
    p["tender"]["items"][0]["status"] = "active" if estado == "CONVOCADO" else "complete"
    mundo([p])
    with duckdb.connect(str(config.CANDIDATA), read_only=True) as con:
        assert con.execute("SELECT esta_cerrado FROM oro.fct_proceso").fetchall() == [(cerrado,)]


def test_un_item_abierto_deja_abierto_todo_el_proceso(mundo):
    p = proceso(1, estado="DESIERTO")
    p["tender"]["items"].append({**p["tender"]["items"][0], "id": "2", "status": "active", "statusDetails": "CONVOCADO"})
    mundo([p])
    with duckdb.connect(str(config.CANDIDATA), read_only=True) as con:
        assert con.execute("SELECT tiene_desierto, esta_cerrado FROM oro.fct_proceso").fetchall() == [(True, False)]
