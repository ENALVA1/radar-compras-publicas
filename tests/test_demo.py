"""La demostracion: lo que muestra y su modo sin conexion. No usa claves ni internet, ni abre ninguna ventana."""
import json
import sys
from pathlib import Path

import duckdb
import pytest

AQUI = Path(__file__).resolve().parent.parent / "asistente"
sys.path.insert(0, str(AQUI))
import demo

GUARDADAS = json.loads(demo.GUARDADAS.read_text(encoding="utf-8"))


def test_de_la_traza_a_lo_que_se_muestra(tmp_path):
    base, sql = tmp_path / "a.duckdb", "SELECT departamento, count(*) AS n FROM procesos GROUP BY 1"
    with duckdb.connect(str(base)) as con:
        con.execute("CREATE TABLE procesos AS SELECT 'LIMA' AS departamento FROM range(1500)")
    traza = {"pregunta": "¿?", "segundos": 2.0, "tokens": 900, "final": {
        "respuesta": "Son 1,500.", "no_se": False, "consultas": [sql, sql],
        "citas": [{"norma": "Ley", "articulo": "DCF 2", "frase": "una frase"}]}, "pasos": [
        {"herramienta": "buscar_norma", "pedido": {"consulta": "plazo"}, "resultado": "x"},
        {"herramienta": "responder", "pedido": {}, "resultado": "No paso"}, {"herramienta": "responder", "pedido": {}}]}
    v = demo.vista(traza, {"Ley DCF2": "Ley, disposición complementaria final 2"}, base)
    assert v["tablas"] == [{"sql": sql, "columnas": ["departamento", "n"], "filas": [["LIMA", "1,500"]]}]
    assert v["citas"][0]["lugar"] == "Ley, disposición complementaria final 2"
    assert v["pasos"][0] == 'Buscó en la norma "plazo"' and "la rechazó" in v["pasos"][1]
    assert v["pasos"][2] == "Escribió su respuesta"


def test_estan_guardados_los_cuatro_ejemplos():
    assert [x["pregunta"] for x in GUARDADAS["respuestas"]] == list(demo.EJEMPLOS.values())
    norma, datos, ambas, rechazo = GUARDADAS["respuestas"]
    assert norma["citas"] and datos["tablas"] and ambas["citas"] and ambas["tablas"]
    assert rechazo["no_se"] and not rechazo["citas"] and not rechazo["tablas"]


def test_la_fecha_se_lee_bien():
    assert demo.fecha_larga("2026-12-29") == "29 de diciembre de 2026"


def test_la_pagina_sin_conexion(monkeypatch):
    pytest.importorskip("streamlit")  # va en otro entorno: requirements-demo.txt
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("RADAR_DEMO", "guardada")
    p = AppTest.from_file(str(AQUI / "demo.py"), default_timeout=60).run()
    assert not p.exception and p.text_input[0].disabled
    ejemplos = [b for b in p.button if b.label in demo.EJEMPLOS]
    for n, v in enumerate(GUARDADAS["respuestas"]):
        ejemplos[n].click().run()
        ejemplos = [b for b in p.button if b.label in demo.EJEMPLOS]
        assert not p.exception and p.subheader[0].value == v["pregunta"]
        assert (p.warning if v["no_se"] else p.success)[0].value.startswith(v["respuesta"][:30])
        assert [c.value for c in p.code] == [t["sql"] for t in v["tablas"]]
        assert all(any(c["frase"] in x.value and c["lugar"] in x.value for x in p.markdown) for c in v["citas"])
        aviso, detalle = p.caption[0].value, p.caption[-1].value  # los avisos siguen a la vista con cada respuesta
        assert f"Respuestas guardadas del {demo.fecha_larga(GUARDADAS['fecha'])}" in aviso
        assert "no asesoría legal" in aviso and "21 de octubre de 2026" in aviso
        assert v["pasos"][-1] in detalle and f"{v['tokens']:,} tokens" in detalle
