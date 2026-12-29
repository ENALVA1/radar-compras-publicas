"""Seguimiento mensual del modelo del examen: si los datos cambian, si acierta y cuando hay que revisarlo.

Uso:  python -I modelo/10_seguimiento.py   (despues de congelar el examen). Escribe docs/modelo_seguimiento.md

De agosto en adelante NO muestra aciertos mientras el examen final siga cerrado.
"""
import importlib
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import aprender as a
import metricas as m
import numpy as np
from reglas import MINIMO, RESUELTA, TRAMO, aprende, entre

import config as c

examen, comprobar = (importlib.import_module(n) for n in ("09_examen", "06_comprobar"))
DESDE = "2026-05-01"
MINIMO_RESUELTO = 90
VARIABLES = {
    "categoria": "tipo de compra", "procedimiento": "procedimiento", "rubro": "rubro", "departamento": "departamento",
    "tipo_entidad": "tipo de entidad", "numero": "número de convocatoria", "items": "número de ítems",
    "consulta": "plazo de consultas", "tasa_entidad": "desiertas previas de la entidad",
    "tasa_rubro": "desiertas previas del rubro en la zona", "tasa_clase": "desiertas previas de esa clase de bien",
    "tasa_provincia": "desiertas previas de la provincia", "casos_entidad": "compras previas de la entidad",
    "casos_rubro": "compras previas del rubro en la zona", "casos_clase": "compras previas de esa clase de bien",
    "casos_provincia": "compras previas de la provincia", "ganadores": "ganadores distintos del rubro en la zona",
    "participantes": "participantes habituales del rubro",
    "recientes": "compras parecidas publicadas hace poco",
    "anterior_dias": "días desde la convocatoria anterior",
    "anterior_participantes": "participantes de la convocatoria anterior",
}


def alertas(meses):
    """Aplica las tres reglas. Cada mes trae psi y, si ya se puede evaluar, calibracion, precision y regla."""
    r, antes = [], False
    for x in meses:
        avisos = ["revisar los datos"] if x["psi"] > 0.25 else []
        fuera = x["calibracion"] is not None and not 0.90 <= x["calibracion"] <= 1.10
        if fuera and antes:
            avisos.append("recalibrar")
        if x["precision"] is not None and x["precision"] < x["regla"]:
            avisos.append("dejar de usarlo")
        r.append(avisos)
        antes = fuera
    return r


def se_puede_evaluar(mes, resuelto, examen_abierto):
    return resuelto >= MINIMO_RESUELTO and (mes < examen.EXAMEN[0][:7] or examen_abierto)


def medir(con):
    e = json.loads((AQUI / "elegido.json").read_text(encoding="utf-8"))
    entrena = a.leer(con, aprende(examen.ENTRENA, examen.EXAMEN))
    riesgo, ajustado, _ = a.entrenar(e["modelo"], e["ajuste"], e["grupo"], entrena)
    congelado = json.loads(examen.CONGELADO.read_text(encoding="utf-8"))["modelo"]
    if examen.sha(ajustado.booster_.model_to_string().encode()) != congelado:
        raise SystemExit("No es el modelo que se congelo para el examen.")
    entrena["riesgo"] = riesgo(entrena)
    conteo = con.execute(f"""SELECT strftime(dia, '%Y-%m'), count(*), max(dia)::VARCHAR,
            100.0 * count(*) FILTER ({RESUELTA}) / count(*) FILTER (estado <> 'anulada')
        FROM variables WHERE dia BETWEEN DATE '{DESDE}' AND DATE '{examen.EXAMEN[1]}' GROUP BY 1 ORDER BY 1""").fetchall()
    meses = []
    for mes, n, ultimo, resuelto in conteo:
        fechas = (f"{mes}-01", ultimo)
        z = a.leer(con, entre(fechas))
        z["riesgo"] = riesgo(z)
        cambios = comprobar.psi_de(entrena, z)
        x = {"mes": mes, "n": n, "resuelto": resuelto, "riesgo": float(z["riesgo"].mean()), "psi": cambios.pop("riesgo")[0],
             "cambian": [(VARIABLES[k], v[0]) for k, v in list(cambios.items())[:3]],
             "calibracion": None, "precision": None, "regla": None}
        if se_puede_evaluar(mes, resuelto, examen.RESULTADO.exists()):
            z = a.leer(con, f"{entre(fechas)} AND {RESUELTA}")
            f = a.como_filas(riesgo(z), z)
            x |= {"calibracion": m.calibracion(f), "precision": m.precision_arriba(f),
                  "regla": m.precision_arriba(regla(con, aprende(examen.ENTRENA, examen.EXAMEN), fechas))}
        meses.append(x)
    return len(entrena["y"]), float(np.mean(entrena["riesgo"])), meses


