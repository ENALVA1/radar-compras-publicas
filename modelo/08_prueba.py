"""La prueba de mayo y junio de 2026. Se abre UNA vez y con candado.

Uso, en este orden:
  python -I modelo/08_prueba.py ensayo     hace todo el recorrido con la validacion, que ya se conoce
  python -I modelo/08_prueba.py congelar   reentrena, guarda las huellas en modelo/congelado.json y NO mira resultados
  python -I modelo/08_prueba.py abrir      compara con lo que paso y escribe docs/modelo_prueba.json una sola vez

Congelado queda todo: codigo, ajuste, datos de entrada, filas para aprender y el riesgo ya calculado de cada
convocatoria de la prueba. Si algo cambia, "abrir" se niega. Si ya hay resultado, tambien.
"""
import hashlib
import importlib.metadata
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import aprender as a
import duckdb
import metricas as m
import numpy as np
from reglas import (
    ENTRENA,
    MEJOR_AREA,
    MEJOR_PRECISION,
    PRUEBA,
    UN_ITEM_AREA,
    UN_ITEM_PRECISION,
    VALIDA,
    aprende,
    entre,
    todas,
)

import config as c

BASE = c.RAIZ / "data" / "modelo" / "base.duckdb"
CONGELADO, ABIERTA, RESULTADO = AQUI / "congelado.json", AQUI / "prueba_abierta.json", c.RAIZ / "docs" / "modelo_prueba.json"
ENTRENA_FINAL = (ENTRENA[0], "2026-01-31")  # y con resultado conocido antes del 1 de mayo: lo exige aprende()
CODIGO = ("02_base.py", "convocatorias.sql", "historiales.sql", "03_convocatorias.py", "reglas.py", "aprender.py",
          "metricas.py", "elegido.json", "08_prueba.py")
LARGAS = ("Licitación Pública", "Concurso Público de Servicios", "Concurso Público para Consultoría")
VECES = 1000


def sha(datos):
    """SHA-256 en grupos de cuatro: de corrido podria tener ocho digitos seguidos, como un DNI."""
    h = hashlib.sha256(datos).hexdigest()
    return " ".join(h[i:i + 4] for i in range(0, 64, 4))


def predecir(con, entrena, evalua):
    """Entrena con el ajuste elegido y da el riesgo de TODAS las no anuladas del periodo. No devuelve resultados."""
    e = json.loads((AQUI / "elegido.json").read_text(encoding="utf-8"))
    filas = a.leer(con, aprende(entrena, evalua))
    evaluadas = a.leer(con, f"{entre(evalua)} AND estado <> 'anulada'")
    riesgo, ajustado, matriz = a.entrenar(e["modelo"], e["ajuste"], e["grupo"], filas)
    r = riesgo(evaluadas)
    texto = "\n".join(f"{i};{x!r}" for i, x in zip(evaluadas["id"], r.tolist(), strict=True))
    huellas = {"filas_para_aprender": len(filas["y"]), "convocatorias_evaluadas": len(r),
               "modelo": sha(ajustado.booster_.model_to_string().encode()) if hasattr(ajustado, "booster_") else None,
               "variables": sha("\n".join(matriz.nombres()).encode()),
               # Un dato puede cambiar sin mover el riesgo; por eso tambien se guardan las matrices
               "matriz_para_aprender": sha(matriz(filas, True).toarray().tobytes()),
               "matriz_evaluada": sha(matriz(evaluadas, True).toarray().tobytes()), "riesgos": sha(texto.encode())}
    return r, huellas


def huellas_del_codigo():
    """Con finales de linea normalizados: git en Windows puede cambiarlos sin que cambie el codigo."""
    return {n: sha((AQUI / n).read_bytes().replace(b"\r\n", b"\n")) for n in CODIGO}


def huella(predicha):
    return {"codigo": huellas_del_codigo(), "entrena": ENTRENA_FINAL, "prueba": PRUEBA, **predicha,
            "versiones": {n: importlib.metadata.version(n) for n in
                          ("duckdb", "lightgbm", "numpy", "scikit-learn", "scipy")}}


