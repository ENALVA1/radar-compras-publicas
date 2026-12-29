"""Metricas para comparar riesgos predichos con lo que paso. Solo Python, para poder leer cada formula.

Todas reciben filas (riesgo, desierta, peso). El peso es 1, salvo en el remuestreo por entidad.
Las convocatorias con el mismo riesgo se tratan en bloque: el orden en que aparezcan no cambia el resultado.
"""
import random
from itertools import groupby


def bloques(filas):
    """De mayor a menor riesgo: (riesgo, peso total, peso de las desiertas) de cada grupo de empatadas."""
    for riesgo, grupo in groupby(sorted(filas, key=lambda f: -f[0]), key=lambda f: f[0]):
        g = list(grupo)
        yield riesgo, sum(p for _, _, p in g), sum(p for _, y, p in g if y)


def precision_arriba(filas, parte=0.10):
    """De la parte con mayor riesgo, que proporcion quedo desierta. En un empate cuenta la tasa del bloque."""
    cupo = falta = parte * sum(p for _, _, p in filas)
    aciertos = 0.0
    for _, peso, desiertas in bloques(filas):
        toma = min(peso, falta)
        aciertos += toma * desiertas / peso if peso else 0
        falta -= toma
        if falta <= 0:
            break
    return aciertos / cupo


def pr_auc(filas):
    """Precision media al ir bajando por la lista. Una lista al azar da la tasa de desiertas."""
    total = sum(p for _, y, p in filas if y)
    vistas = halladas = area = 0.0
    for _, peso, desiertas in bloques(filas):
        vistas, halladas = vistas + peso, halladas + desiertas
        area += desiertas / total * halladas / vistas if vistas else 0
    return area


def gini(filas):
    """2 x AUC - 1. Cero es ordenar al azar y uno es ordenar perfecto."""
    malas = sum(p for _, y, p in filas if y)
    buenas = sum(p for _, _, p in filas) - malas
    debajo, pares = buenas, 0.0
    for _, peso, desiertas in bloques(filas):
        b = peso - desiertas
        debajo -= b
        pares += desiertas * (debajo + b / 2)
    return 2 * pares / (malas * buenas) - 1


def calibracion(filas):
    """Desiertas observadas entre desiertas esperadas. Uno es perfecto; 1.2 es que hubo 20 % mas."""
    return sum(p for _, y, p in filas if y) / sum(r * p for r, _, p in filas)


def brier(filas):
    return sum(p * (r - y) ** 2 for r, y, p in filas) / sum(p for _, _, p in filas)


def intervalo(filas, entidades, metrica, veces=300, semilla=7):
    """Intervalo del 95 % remuestreando ENTIDADES completas: las compras de una misma entidad se parecen."""
    azar = random.Random(semilla)
    distintas = sorted(set(entidades))
    valores = []
    for _ in range(veces):
        peso = dict.fromkeys(distintas, 0)
        for e in azar.choices(distintas, k=len(distintas)):
            peso[e] += 1
        valores.append(metrica([(r, y, peso[e]) for (r, y, _), e in zip(filas, entidades, strict=True) if peso[e]]))
    valores.sort()
    return valores[int(veces * 0.025)], valores[int(veces * 0.975) - 1]
