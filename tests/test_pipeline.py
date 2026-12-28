"""El pipeline completo sobre datos inventados."""
import importlib
import json

import duckdb
import pytest
from conftest import CONSORCIO, EMPRESA, NOMBRE_PERSONA, PERSONA, proceso

import config

controles = importlib.import_module("04_controles")


def consultar(sql, base=None):
    with duckdb.connect(str(base or config.CANDIDATA), read_only=True) as con:
        return con.execute(sql).fetchall()


def test_solo_entran_los_procesos_de_2026(mundo, procesos):
    mundo(procesos)
    assert consultar("SELECT mes_origen, regla_mes, count(*) FROM plata.procesos GROUP BY ALL ORDER BY 1") == [
        ("2026-03", "inicio_convocatoria", 3), ("2026-05", "fecha_publicacion", 1)]


def test_varios_contratos_no_duplican_la_adjudicacion(mundo, procesos):
    mundo(procesos)
    assert consultar("""SELECT monto_adjudicado_pen, n_contratos, monto_contratado_pen
                        FROM oro.fct_adjudicacion WHERE ocid = 'ocds-prueba-1'""") == [(100.0, 2, 100.0)]


def test_dolares_a_soles_y_cero_a_nulo(mundo, procesos):
    mundo(procesos)
    assert consultar("SELECT monto_pen FROM plata.procesos ORDER BY ocid") == [(100.0,), (40.0,), (500.0,), (None,)]
    assert consultar("SELECT monto_pen FROM plata.adjudicaciones WHERE moneda = 'USD'") == [(40.0,)]


def test_tipos_de_proveedor(mundo, procesos):
    mundo(procesos)
    assert consultar("SELECT tipo_proveedor, es_consorcio, ruc, nombre FROM plata.proveedores ORDER BY 1") == [
        ("consorcio", True, None, "CONSORCIO FICTICIO"),
        ("empresa", False, EMPRESA, "EMPRESA FICTICIA S.A.C."),
        ("persona_natural", False, None, None)]
    assert consultar(f"SELECT count(*) FROM oro.dim_proveedor WHERE id_proveedor = 'CON-{CONSORCIO}'") == [(1,)]


def test_los_datos_de_personas_desaparecen_de_toda_la_base(mundo, procesos):
    procesos.append(proceso(6, descripcion="DEFENSA LEGAL A FAVOR DEL SR. OTRA PERSONA FICTICIA"))
    procesos.append(proceso(7, descripcion=f"HOMENAJE A {NOMBRE_PERSONA}"))  # participa en OTRO proceso
    mundo(procesos)
    tablas = consultar("SELECT schema_name || '.' || table_name FROM duckdb_tables() WHERE schema_name IN ('plata','oro')")
    volcado = " ".join(str(consultar(f"SELECT * FROM {t}")) for (t,) in tablas)
    for prohibido in (PERSONA, PERSONA[2:10], "FULANITO", "OTRA PERSONA"):
        assert prohibido not in volcado


def test_item_anulado_no_cuenta_como_vigente(mundo):
    mundo([proceso(1, EMPRESA, "EMPRESA FICTICIA S.A.C.", estado="NULO"), proceso(2, EMPRESA, "EMPRESA FICTICIA S.A.C.")])
    assert consultar("SELECT es_vigente FROM oro.fct_adjudicacion ORDER BY ocid") == [(False,), (True,)]


def test_ante_dos_versiones_queda_la_mas_reciente(mundo):
    vieja, nueva = proceso(1, monto=1.0), proceso(1, monto=2.0)
    nueva["date"] = "2026-05-01T00:00:00-05:00"
    mundo([nueva, vieja])
    assert consultar("SELECT monto FROM plata.procesos") == [(2.0,)]


def test_una_advertencia_se_reporta_y_no_detiene(mundo, procesos):
    procesos.append(proceso(8, EMPRESA, "EMPRESA FICTICIA S.A.C.", contratos=(100.0,), firma="2026-01-01"))
    mundo(procesos)
    controles.main()
    assert config.BASE.exists() and not config.CANDIDATA.exists()
    [r] = [r for r in controles.evaluar(config.BASE) if "se firma antes" in r["regla"]]
    assert (r["malas"], r["original"], r["estado"]) == (1, 1, "advertencia")


@pytest.mark.parametrize("danio", [
    "INSERT INTO oro.fct_proceso SELECT * FROM oro.fct_proceso LIMIT 1",           # clave duplicada
    "DELETE FROM plata.items WHERE ocid = 'ocds-prueba-3'",                         # ya no concilia
    f"UPDATE plata.items SET descripcion = 'RUC {PERSONA}' WHERE ocid = 'ocds-prueba-3'",  # dato personal
    "UPDATE plata.items SET codigo_cubso = NULL",                                   # incoherencia NUESTRA
])
def test_un_error_impide_publicar(mundo, procesos, danio):
    mundo(procesos)
    with duckdb.connect(str(config.CANDIDATA)) as con:
        con.execute(danio)
    with pytest.raises(SystemExit):
        controles.main()
    assert not config.BASE.exists()


@pytest.mark.parametrize("modificado, dia", [
    ("Sun, 04 Oct 2026 13:58:49 GMT", "2026-10-04"),
    ("Mon, 05 Oct 2026 02:00:00 GMT", "2026-10-04"),   # en Lima todavia es el dia 4
])
def test_la_fecha_de_recoleccion_sale_del_manifiesto(mundo, procesos, modificado, dia):
    mundo(procesos)
    config.MANIFIESTO.write_text(json.dumps({"oece_registro_2026.jsonl.gz": {"modificado_en_origen": modificado}}))
    assert config.fecha_recoleccion().isoformat() == dia


@pytest.mark.parametrize("modificado, futuros", [("Sun, 01 Mar 2026 12:00:00 GMT", 2), ("Fri, 01 May 2026 12:00:00 GMT", 0)])
def test_el_control_de_firmas_futuras_usa_esa_fecha(mundo, procesos, modificado, futuros):
    mundo(procesos)  # los dos contratos se firman el 20 de marzo
    config.MANIFIESTO.write_text(json.dumps({"oece_registro_2026.jsonl.gz": {"modificado_en_origen": modificado}}))
    [r] = [r for r in controles.evaluar(config.CANDIDATA) if "después de la recolección" in r["regla"]]
    assert (r["malas"], r["original"]) == (futuros, futuros)


def test_sin_fecha_en_el_manifiesto_se_detiene(mundo, procesos):
    mundo(procesos)
    config.MANIFIESTO.write_text("{}")
    with pytest.raises(SystemExit):
        config.fecha_recoleccion()


def test_el_reporte_se_detiene_si_una_frase_deja_de_ser_cierta():
    reporte = importlib.import_module("05_reporte")
    reporte.exigir(True, "cierta")
    with pytest.raises(SystemExit, match="ya no es cierta"):
        reporte.exigir(False, "falsa")
