"""Somete al modelo elegido a pruebas que deberia fallar si hubiera trampa. Solo entrenamiento y validacion.

Uso:  python -I modelo/06_comprobar.py   (despues de modelo/05_elegir.py; cerca de un minuto)
"""
import importlib
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import aprender as a
import duckdb
import metricas as m
import numpy as np
from reglas import VALIDA, aprende, entre, todas

import config as c

armar = importlib.import_module("03_convocatorias")
CARPETA = c.RAIZ / "data" / "modelo"
DIA = "2026-03-02"
LARGOS = ("Licitación Pública", "Concurso Público de Servicios", "Concurso Público para Consultoría")
# Palabras que solo se escribirian despues de conocer el resultado
DESPUES = re.compile(r"desiert|nulid|\bnul[oa]\b|cancelad|adjudicad|retrotra|buena pro|consentid|resuelt")
elegido = json.loads((AQUI / "elegido.json").read_text(encoding="utf-8"))
MODELO, AJUSTE, GRUPO = elegido["modelo"], elegido["ajuste"], elegido["grupo"]


def abrir():
    return duckdb.connect(str(CARPETA / "base.duckdb"), read_only=True, config=c.LIMITES)


def mundo(cambio, despues=None):
    """Copia en memoria con un cambio en los resultados y los historiales recalculados."""
    otra = duckdb.connect(config=c.LIMITES)
    with abrir() as con:
        for t in ("convocatoria", "adjudicacion", "texto"):
            otra.register("t", con.sql(f"SELECT * FROM {t}").to_arrow_table())
            otra.execute(f"CREATE TABLE {t} AS SELECT * FROM t")
            otra.unregister("t")
    otra.execute(cambio)
    otra.execute(armar.HISTORIALES)
    if despues:
        otra.execute(despues)
    return otra


def nota(riesgo, valida):
    f = a.como_filas(riesgo, valida)
    return [round(float(x), 4) for x in (100 * m.precision_arriba(f), m.pr_auc(f), m.gini(f), m.calibracion(f))]


def riesgos_del_dia(con):
    entrena = a.leer(con, aprende())
    return a.entrenar(MODELO, AJUSTE, GRUPO, entrena)[0](a.leer(con, f"dia = DATE '{DIA}'"))


def invertir(desde):
    return f"""UPDATE convocatoria SET estado = CASE estado WHEN 'desierta' THEN 'con proveedor' ELSE 'desierta' END,
               n_participantes = coalesce(n_participantes, 0) + 50 WHERE dia_conocido >= DATE '{desde}'"""


def futuro():
    """(a) Invertir lo que se supo desde ese dia no debe mover ningun riesgo. Invertir lo anterior, si (control)."""
    with abrir() as con:
        real = riesgos_del_dia(con)
    igual, control = riesgos_del_dia(mundo(invertir(DIA))), riesgos_del_dia(mundo(invertir("2026-02-15")))
    return {"convocatorias": len(real), "cambian": int((real != igual).sum()),
            "cambian_control": int((real != control).sum())}


def barajar():
    """(b) Con las etiquetas de entrenamiento al azar no debe aprender nada."""
    with abrir() as con:
        entrena, valida = a.periodos(con)
    matriz, ginis = a.Matriz(entrena, a.GRUPOS[GRUPO]), []
    for semilla in range(10):
        mezcla = {**entrena, "y": np.random.default_rng(semilla).permutation(entrena["y"])}
        ginis.append(nota(a.entrenar(MODELO, AJUSTE, GRUPO, mezcla, matriz)[0](valida), valida)[2])
    return ginis


def peor_caso(solo_historiales):
    """(c) Como si cada resultado se hubiera conocido recien en la ultima actualizacion del registro."""
    guarda = "ALTER TABLE convocatoria ADD COLUMN real DATE; UPDATE convocatoria SET real = dia_conocido;"
    cambio = guarda + "UPDATE convocatoria SET dia_conocido = dia_version WHERE dia_conocido IS NOT NULL"
    con = mundo(cambio, "UPDATE convocatoria SET dia_conocido = real" if solo_historiales else None)
    entrena, valida = a.periodos(con)
    reglas = {n: [x[:3] for x in f] for n, f in todas(con).items()}
    return {"filas": len(entrena["y"]), "tasa": round(100 * float(entrena["y"].mean()), 1),
            "modelo": nota(a.entrenar(MODELO, AJUSTE, GRUPO, entrena)[0](valida), valida),
            "mejor_regla_precision": round(100 * max(map(m.precision_arriba, reglas.values())), 1),
            "mejor_regla_pr_auc": round(max(map(m.pr_auc, reglas.values())), 4)}


