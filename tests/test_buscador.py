"""El buscador, con una norma inventada y un modelo falso: no usa claves ni internet."""
import importlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "asistente"))
b = importlib.import_module("04_buscador")


def articulo(numero, texto, nombre="Regla"):
    return {"norma": "Ley", "tipo": "articulo", "numero": numero, "nombre": nombre, "titulo": "", "texto": texto}


def test_las_raices_ignoran_tildes_plurales_y_palabras_vacias():
    assert b.raices("Los Contratos públicos") == b.raices("contrato PUBLICO")


def test_parte_los_textos_largos_sin_perder_letras():
    largo = "\n".join(["a" * 1000, "b" * 1000, "c" * 4000])
    partes = b.fragmentos([articulo("1", largo), articulo("2", "breve")])
    assert [c for c, _ in partes] == ["Ley 1"] * 5 + ["Ley 2"]
    assert sum(t.count("a" * 1000) + t.count("b" * 1000) for _, t in partes) == 2
    assert sum(t.split("\n", 1)[1].count("c") for _, t in partes) == 4000


def test_palabras_encuentra_el_articulo_y_mezcla_premia_el_acuerdo():
    claves = ["Ley 1", "Ley 2", "Ley 3"]
    textos = ["El dado tiene seis caras", "La ficha roja empieza", "El tablero es de madera"]
    puntos = b.Palabras(textos).puntos("¿Qué ficha empieza?")
    assert b.ordenar(claves, puntos)[0] == "Ley 2"
    assert b.mezclar(["x", "y", "z"], ["w", "y", "x"])[0] == "x"


def test_no_vuelve_a_pedir_lo_guardado(tmp_path):
    pedidos = []

    def modelo_falso(textos):
        pedidos.extend(textos)
        return [[len(t), 1.0] for t in textos]

    cache = tmp_path / "v.npz"
    antes = b.vectores(["uno", "cuatro", "uno"], modelo_falso, cache)
    despues = b.vectores(["cuatro", "uno"], modelo_falso, cache)
    assert sorted(pedidos) == ["cuatro", "uno"]
    assert np.allclose(np.linalg.norm(antes, axis=1), 1) and np.allclose(antes[0], despues[1])


def test_las_medidas():
    assert b.medir([1, 2, 10]) == {
        "entre_los_5_primeros": 2, "entre_los_10_primeros": 3, "entre_los_20_primeros": 3, "preguntas": 3, "mrr": 0.533}
    assert b.intervalo([9, 9, 9], [1, 1, 1]) == [100.0, 100.0, 100.0]
