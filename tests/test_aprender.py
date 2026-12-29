"""Fase 2 con datos inventados: que variables entran al modelo, como aprende y como se elige."""
import importlib
from datetime import date, timedelta

import duckdb
import pytest
from sklearn.decomposition import TruncatedSVD as SVD
from test_modelo import construir, proceso  # agrega modelo/ a la ruta

import aprender  # isort: skip
import metricas as m  # isort: skip

PROHIBIDAS = {"id", "id_entidad", "nomenclatura", "compra", "estado", "dia_conocido", "dia_version", "usa_version",
              "n_registros", "n_participantes", "ocid_resultado", "dia", "monto", "presupuesto", "tiene_proyecto"}


def compras_variadas(cambio=""):
    """300 compras inventadas en entrenamiento y 60 en validacion; las obras quedan desiertas mas veces."""
    casos = []
    for i in range(360):
        dia = date(2025, 8, 1) + timedelta(days=i % 60) if i < 300 else date(2026, 3, 1) + timedelta(days=i % 30)
        mal = i % 3 == 0 and i % 5 < 3
        casos.append(proceso(i, f"P{i}-1", dia, "DESIERTO" if mal else "CONTRATADO", aviso=dia + timedelta(days=15),
                             participantes=i % 7, entidad=f"E{i % 9}", version="2026-08-01"))
        casos[-1]["tender"]["description"] = "ejecucion de obra" if i % 3 == 0 else "compra de alimentos"
    con = construir(casos)
    if cambio:
        con.execute(cambio)
    return con


def test_solo_entran_las_variables_permitidas():
    permitidas = {c for g in aprender.PERMITIDAS.values() for c in g}
    assert not permitidas & PROHIBIDAS
    # Si alguien agrega una variable, esta lista tambien debe cambiar, a proposito
    assert permitidas == {
        "categoria", "procedimiento", "rubro", "departamento", "tipo_entidad", "numero", "n_items",
        "dias_consulta", "entidad_n", "entidad_desiertas", "rubro_n", "rubro_desiertas", "clase_n", "clase_desiertas",
        "provincia_n", "provincia_desiertas", "rubro_ganadores", "rubro_participantes", "rubro_recientes", "anterior_dias",
        "anterior_participantes", "tasa_general"}


@pytest.mark.parametrize("columna", ["estado", "n_participantes", "dia_conocido", "n_registros", "id_entidad"])
def test_nombrar_una_variable_prohibida_da_error(monkeypatch, columna):
    con = compras_variadas()
    monkeypatch.setitem(aprender.NUMEROS["aviso"], "trampa", f"len({columna}::VARCHAR)")
    with pytest.raises(duckdb.Error):
        aprender.periodos(con)


@pytest.mark.parametrize("modelo", list(aprender.GRILLA))
def test_el_modelo_aprende_se_repite_y_no_mira_el_resultado_propio(modelo, monkeypatch):
    monkeypatch.setattr(aprender, "TruncatedSVD", lambda n, random_state: SVD(2, random_state=random_state))
    ajuste = aprender.GRILLA[modelo][0]

    def riesgos(con):
        entrena, valida = aprender.periodos(con)
        assert (len(entrena["y"]), len(valida["y"])) == (300, 60)
        return aprender.entrenar(modelo, ajuste, "A+B+C", entrena)[0](valida), valida
    r, valida = riesgos(compras_variadas())
    assert (r == riesgos(compras_variadas())[0]).all()
    assert m.gini(aprender.como_filas(r, valida)) > 0.5
    # cambiar lo que paso con las evaluadas no cambia su riesgo
    otro = riesgos(compras_variadas("""UPDATE convocatoria
                                       SET estado = 'con proveedor', n_participantes = 99, n_registros = 7
                                       WHERE dia >= DATE '2026-03-01'"""))[0]
    assert (r == otro).all()


def test_gana_el_mas_simple_si_el_mejor_no_le_saca_ventaja_clara():
    elegir = importlib.import_module("05_elegir")
    y = [int(i % 4 == 0) for i in range(400)]
    entidades = [i // 4 for i in range(400)]
    buena = [(0.2 + 0.6 * v + (i % 7) / 100, v, 1) for i, v in enumerate(y)]
    casi = [(r - (0.7 if i == 40 else 0), v, 1) for i, (r, v, _) in enumerate(buena)]
    mala = [((i * 7919 % 400) / 400, v, 1) for i, v in enumerate(y)]
    assert elegir.elegir([{"n": "casi", "filas": casi}, {"n": "buena", "filas": buena}], entidades)["n"] == "casi"
    assert elegir.elegir([{"n": "mala", "filas": mala}, {"n": "buena", "filas": buena}], entidades)["n"] == "buena"
