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
CREATE SCHEMA plata;
CREATE TABLE oro.dim_entidad AS SELECT * FROM (VALUES
    ('E1', 'RUC-UNO', 'Municipalidad Inventada', 'LIMA', 'LIMA', 'X'),
    ('E2', 'RUC-DOS', 'Hospital Inventado', 'PUNO', 'PUNO', 'Y'))
    t(id_entidad, ruc, nombre, departamento, provincia, distrito);
CREATE TABLE oro.dim_procedimiento AS SELECT 1 AS id_procedimiento, 'Licitación' AS procedimiento, 'goods' AS categoria;
CREATE TABLE oro.dim_proveedor AS SELECT 'P1' AS id_proveedor, 'empresa' AS tipo_proveedor, 'Empresa Inventada' AS nombre;
CREATE TABLE oro.fct_proceso AS SELECT 'o' || i AS ocid, 'E' || (1 + i % 2) AS id_entidad, 1 AS id_procedimiento,
    DATE '2026-03-01' AS fecha_publicacion, '2026-02' AS mes_origen,
    i < 4 AS monto_informado, 100.0 * i AS monto_pen, 3 AS n_participantes_publicados, 1 AS n_items,
    (i = 1)::INT AS n_items_desiertos, i = 1 AS tiene_desierto, i < 4 AS esta_cerrado FROM range(1, 5) t(i);
CREATE TABLE plata.procesos AS SELECT ocid, DATE '2026-05-01' AS fecha_actualizacion,
    CASE WHEN ocid = 'o2' THEN 'LP-9-2026-X-2' ELSE 'LP-9-2026-X-1' END AS nomenclatura FROM oro.fct_proceso;
CREATE TABLE oro.fct_item AS SELECT ocid, '15' AS codigo_cubso,
    id_entidad, id_procedimiento, fecha_publicacion,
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
    vistas.crear(radar, base, [("procesos", 4, "count(*) FROM procesos")])
    with duckdb.connect(str(base), read_only=True) as con:
        tasa = con.execute("SELECT 100.0 * avg(desierto::INT) FROM procesos WHERE cerrado").fetchone()[0]
        assert tasa == pytest.approx(100 / 3)
        assert con.execute("SELECT sum(monto_adjudicado_soles) FROM adjudicaciones WHERE vigente").fetchone()[0] == 200
        assert con.execute("SELECT count(DISTINCT entidad), count(*) FILTER (NOT cerrado) FROM items").fetchone() == (2, 1)
        # o1 y o3 son dos registros de la misma primera convocatoria: solo cuenta uno
        sql = "SELECT numero_convocatoria, count(*), count(*) FILTER (registro_unico) FROM procesos GROUP BY 1 ORDER BY 1"
        assert con.execute(sql).fetchall() == [(1, 3, 2), (2, 1, 1)]
        assert con.execute("SELECT DISTINCT mes, grupo FROM items").fetchall() == [("2026-02", "Combustibles y lubricantes")]
        todo = str([con.execute(f"FROM {t}").fetchall() for t in vistas.PERMITIDAS])
    assert not any(x in todo for x in ("Inventad", "RUC-UNO", "'E1'", "'o1'", "'P1'"))


def test_no_crea_la_base_si_contradice_lo_publicado(tmp_path):
    radar, base = preparar(tmp_path)
    with pytest.raises(SystemExit, match="publicado 5, aqui 4"):
        vistas.crear(radar, base, [("procesos", 5, "count(*) FROM procesos")])
    assert not base.exists()


@pytest.mark.parametrize("rubro", ["PAGO A " + "4567" "8912", "RUC " + "10" + "456789123", "a" + "@b.pe"])
def test_no_crea_la_base_si_un_texto_parece_un_documento(tmp_path, rubro):
    radar, base = preparar(tmp_path, rubro)
    with pytest.raises(SystemExit, match="DNI"):
        vistas.crear(radar, base, [])
    assert not base.exists()
