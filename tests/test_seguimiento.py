"""Seguimiento, ejemplo y ficha, con datos inventados."""
import importlib
import xml.etree.ElementTree as ET

import numpy as np
import pytest
from sklearn.decomposition import TruncatedSVD as SVD
from test_aprender import compras_variadas
from test_examen import mundo, portal  # noqa: F401  (mundo es un fixture)

import aprender  # isort: skip
import reglas  # isort: skip

seguimiento, ejemplo, ficha = (importlib.import_module(n) for n in ("10_seguimiento", "11_ejemplo", "12_ficha"))


def mes(psi=0.0, calibracion=1.0, precision=0.4, regla=0.3):
    return {"psi": psi, "calibracion": calibracion, "precision": precision, "regla": regla}


def test_las_tres_reglas_de_aviso():
    assert seguimiento.alertas([mes(), mes(psi=0.26), mes(precision=0.2)]) == [
        [], ["revisar los datos"], ["dejar de usarlo"]]
    # recalibrar exige dos meses SEGUIDOS fuera de rango
    assert seguimiento.alertas([mes(calibracion=0.8), mes(), mes(calibracion=1.2), mes(calibracion=0.89)]) == [
        [], [], [], ["recalibrar"]]
    assert seguimiento.alertas([mes(calibracion=0.8), mes(calibracion=None, precision=None)]) == [[], []]


@pytest.mark.parametrize(("cual", "resuelto", "abierto", "sale"), [
    ("2026-06", 90, False, True), ("2026-06", 89.9, True, False), ("2026-08", 100, False, False),
    ("2026-08", 95, True, True)])
def test_de_agosto_en_adelante_no_se_evalua_con_el_examen_cerrado(cual, resuelto, abierto, sale):
    assert seguimiento.se_puede_evaluar(cual, resuelto, abierto) == sale


def test_la_regla_es_la_misma_de_la_prueba():
    con = compras_variadas("UPDATE convocatoria SET n_items = 1 + (epoch(dia) / 86400)::BIGINT % 6")
    mia = seguimiento.regla(con, reglas.aprende(), reglas.VALIDA)
    assert mia == [f[:3] for f in reglas.predecir(con, reglas.REGLAS[reglas.MEJOR_PRECISION])]


def test_los_aportes_suman_el_riesgo(monkeypatch):
    monkeypatch.setattr(aprender, "TruncatedSVD", lambda n, random_state: SVD(2, random_state=random_state))
    entrena, valida = aprender.periodos(compras_variadas())
    riesgo, ajustado, matriz = aprender.entrenar("LightGBM", aprender.GRILLA["LightGBM"][0], "A+B+C", entrena)
    una = {n: v[:1] for n, v in valida.items()}
    partida, aportes = ejemplo.razones(ajustado, matriz, una)
    assert ejemplo.riesgo_de(partida + sum(aportes.values())) == pytest.approx(riesgo(una)[0])
    assert set(aportes) <= {*aprender.CATEGORIAS, *matriz.numeros, "texto"} and np.abs(list(aportes.values())).max() > 0


def test_monto_en_las_dos_copias(mundo, monkeypatch, tmp_path):  # noqa: F811
    con, despues = mundo
    con.execute("UPDATE registro SET monto = 0 WHERE ocid > 'prueba-349'")
    ficha.examen.congelar(con)
    portal(ficha.examen.PORTAL, despues)
    llaves = [ficha.examen.llave(f) for f in ficha.examen.leer_csv(ficha.examen.SIN_RESOLVER)]
    assert len(llaves) == 40 and ficha.con_monto(con, llaves) == 25  # quedan con monto 10 de las 40
    assert ficha.con_monto(ficha.examen.segunda_copia(), llaves) == 100


def test_el_grafico_es_valido_y_las_barras_siguen_a_los_datos():
    def parte(x):
        return {"convocatorias": 1000, "tasa": x / 2, "modelo": {"precision": [x, x - 0.03, x + 0.03]},
                "regla_precision": {"precision": [x - 0.1, x - 0.13, x - 0.07]}, "mejor_regla_aqui": {"precision": x - 0.08}}
    svg = ET.fromstring(ficha.grafico(*({"total": parte(x), "un_item": parte(x - 0.1)} for x in (0.5, 0.3))))
    textos = ["".join(t.itertext()) for t in svg.iter("{http://www.w3.org/2000/svg}text")]
    assert {"50", "40", "25", "30", "20", "15", "(47 a 53)", "(27 a 33)"} <= set(textos)
    assert "Solo con compras de un ítem: 40 frente a 30 en la prueba, y 20 frente a 10 en el examen." in textos
    assert any(t.endswith("la mejor llegó a 42 y a 22.") for t in textos)
    anchos = [float(p.get("d").split("h")[1].split("a")[0]) for p in svg.iter("{http://www.w3.org/2000/svg}path")]
    assert anchos == pytest.approx([430 * x - 4 for x in (0.5, 0.4, 0.25, 0.3, 0.2, 0.15)], abs=0.06)
    # Los intervalos ocupan unos 60 puntos y deben caber en el ancho de 900
    intervalos = [float(t.get("x")) for t in svg.iter("{http://www.w3.org/2000/svg}text") if t.text.startswith("(")]
    assert len(intervalos) == 4 and max(intervalos) + 60 < 890
