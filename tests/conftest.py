"""Conexion compartida y registro de resultados para el reporte."""
import json
import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import config as c

RESULTADOS = []


@pytest.fixture(scope="session")
def con():
    if not c.BASE.exists():
        pytest.exit("Falta la base. Ejecuta src/03_plata_oro.py")
    con = duckdb.connect(config=c.LIMITES)
    con.execute(f"ATTACH '{c.BASE.as_posix()}' AS radar (READ_ONLY)")
    con.execute("USE radar")
    con.execute(f"""CREATE TEMP VIEW bronce AS SELECT * FROM
        read_parquet('{(c.BRONCE / "*.parquet").as_posix()}')""")
    yield con
    con.close()


@pytest.fixture
def anotar(request):
    """Guarda grupo, descripcion y numero de filas que incumplen."""
    def _anotar(grupo, descripcion, malas, total=None):
        request.node.user_properties.append(
            ("r", dict(grupo=grupo, descripcion=descripcion, malas=malas, total=total)))
    return _anotar


def pytest_runtest_logreport(report):
    if report.when == "call":
        datos = dict(report.user_properties).get("r", {})
        RESULTADOS.append({"prueba": report.nodeid.split("::")[-1], "estado": report.outcome, **datos})


def pytest_sessionfinish(session):
    # Solo una corrida completa actualiza el reporte (no "pytest -k algo").
    if RESULTADOS and not session.config.option.keyword and len(RESULTADOS) == session.testscollected:
        ruta = c.PROCESADO / "resultados_pruebas.json"
        ruta.write_text(json.dumps(RESULTADOS, indent=1, ensure_ascii=False), encoding="utf-8")