def sin(*variables):
    with abrir() as con:
        entrena, valida = a.periodos(con, sin=variables)
    return nota(a.entrenar(MODELO, AJUSTE, GRUPO, entrena)[0](valida), valida)


def detalle():
    """(d) Dos corridas iguales, y el resultado por partes. Tambien revisa las palabras."""
    with abrir() as con:
        entrena, valida = a.periodos(con)
        dia = dict(con.execute(f"SELECT id, strftime(dia, '%Y-%m') FROM variables WHERE {entre(VALIDA)}").fetchall())
        # La misma compra convocada otra vez: si el texto se reescribiera al quedar desierta, no coincidiria
        pares = con.execute("""SELECT count(*), 100.0 * avg((trim(t.objeto) = trim(u.objeto))::INT) FROM convocatoria x
            JOIN convocatoria z ON x.id_entidad = z.id_entidad AND x.compra = z.compra AND z.numero = x.numero + 1
            JOIN texto t ON t.ocid = x.id JOIN texto u ON u.ocid = z.id
            WHERE x.estado = 'desierta' AND x.dia_conocido < z.dia
              AND z.dia BETWEEN DATE '2025-07-01' AND DATE '2026-04-30'""").fetchall()[0]
    riesgo, ajustado, matriz = a.entrenar(MODELO, AJUSTE, GRUPO, entrena)
    r = riesgo(valida)
    r2 = a.entrenar(MODELO, AJUSTE, GRUPO, entrena)[0](valida)
    largo = np.isin(valida["categorias"][:, 1].astype(str), LARGOS)
    abril = np.array([dia[i] == "2026-04" for i in valida["id"]])
    filas = a.como_filas(r, valida)
    partes = {n: [int(x.sum()), round(100 * float(valida["y"][x].mean()), 1), *(round(float(f(filas[x])), 4)
              for f in (m.precision_arriba, m.pr_auc, m.gini, m.calibracion))]
              for n, x in {"marzo": ~abril, "abril": abril, "cortas": ~largo, "largas": largo}.items()}
    orden = filas[np.argsort(filas[:, 0], kind="stable")]
    grupos = [[len(g), round(100 * g[:, 0].mean(), 1), round(100 * g[:, 1].mean(), 1)] for g in np.array_split(orden, 10)]
    # Las palabras se leen con la logistica, que da un peso a cada una. La lista queda en data/, fuera de git.
    _, logistica, ml = a.entrenar("Regresión logística", {"alpha": 30}, "A+B+C", entrena)
    n = len(ml.palabras.get_feature_names_out())
    pesos = sorted(zip(ml.nombres()[-n:], logistica.coef_[0][-n:], strict=True), key=lambda x: -abs(x[1]))
    (CARPETA / "palabras.csv").write_text("\n".join(f"{p};{w:.3f}" for p, w in pesos[:300]), encoding="utf-8")
    con_marca = np.array([bool(DESPUES.search(t.lower())) for t in entrena["texto"]])
    return {"iguales": bool((r == r2).all()), "partes": partes, "grupos": grupos, "palabras": n,
            "palabras_de_despues": [p for p, _ in pesos if DESPUES.search(p)],
            "textos_con_marca": [int(con_marca.sum()), round(100 * float(entrena["y"][con_marca].mean()), 1)],
            "texto_igual_en_la_segunda": [pares[0], round(pares[1], 1)],
            "tasa_general_media": [round(float(np.mean(d["tasa_entidad"])), 4) for d in (entrena, valida)]}


def main():
    with ProcessPoolExecutor(3) as ex:
        tareas = {"detalle": ex.submit(detalle), "futuro": ex.submit(futuro), "barajar": ex.submit(barajar),
                  "peor_caso_todo": ex.submit(peor_caso, False), "peor_caso_historiales": ex.submit(peor_caso, True),
                  "sin_proyecto": ex.submit(sin, "proyecto"),
                  "sin_participantes_de_la_anterior": ex.submit(sin, "anterior_participantes")}
        r = {n: t.result() for n, t in tareas.items()}
    (CARPETA / "comprobaciones.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    for n, v in r.items():
        print(n, json.dumps(v, ensure_ascii=True))


if __name__ == "__main__":
    main()