def regla(con, base, fechas):
    """La mejor regla en precision (procedimiento, items y primera o posterior), aprendida con las filas del modelo."""
    def tasa(claves):
        return f"""(SELECT {claves}, avg((estado = 'desierta')::INT) AS tasa FROM v WHERE {base}
                    GROUP BY ALL HAVING count(*) >= {MINIMO})"""
    return con.execute(f"""WITH v AS (SELECT *, {TRAMO} AS tramo, numero > 1 AS otra FROM variables)
        SELECT coalesce(f.tasa, g.tasa, (SELECT avg((estado = 'desierta')::INT) FROM v WHERE {base})),
               (v.estado = 'desierta')::INT, 1
        FROM v LEFT JOIN {tasa("procedimiento, tramo, otra")} f USING (procedimiento, tramo, otra)
        LEFT JOIN {tasa("tramo, otra")} g USING (tramo, otra)
        WHERE {entre(fechas)} AND {RESUELTA} ORDER BY id""").fetchall()


def texto(filas, medio, meses):
    def celda(x, formato):
        return "–" if x is None else format(x, formato)
    tabla = "\n".join(
        f"| {x['mes']} | {x['n']:,} | {x['resuelto']:.1f} | {100 * x['riesgo']:.1f} | {x['psi']:.3f} | "
        f"{celda(x['calibracion'], '.2f')} | "
        f"{celda(x['precision'] and 100 * x['precision'], '.1f')} | {celda(x['regla'] and 100 * x['regla'], '.1f')} | "
        f"{', '.join(avisos) or 'ninguno'} |" for x, avisos in zip(meses, alertas(meses), strict=True))
    cambian = "\n".join(f"| {x['mes']} | " + " | ".join(f"{n} ({v:.2f})" for n, v in x["cambian"]) + " |" for x in meses)
    return f"""# Fase 2: seguimiento del modelo

Generado por `modelo/10_seguimiento.py`. Un modelo se puede gastar: cambian las leyes, los precios o la forma de registrar. Esta tabla
muestra, mes a mes, si las compras nuevas se parecen a las que usó para aprender y si sigue acertando.

Es el modelo del examen final. Aprendió de {filas:,} convocatorias publicadas hasta abril de 2026; su riesgo medio en ellas es {100 * medio:.1f} %.

| Mes | Convocatorias | Ya resueltas % | Riesgo medio % | PSI del riesgo | Observadas / esperadas | Precisión modelo % | Precisión regla % | Aviso |
|---|---|---|---|---|---|---|---|---|
{tabla}

Octubre solo tiene los días 1 y 2. **Precisión:** de cada 100 compras en el 10 % de mayor riesgo, cuántas quedaron desiertas.

## Cómo leerla

- **PSI** mide cuánto cambió una distribución. Es como comparar dos histogramas: cero es que son iguales, menos de 0.10 es poco y más
  de 0.25, mucho.
- **Observadas / esperadas:** 1 es perfecto. Menos de 1 es que el modelo exageró el riesgo.
- **Los aciertos solo se muestran en meses con al menos {MINIMO_RESUELTO} % resuelto.** Las compras rápidas y las lentas no terminan igual, y
  un mes a medias daría una tasa engañosa.
- **De agosto en adelante no hay aciertos mientras el examen final esté cerrado.** Mirarlos antes lo echaría a perder.

## Qué datos se movieron más frente a entrenamiento

| Mes | Primero | Segundo | Tercero |
|---|---|---|---|
{cambian}

Entre paréntesis, el PSI de cada dato. No se mide el texto de la compra.

**Dos valores altos que se revisaron y no son una alarma:**

- **Compras previas de la provincia.** Cerca de una de cada cinco convocatorias es de la provincia de Lima, y todas las de un mismo día
  comparten casi el mismo conteo. Basta que ese número baje de unas 6,000 a 5,200 para que todas salten juntas de grupo. Sin Lima, el PSI
  de mayo baja de 1.61 a 0.11.
- **Plazo de consultas en octubre.** Son solo 444 convocatorias de dos días. No alcanza para decir que algo cambió.

## Qué hacer, escrito de antemano

| Si pasa esto | Se hace esto |
|---|---|
| El PSI del riesgo supera 0.25 | Revisar los datos antes de usar las predicciones |
| Observadas / esperadas sale de 0.90 a 1.10 dos meses seguidos | Recalibrar: corregir el nivel del riesgo sin cambiar el orden |
| La precisión baja de la mejor regla simple | Dejar de usar el modelo y volver a la regla |

## Límites

- Este modelo también aprendió de compras publicadas hasta abril cuyo resultado se conoció entre mayo y julio. Por eso sus aciertos de esos meses
  pueden salir algo mejores que en un uso real. **La cifra que vale es la de la prueba**, hecha con otro entrenamiento.
- El riesgo medio de entrenamiento se mide sobre las mismas filas con las que aprendió, lo que puede aumentar un poco el PSI.
- Todo sale de una sola copia de los datos, la del 4 de octubre de 2026. En un uso real habría que repetirlo con cada copia nueva.
"""  # noqa: E501  (texto en Markdown)


def main():
    with comprobar.abrir() as con:
        r = medir(con)
    (c.RAIZ / "docs" / "modelo_seguimiento.md").write_text(texto(*r), encoding="utf-8", newline="\n")
    print(json.dumps(r[2], indent=1))


if __name__ == "__main__":
    main()
