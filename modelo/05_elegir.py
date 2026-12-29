"""Compara reglas y modelos en validacion y elige uno. No abre la prueba (mayo y junio) ni el examen final.

Uso:  python -I modelo/05_elegir.py   (despues de modelo/03_convocatorias.py; cerca de un minuto)

Como se elige, escrito antes de la primera corrida:
  1. En cada grupo de variables y modelo, el ajuste de la grilla con mejor PR-AUC en validacion.
  2. Entre los seis, el de mejor PR-AUC es el "mejor".
  3. Gana el MAS SIMPLE que no pierda con claridad frente al mejor: el intervalo del 95 % de la diferencia
     contiene al cero. Orden de simple a complejo: menos variables primero y, a igual grupo, la logistica.
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import aprender as a
import duckdb
import metricas as m
from reglas import todas

import config as c

ELEGIDO = AQUI / "elegido.json"
RESULTADOS = c.RAIZ / "data" / "modelo" / "seleccion.json"
METRICAS = {"precision": m.precision_arriba, "pr_auc": m.pr_auc, "gini": m.gini, "calibracion": m.calibracion}


def candidatos(entrena, valida):
    """El mejor ajuste de cada grupo y modelo, en orden de simple a complejo."""
    mejores = []
    for grupo, partes in a.GRUPOS.items():
        matriz = a.Matriz(entrena, partes)
        for modelo, ajustes in a.GRILLA.items():
            pruebas = []
            for ajuste in ajustes:
                riesgo = a.entrenar(modelo, ajuste, grupo, entrena, matriz)[0]
                filas = a.como_filas(riesgo(valida), valida)
                pruebas.append((m.pr_auc(filas), ajuste, filas))
            _, ajuste, filas = max(pruebas, key=lambda p: p[0])
            mejores.append({"grupo": grupo, "modelo": modelo, "ajuste": ajuste, "filas": filas,
                            "grilla": [(p[1], round(p[0], 4)) for p in pruebas]})
    return mejores


def elegir(mejores, entidades):
    ganador = max(mejores, key=lambda x: m.pr_auc(x["filas"]))
    for x in mejores:
        if x is ganador or m.intervalo(ganador["filas"], entidades, m.pr_auc, contra=x["filas"])[0] <= 0:
            return x


def medir(filas, entidades, referencias):
    """Cada metrica con su intervalo, y la diferencia frente a la mejor regla de esa metrica."""
    r = {n: (f(filas), *m.intervalo(filas, entidades, f)) for n, f in METRICAS.items()}
    for n in ("precision", "pr_auc"):
        regla = referencias[n]
        r[f"dif_{n}"] = (METRICAS[n](filas) - METRICAS[n](regla),
                         *m.intervalo(filas, entidades, METRICAS[n], contra=regla))
    return r


def main():
    with duckdb.connect(str(c.RAIZ / "data" / "modelo" / "base.duckdb"), read_only=True, config=c.LIMITES) as con:
        entrena, valida = a.periodos(con)
        reglas = {n: [x[:3] for x in f] for n, f in todas(con).items()}
    referencias = {n: max(reglas.values(), key=METRICAS[n]) for n in ("precision", "pr_auc")}
    mejores = candidatos(entrena, valida)
    ganador = elegir(mejores, valida["entidad"])
    tabla = [{"nombre": n, **medir(f, valida["entidad"], referencias)} for n, f in reglas.items()]
    tabla += [{"nombre": f"{x['grupo']}, {x['modelo']}", "ajuste": x["ajuste"], "grilla": x["grilla"],
               **medir(x["filas"], valida["entidad"], referencias)} for x in mejores]
    RESULTADOS.write_text(json.dumps(tabla, ensure_ascii=False, indent=1), encoding="utf-8")
    ELEGIDO.write_text(json.dumps({k: ganador[k] for k in ("grupo", "modelo", "ajuste")}, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8", newline="\n")
    print(len(entrena["y"]), "filas para aprender,", len(valida["y"]), "para validar")
    for t in tabla:
        print(t["nombre"], *(f"{n} {t[n][0]:.3f} ({t[n][1]:.3f} a {t[n][2]:.3f})" for n in t
                             if n not in ("nombre", "ajuste", "grilla")), t.get("grilla", ""), sep=" | ")
    print("ELEGIDO:", ganador["grupo"], ganador["modelo"], ganador["ajuste"])


if __name__ == "__main__":
    main()
