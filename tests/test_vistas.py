"""La base del asistente, con compras inventadas."""
import importlib
import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "asistente"))
vistas = importlib.import_module("02_vistas")

ORO = """
CREATE SCHEMA oro;
CREATE TABLE oro.dim_entidad AS SELECT * FROM (VALUES
    ('E1', 'RUC-UNO', 'Municipalidad Inventada', 'LIMA', 'LIMA', 'X'),
    ('E2', 'RUC-DOS', 'Hospital Inventado', 'PUNO', 'PUNO', 'Y'))
    t(id_entidad, ruc, nombre, departamento, provincia, distrito);
CREATE TABLE oro.dim_procedimiento AS SELECT 1 AS id_procedimiento, 'Licitación' AS procedimiento, 'goods' AS categoria;
CREATE TABLE oro.dim_proveedor AS SELECT 'P1' AS id_proveedor, 'empresa' AS tipo_proveedor, 'Empresa Inventada' AS nombre;
CREATE TABLE oro.fct_proceso AS SELECT 'o' || i AS ocid, 'E' || (1 + i % 2) AS id_entidad, 1 AS id_procedimiento,
    DATE '2026-03-01' AS fecha_publicacion, 100.0 * i AS monto_pen, 3 AS n_participantes_publicados, 1 AS n_items,
    (i = 1)::INT AS n_items_desiertos, i = 1 AS tiene_desierto, i < 4 AS esta_cerrado FROM range(1, 5) t(i);
CREATE TABLE oro.fct_item AS SELECT ocid, id_entidad, id_procedimiento, fecha_publicacion,
    '{rubro}' AS rubro_cubso, monto_pen,
    CASE WHEN tiene_desierto THEN 'DESIERTO' WHEN esta_cerrado THEN 'CONTRATADO' ELSE 'CONVOCADO' END AS estado,
    tiene_desierto AS es_desierto FROM oro.fct_proceso;
CREATE TABLE oro.fct_adjudicacion AS SELECT id_entidad, id_procedimiento, 'P1' AS id_proveedor,
    DATE '2026-04-01' AS fecha_adjudicacion, monto_pen AS monto_adjudicado_pen, ocid <> 'o3' AS es_vigente
    FROM oro.fct_proceso WHERE ocid IN ('o2', 'o3');
"""


def preparar(carpeta, rubro="CEMENTO"):
    radar = carpeta / "radar.duckdb"
    with duckdb.connect(str(radar)) as con:
        con.execute(ORO.replace("{rubro}", rubro))
    return radar, carpeta / "asistente" / "asistente.duckdb"


def test_solo_quedan_columnas_permitidas_y_los_totales_coinciden(tmp_path):
    radar, base = preparar(tmp_path)
    vistas.crear(radar, base)
    with duckdb.connect(str(base), read_only=True) as con:
        tasa = con.execute("SELECT 100.0 * avg(desierto::INT) FROM procesos WHERE cerrado").fetchone()[0]
        assert tasa == pytest.approx(100 / 3)
        assert con.execute("SELECT sum(monto_adjudicado_soles) FROM adjudicaciones WHERE vigente").fetchone()[0] == 200
        assert con.execute("SELECT count(DISTINCT entidad), count(*) FILTER (NOT cerrado) FROM items").fetchone() == (2, 1)
        todo = str([con.execute(f"FROM {t}").fetchall() for t in vistas.PERMITIDAS])
    assert not any(x in todo for x in ("Inventad", "RUC-UNO", "'E1'", "'o1'", "'P1'"))


@pytest.mark.parametrize("rubro", ["PAGO A " + "4567" "8912", "RUC " + "10" + "456789123", "a" + "@b.pe"])
def test_no_crea_la_base_si_un_texto_parece_un_documento(tmp_path, rubro):
    radar, base = preparar(tmp_path, rubro)
    with pytest.raises(SystemExit, match="DNI"):
        vistas.crear(radar, base)
    assert not base.exists()