def comparar(modelo, reglas, entidades, de_precision=MEJOR_PRECISION, de_area=MEJOR_AREA):
    """Modelo frente a la mejor regla de cada metrica, fijada en validacion, con intervalos por entidad."""
    def con_intervalo(f, filas, contra=None):
        valor = f(filas) - (f(contra) if contra is not None else 0)
        return [round(float(v), 4) for v in (valor, *m.intervalo(filas, entidades, f, contra=contra, veces=VECES))]
    r = {"convocatorias": len(modelo), "entidades": len(set(entidades)), "tasa": round(float(modelo[:, 1].mean()), 4)}
    for n, filas in (("modelo", modelo), ("regla_precision", reglas[de_precision]), ("regla_pr_auc", reglas[de_area])):
        r[n] = {k: con_intervalo(f, filas) for k, f in (("precision", m.precision_arriba), ("pr_auc", m.pr_auc),
                                                        ("gini", m.gini), ("calibracion", m.calibracion))}
    r["dif_precision"] = con_intervalo(m.precision_arriba, modelo, reglas[de_precision])
    r["dif_pr_auc"] = con_intervalo(m.pr_auc, modelo, reglas[de_area])
    r["mejor_regla_aqui"] = {"precision": round(max(map(m.precision_arriba, reglas.values())), 4),
                             "pr_auc": round(max(map(m.pr_auc, reglas.values())), 4)}
    return r


def condiciones(total, meses):
    """Las cuatro del criterio, escritas en docs/modelo_diseno.md antes de entrenar."""
    return {"1. precision: 5 puntos mas y diferencia sobre cero": total["dif_precision"][0] >= 0.05
            and total["dif_precision"][1] > 0,
            "2. PR-AUC: diferencia sobre cero": total["dif_pr_auc"][1] > 0,
            "3. calibracion entre 0.90 y 1.10": 0.90 <= total["modelo"]["calibracion"][0] <= 1.10,
            "4. mejor precision en cada mes": all(x["modelo"] > x["regla"] for x in meses.values())}


def sirve_en_largas(largas):
    """Regla escrita antes de abrir: si falla, la ficha dice que el modelo no se use en compras largas."""
    return 0.80 <= largas["modelo"]["calibracion"][0] <= 1.20 and \
        largas["modelo"]["pr_auc"][0] > largas["mejor_regla_aqui"]["pr_auc"]


