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
from reglas import ENTRENA, UN_ITEM_AREA, UN_ITEM_PRECISION, VALIDA, aprende, entre, todas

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


def psi():
    with abrir() as con:
        return psi_de(*a.periodos(con))


def psi_de(x, z):
    """Cuanto cambio cada variable de un periodo a otro. Menos de 0.10 es poco; mas de 0.25, mucho."""
    def indice(p, q):
        p, q = np.maximum(p, 1e-4), np.maximum(q, 1e-4)
        return round(float(((q - p) * np.log(q / p)).sum()), 3)
    r = {}
    for i, n in enumerate(a.CATEGORIAS):
        u, v = x["categorias"][:, i].astype(str), z["categorias"][:, i].astype(str)
        r[n] = [indice(*(np.array([(d == k).mean() for k in sorted(set(u) | set(v))]) for d in (u, v))), None, None]
    for n in (*(n for g in a.NUMEROS.values() for n in g), *(["riesgo"] if "riesgo" in x else [])):
        cortes = np.unique(np.nanquantile(x[n], np.arange(0.1, 1, 0.1)))  # diez grupos segun entrenamiento
        partes = [np.bincount(np.where(np.isnan(d), len(cortes) + 1, np.searchsorted(cortes, d)),
                              minlength=len(cortes) + 2) / len(d) for d in (x[n], z[n])]  # el vacio es otro grupo
        r[n] = [indice(*partes), round(float(np.nanmean(x[n])), 3), round(float(np.nanmean(z[n])), 3)]
    return dict(sorted(r.items(), key=lambda f: -f[1][0]))


def retraso():
    """Dias desde que se publica una desierta hasta que entra al historial, por mes. Mide si depende de la copia."""
    with abrir() as con:
        return con.execute("""SELECT strftime(dia, '%Y-%m'), count(*), 100.0 * avg(usa_version::INT),
                median(dia_conocido - dia) FILTER (NOT usa_version), median(dia_conocido - dia) FILTER (usa_version),
                quantile_cont(dia_conocido - dia, 0.9) FILTER (usa_version),
                100.0 * avg((dia_conocido - dia <= 60)::INT)
            FROM convocatoria WHERE estado = 'desierta' AND dia BETWEEN DATE '2025-01-01' AND DATE '2026-04-30'
            GROUP BY 1 ORDER BY 1""").fetchall()


def causas_del_salto():
    """Por que la tasa general de los historiales sube de entrenamiento a validacion.

    El 37 % de las desiertas entra al historial con la ultima actualizacion del registro. Aqui se repite la cuenta
    como si hubieran entrado a los 21 dias, lo normal en las que tienen aviso. Lo que se acorta el salto se debe a la fecha.
    """
    medir = f"""SELECT 100.0 * avg(tasa_general) FILTER ({aprende()}), 100.0 * avg(tasa_general) FILTER ({entre(VALIDA)}
        AND estado IN ('desierta', 'con proveedor')) FROM variables"""
    antes = "ALTER TABLE convocatoria ADD COLUMN real DATE; UPDATE convocatoria SET real = dia_conocido;"
    pronto = """UPDATE convocatoria SET dia_conocido = least(dia_conocido, dia + 21)
                WHERE estado = 'desierta' AND usa_version"""
    con = mundo(antes + pronto, "UPDATE convocatoria SET dia_conocido = real")
    with abrir() as normal:
        return {"como_es": normal.execute(medir).fetchall()[0], "sin_retraso": con.execute(medir).fetchall()[0]}


