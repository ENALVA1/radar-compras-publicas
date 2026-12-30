"""Las preguntas de desarrollo y sus comprobaciones, sin la norma ni los datos reales."""
import importlib
import re
import sys
from collections import Counter
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "asistente"))
preguntas = importlib.import_module("03_preguntas")

REGLA = {"tipo": "articulo", "norma": "Ley", "numero": "1", "texto": "Se juega con dos dados."}


def test_estan_las_60_y_cada_una_trae_lo_necesario():
    todas = preguntas.leer()
    assert Counter(p["tipo"] for p in todas) == preguntas.CUANTAS
    assert len({p["pregunta"] for p in todas}) == len({p["id"] for p in todas}) == 60
    pide = {"norma": {"articulos", "respuesta", "claves", "evidencia"}, "datos": {"sql", "valor"}, "rechazo": {"motivo"}}
    pide["mixta"] = pide["norma"] | pide["datos"]
    assert all(pide[p["tipo"]] <= p.keys() for p in todas)


def test_las_consultas_respetan_las_reglas_del_diccionario():
    for p in preguntas.leer():
        sql = p.get("sql", "")
        if "avg(desierto" in sql:
            assert re.search(r"WHERE cerrado\b", sql), p["id"]
        if "sum(monto_adjudicado" in sql or "median(monto_adjudicado" in sql:
            assert re.search(r"WHERE vigente\b", sql), p["id"]


def test_avisa_si_la_frase_o_el_valor_no_coinciden():
    bien = {"id": "A", "articulos": ["Ley 1"], "evidencia": "dos dados", "sql": "SELECT 2.0", "valor": [2.0]}
    mal = bien | {"id": "B", "evidencia": "tres dados", "valor": [3.0]}
    otra = bien | {"id": "C", "articulos": ["Ley 9"]}
    assert [m[0] for m in preguntas.revisar_norma([bien, mal, otra], [REGLA])] == ["B", "C"]
    with duckdb.connect() as con:
        assert [m[0] for m in preguntas.revisar_datos([bien, mal], con)] == ["B"]
