"""Metricas para comparar riesgos predichos con lo que paso. Cada formula cabe en pocas lineas de numpy.

Todas reciben filas (riesgo, desierta, peso). El peso es 1, salvo en el remuestreo por entidad.
Las convocatorias con el mismo riesgo se tratan en bloque: el orden en que aparezcan no cambia el resultado.
"""
import random

import numpy as np


def bloques(filas):
    """De mayor a menor riesgo: peso total y peso de las desiertas de cada grupo de empatadas."""
    f = np.asarray(filas, dtype=float)
    f = f[np.argsort(-f[:, 0], kind="stable")]
    inicio = np.flatnonzero(np.r_[True, np.diff(f[:, 0]) != 0])
    peso, malas = np.add.reduceat(f[:, 2], inicio), np.add.reduceat(f[:, 1] * f[:, 2], inicio)
    return peso[peso > 0], malas[peso > 0]


def precision_arriba(filas, parte=0.10):
    """De la parte con mayor riesgo, que proporcion quedo desierta. En un empate cuenta la tasa del bloque."""
    peso, malas = bloques(filas)
    cupo = parte * peso.sum()
    antes = np.cumsum(peso) - peso
    toma = np.clip(cupo - antes, 0, peso)
    return float((toma * malas / peso).sum() / cupo)


def pr_auc(filas):
    """Precision media al ir bajando por la lista. Una lista al azar da la tasa de desiertas."""
    peso, malas = bloques(filas)
    return float((malas * np.cumsum(malas) / np.cumsum(peso)).sum() / malas.sum())


def gini(filas):
    """2 x AUC - 1. Cero es ordenar al azar y uno es ordenar perfecto."""
    peso, malas = bloques(filas)
    buenas = peso - malas
    debajo = buenas.sum() - np.cumsum(buenas)
    return float(2 * (malas * (debajo + buenas / 2)).sum() / (malas.sum() * buenas.sum()) - 1)


def calibracion(filas):
    """Desiertas observadas entre desiertas esperadas. Uno es perfecto; 1.2 es que hubo 20 % mas."""
    r, y, p = np.asarray(filas, dtype=float).T
    return float((y * p).sum() / (r * p).sum())


def brier(filas):
    r, y, p = np.asarray(filas, dtype=float).T
    return float((p * (r - y) ** 2).sum() / p.sum())


def intervalo(filas, entidades, metrica, contra=None, veces=300, semilla=7):
    """Intervalo del 95 % remuestreando ENTIDADES completas: las compras de una misma entidad se parecen.

    Con `contra` (otra prediccion de las mismas convocatorias) da el intervalo de la diferencia: en cada
    remuestreo las dos se miden con las mismas entidades.
    """
    azar = random.Random(semilla)
    distintas = sorted(set(entidades))
    lugar = {e: i for i, e in enumerate(distintas)}
    cual = np.array([lugar[e] for e in entidades])
    f = np.array(filas, dtype=float)
    g = None if contra is None else np.array(contra, dtype=float)
    valores = []
    for _ in range(veces):
        elegidas = azar.choices(range(len(distintas)), k=len(distintas))
        f[:, 2] = np.bincount(elegidas, minlength=len(distintas))[cual]
        valor = metrica(f)
        if g is not None:
            g[:, 2] = f[:, 2]
            valor -= metrica(g)
        valores.append(valor)
    valores.sort()
    return valores[int(veces * 0.025)], valores[int(veces * 0.975) - 1]