def evaluar(con, riesgo, entrena, evalua):
    """Aqui, y solo aqui, se miran los resultados del periodo."""
    datos = con.execute(f"""SELECT estado, strftime(dia, '%Y-%m'), procedimiento, id_entidad, n_items FROM variables
                            WHERE {entre(evalua)} AND estado <> 'anulada' ORDER BY id""").fetchall()
    estado, mes, procedimiento, entidad, items = (np.array(x, dtype=object) for x in zip(*datos, strict=True))
    y = (estado == "desierta").astype(float)
    unos = np.ones(len(y))
    modelo = np.column_stack([riesgo, y, unos])
    reglas = {n: np.column_stack([[f[0] for f in filas], y, unos])
              for n, filas in todas(con, entrena, evalua, "estado <> 'anulada'").items()}
    abierta, larga = estado == "abierta", np.isin(procedimiento, LARGAS)

    def parte(cuales, *mejores):
        return comparar(modelo[cuales], {n: f[cuales] for n, f in reglas.items()}, entidad[cuales], *mejores)
    r = {"total": parte(~abierta), "cortas": parte(~abierta & ~larga), "largas": parte(~abierta & larga),
         # Con varios items basta que uno falle para contar como desierta: se informa aparte lo de un solo item
         "un_item": parte(~abierta & (items == 1), UN_ITEM_PRECISION, UN_ITEM_AREA)}
    r["meses"] = {k: {"modelo": round(m.precision_arriba(modelo[(mes == k) & ~abierta]), 4),
                      "regla": round(m.precision_arriba(reglas[MEJOR_PRECISION][(mes == k) & ~abierta]), 4)}
                  for k in sorted(set(mes))}
    r["condiciones"] = condiciones(r["total"], r["meses"])
    r["cumple"] = all(r["condiciones"].values())
    r["sirve_en_largas"] = sirve_en_largas(r["largas"])
    # Las que siguen abiertas: los dos extremos de lo que podria pasar con ellas
    r["abiertas"] = {"total": int(abierta.sum()), "largas": int((abierta & larga).sum()), "extremos": {}}
    for caso, valor in (("todas desiertas", 1.0), ("ninguna desierta", 0.0)):
        for f in (modelo, *reglas.values()):
            f[abierta, 1] = valor
        r["abiertas"]["extremos"][caso] = {n: {
            "precision": round(m.precision_arriba(modelo[x]), 4), "pr_auc": round(m.pr_auc(modelo[x]), 4),
            "calibracion": round(m.calibracion(modelo[x]), 4),
            "dif_precision": round(m.precision_arriba(modelo[x]) - m.precision_arriba(reglas[MEJOR_PRECISION][x]), 4),
            "dif_pr_auc": round(m.pr_auc(modelo[x]) - m.pr_auc(reglas[MEJOR_AREA][x]), 4)}
            for n, x in (("total", np.full(len(y), True)), ("cortas", ~larga), ("largas", larga))}
    return r


def escribir(ruta, datos, nueva=False):
    with open(ruta, "x" if nueva else "w", encoding="utf-8", newline="\n") as f:  # "x" falla si ya existe
        f.write(json.dumps(datos, ensure_ascii=False, indent=1) + "\n")


def congelar(con):
    if ABIERTA.exists() or RESULTADO.exists():
        raise SystemExit("La prueba ya se abrio: el modelo no se puede volver a congelar.")
    escribir(CONGELADO, huella(predecir(con, ENTRENA_FINAL, PRUEBA)[1]))
    print("Congelado. Los resultados de mayo y junio no se miraron.")


def abrir(con):
    if RESULTADO.exists():
        raise SystemExit("La prueba ya tiene resultado y solo se abre una vez.")
    if not CONGELADO.exists():
        raise SystemExit("Primero hay que congelar el modelo.")
    riesgo, predicha = predecir(con, ENTRENA_FINAL, PRUEBA)
    ahora = json.loads(json.dumps(huella(predicha)))
    if ahora != json.loads(CONGELADO.read_text(encoding="utf-8")):
        raise SystemExit("Algo cambio desde que se congelo el modelo. La prueba no se abre.")
    sello = sha(CONGELADO.read_bytes().replace(b"\r\n", b"\n"))
    # La marca se escribe ANTES de mirar: si el programa se corta, solo puede repetirse con el mismo modelo
    if ABIERTA.exists():
        if json.loads(ABIERTA.read_text(encoding="utf-8"))["congelado"] != sello:
            raise SystemExit("La prueba ya se abrio con otro modelo.")
    else:
        escribir(ABIERTA, {"congelado": sello, "fecha": datetime.now(UTC).isoformat(timespec="seconds")}, nueva=True)
    r = evaluar(con, riesgo, ENTRENA_FINAL, PRUEBA)
    escribir(RESULTADO, {"congelado": sello, **r}, nueva=True)
    print(json.dumps(r, indent=1))


def ensayo(con):
    riesgo, _ = predecir(con, ENTRENA, VALIDA)
    print(json.dumps(evaluar(con, riesgo, ENTRENA, VALIDA), indent=1))


if __name__ == "__main__":
    orden = {"ensayo": ensayo, "congelar": congelar, "abrir": abrir}.get(" ".join(sys.argv[1:]))
    if not orden:
        raise SystemExit(__doc__)
    with duckdb.connect(str(BASE), read_only=True, config=c.LIMITES) as conexion:
        orden(conexion)
