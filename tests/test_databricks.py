"""Lo que se puede comprobar de Databricks sin conectarse: que se sube y como se define el job."""
import ast
import importlib
import json

import pytest

import config

bricks = importlib.import_module("08_databricks")
comparacion = importlib.import_module("10_comparar_databricks")


@pytest.fixture
def lote(tmp_path):
    for nombre in ("totales_esperados.json", "procesos_2026-02.jsonl.gz", "procesos_2026-01.jsonl.gz"):
        (tmp_path / nombre).write_text(nombre)
    return tmp_path


def test_los_totales_se_suben_al_final(lote):
    assert [a.name for a in bricks.archivos_a_subir(lote)] == [
        "procesos_2026-01.jsonl.gz", "procesos_2026-02.jsonl.gz", "totales_esperados.json"]


@pytest.mark.parametrize("intruso", ["hmac.key", "radar.duckdb", "oece_registro_2026.jsonl.gz"])
def test_un_archivo_ajeno_detiene_la_subida(lote, intruso):
    (lote / intruso).write_text("x")
    with pytest.raises(SystemExit):
        bricks.archivos_a_subir(lote)


def test_si_la_barrera_falla_no_se_sube_nada(monkeypatch):
    def barrera_falla():
        raise SystemExit("DETENIDO")
    monkeypatch.setattr(importlib.import_module("06_preparar_nube"), "main", barrera_falla)
    with pytest.raises(SystemExit):
        bricks.subir(None)  # sin cliente: si intentara subir, fallaria con otro error


def test_el_lote_depende_solo_del_contenido(lote, monkeypatch):
    monkeypatch.setattr(config, "fecha_recoleccion", lambda: __import__("datetime").date(2026, 10, 4))
    archivos = bricks.archivos_a_subir(lote)
    antes = bricks.nombre_lote(archivos)
    assert bricks.nombre_lote(archivos) == antes
    archivos[0].write_text("otro contenido")
    assert bricks.nombre_lote(archivos) != antes


def test_el_job_corre_en_orden_y_controla_antes_de_oro():
    job = bricks.definicion_job("/carpeta", "abc")
    claves = [t["task_key"] for t in job["tasks"]]
    assert claves == ["bronce", "plata", "controles_plata", "oro", "controles_oro"]
    for anterior, tarea in zip(claves, job["tasks"][1:], strict=False):
        assert [d["task_key"] for d in tarea["depends_on"]] == [anterior]
    assert "{" not in json.dumps(job).replace("{\"", "").replace("{}", "").replace("[{", "")  # sin marcadores pendientes
    for tarea in job["tasks"]:
        ruta = tarea.get("spark_python_task", {}).get("python_file") or tarea["sql_task"]["file"]["path"]
        assert (bricks.CODIGO / ruta.rsplit("/", 1)[1]).exists()


def test_los_scripts_de_la_nube_tienen_sintaxis_valida():
    for ruta in bricks.CODIGO.glob("*.py"):
        ast.parse(ruta.read_text(encoding="utf-8"))


def test_la_comparacion_detecta_diferencias_y_faltantes():
    assert comparacion.comparar({"a": 1, "b": 2.0}, {"a": 1, "b": 2.001}, 0.05) == []
    assert comparacion.comparar({"a": 1, "b": 2}, {"a": 2, "c": 5}, 0) == ["a", "b", "c"]


def test_las_filas_se_comparan_sin_redondear():
    local = comparacion.normalizar([("a", "b", "2026-01-01", 10070.925, 1)])
    assert local == comparacion.normalizar([["a", "b", "2026-01-01", "10070.925", "1"]])
    assert local != comparacion.normalizar([["a", "b", "2026-01-01", "10070.93", "1"]])