def por_items():
    """Con varios items basta que uno quede desierto. Mide cuanto de la ventaja viene solo de esa definicion."""
    with abrir() as con:
        entrena, valida = a.periodos(con)
        reglas = {n: np.array([x[:3] for x in f]) for n, f in todas(con).items()}
        parcial = con.execute(f"""SELECT 100.0 * avg((d < n)::INT) FROM (SELECT count(*) AS n,
            count(*) FILTER (i.estado = 'DESIERTO') AS d FROM convocatoria v JOIN item i ON i.ocid = v.ocid_resultado
            WHERE v.estado = 'desierta' AND v.n_items > 1 AND {entre((ENTRENA[0], VALIDA[1]))}
            GROUP BY v.id)""").fetchall()[0][0]
    f = a.como_filas(a.entrenar(MODELO, AJUSTE, GRUPO, entrena)[0](valida), valida)
    uno = valida["items"] == 0  # logaritmo de 1
    arriba = np.argsort(-f[:, 0], kind="stable")[:len(f) // 10]
    entidad = [e for e, u in zip(valida["entidad"], uno, strict=True) if u]
    r = {"varios_items": int((~uno).sum()), "varios_arriba": round(100 * float((~uno)[arriba].mean()), 1),
         "parcial": round(parcial, 1), "tasas": [round(100 * float(valida["y"][x].mean()), 1) for x in (uno, ~uno)]}
    for n, metrica, regla in (("precision", m.precision_arriba, UN_ITEM_PRECISION), ("pr_auc", m.pr_auc, UN_ITEM_AREA)):
        r[n] = [round(float(x), 4) for x in (metrica(f[uno]), metrica(reglas[regla][uno]),
                                             *m.intervalo(f[uno], entidad, metrica, contra=reglas[regla][uno]))]
    return r


def importancia():
    """Baraja una variable en validacion y mide cuanto PR-AUC se pierde. Promedio de 10 veces."""
    with abrir() as con:
        entrena, valida = a.periodos(con)
    _, ajustado, matriz = a.entrenar(MODELO, AJUSTE, GRUPO, entrena)
    x = matriz(valida, True).toarray()
    nombres = matriz.nombres()[:x.shape[1] - 50]
    lugares = {n: [i for i, k in enumerate(nombres) if k.startswith(f"{n}_") and i < x.shape[1] - 50 - len(matriz.numeros)
                   - len(matriz.vacios)] for n in a.CATEGORIAS}
    lugares |= {n: [i for i, k in enumerate(nombres) if k in (n, f"falta_{n}")] for n in matriz.numeros}
    lugares["texto"] = list(range(x.shape[1] - 50, x.shape[1]))
    grupo_b = set(a.NUMEROS["historial"])
    lugares["GRUPO A, aviso"] = [i for n, v in lugares.items() if n not in grupo_b and n != "texto" for i in v]
    lugares["GRUPO B, historiales"] = [i for n in grupo_b for i in lugares[n]]
    azar = np.random.default_rng(a.SEMILLA)

    def area(m_):
        return m.pr_auc(a.como_filas(ajustado.predict_proba(m_)[:, 1], valida))
    base, r = area(x), {}
    for n, columnas in lugares.items():
        caidas = []
        for _ in range(10):
            y = x.copy()
            y[:, columnas] = x[azar.permutation(len(x))][:, columnas]
            caidas.append(base - area(y))
        r[n] = [round(float(np.mean(caidas)), 4), round(float(np.std(caidas)), 4)]
    return dict(sorted(r.items(), key=lambda f: -f[1][0]))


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
    aparece = ml.palabras.transform(entrena["texto"]) > 0
    entidades = np.array(entrena["entidad"])
    pesos = sorted(zip(ml.nombres()[-n:], logistica.coef_[0][-n:], strict=True), key=lambda x: -abs(x[1]))
    lugar = {p: i for i, p in enumerate(ml.palabras.get_feature_names_out())}
    usan = {p: aparece[:, [lugar[p]]].toarray().ravel() for p, _ in pesos[:300]}
    (CARPETA / "palabras.csv").write_text("\n".join(
        f"{p};{w:.3f};{len(set(entidades[usan[p]]))};{usan[p].sum()};{100 * entrena['y'][usan[p]].mean():.1f}"
        for p, w in pesos[:300]), encoding="utf-8")  # palabra; peso; entidades; compras; % desiertas
    con_marca = np.array([bool(DESPUES.search(t.lower())) for t in entrena["texto"]])
    return {"iguales": bool((r == r2).all()), "partes": partes, "grupos": grupos, "palabras": n,
            "palabras_de_despues": [p for p, _ in pesos if DESPUES.search(p)],
            "textos_con_marca": [int(con_marca.sum()), round(100 * float(entrena["y"][con_marca].mean()), 1)],
            "texto_igual_en_la_segunda": [pares[0], round(pares[1], 1)],
            "tasa_general_media": [round(float(np.mean(d["tasa_entidad"])), 4) for d in (entrena, valida)]}


def main():
    with ProcessPoolExecutor(3) as ex:
        tareas = {"detalle": ex.submit(detalle), "importancia": ex.submit(importancia), "psi": ex.submit(psi),
                  "por_items": ex.submit(por_items),
                  "causas_del_salto": ex.submit(causas_del_salto),
                  "retraso": ex.submit(retraso), "futuro": ex.submit(futuro), "barajar": ex.submit(barajar),
                  "peor_caso_todo": ex.submit(peor_caso, False), "peor_caso_historiales": ex.submit(peor_caso, True),
                  "sin_participantes_de_la_anterior": ex.submit(sin, "anterior_participantes")}
        r = {n: t.result() for n, t in tareas.items()}
    (CARPETA / "comprobaciones.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    for n, v in r.items():
        print(n, json.dumps(v, ensure_ascii=True))


if __name__ == "__main__":
    main()
