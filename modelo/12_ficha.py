"""Escribe la ficha del modelo y su grafico con los resultados ya guardados. No entrena ni decide nada.

Uso:  python -I modelo/12_ficha.py

Necesita los resultados de la prueba y del examen final. Tambien cuenta cuantas compras tenian
monto en cada copia de los datos.
"""
import importlib
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import duckdb

import config as c

examen = importlib.import_module("09_examen")
DOCS = c.RAIZ / "docs"
VERDE, GRIS, TEXTO, TENUE = "#0B7A83", "#C9CDD2", "#1E2B33", "#5B6770"  # los mismos colores del tablero


def grafico(prueba, final):
    """La prueba y el examen, con la misma escala. Es un SVG escrito a mano: no necesita otro programa y pesa 3 KB."""
    def pct(x):
        return f"{100 * x:.0f}"
    paneles = [(28, "Prueba: mayo y junio de 2026", prueba), (478, "Examen final: 1 de agosto al 2 de octubre", final)]
    # Por cada periodo: modelo, regla simple y azar
    leidos = [[pct(x["total"]["modelo"]["precision"][0]), pct(x["total"]["regla_precision"]["precision"][0]),
               pct(x["total"]["tasa"])] for x in (prueba, final)]
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 416" width="900" height="416" role="img" '
         'aria-label="De cada 100 compras marcadas quedaron desiertas, con el modelo, una regla simple y al azar: '
         f'{", ".join(leidos[0])} en la prueba y {", ".join(leidos[1])} en el examen final">',
         '<g font-family="Segoe UI, Helvetica, Arial, sans-serif">',
         '<rect x="0.5" y="0.5" width="899" height="415" rx="6" fill="#FFFFFF" stroke="#DDE3E5"/>']

    def letra(x, y, texto, tam=15, color=TEXTO, ancla="start", peso=400):
        p.append(f'<text x="{x}" y="{y}" font-size="{tam}" fill="{color}" text-anchor="{ancla}" '
                 f'font-weight="{peso}">{texto}</text>')
    letra(28, 40, "El modelo superó a la regla simple en la prueba y en el examen final", 21, peso=600)
    letra(28, 65, "De cada 100 compras marcadas como las más riesgosas, cuántas quedaron desiertas", 14, TENUE)
    for x0, titulo, r in paneles:
        d = r["total"]
        letra(x0, 108, titulo, 16, peso=600)
        letra(x0, 128, f"{d['convocatorias']:,} compras", 13, TENUE)
        filas = (("Modelo", d["modelo"]["precision"], VERDE), ("Regla simple", d["regla_precision"]["precision"], GRIS),
                 ("Al azar", [d["tasa"]], GRIS))
        for i, (nombre, v, color) in enumerate(filas):
            y, ancho = 146 + i * 52, 4.3 * 100 * v[0]
            letra(x0 + 88, y + 23, nombre, 14, ancla="end")
            p.append(f'<path d="M{x0 + 98} {y}h{ancho - 4:.1f}a4 4 0 0 1 4 4v26a4 4 0 0 1 -4 4h-{ancho - 4:.1f}z" '
                     f'fill="{color}"/>')
            letra(x0 + 98 + ancho + 9, y + 24, pct(v[0]), 18, peso=600)
            if len(v) == 3:
                letra(x0 + 98 + ancho + 36, y + 23, f"({pct(v[1])} a {pct(v[2])})", 13, TENUE)
    letra(28, 326, "Entre paréntesis, el intervalo del 95 %. Marcadas: el 10 % de mayor riesgo. "
          "Desierta: al menos un ítem sin proveedor.",
          13, TENUE)
    vistas = [pct(x["total"]["mejor_regla_aqui"]["precision"]) for x in (prueba, final)]
    uno = [[pct(x["un_item"][k]["precision"][0]) for k in ("modelo", "regla_precision")] for x in (prueba, final)]
    letra(28, 348, "Regla simple: la que más acertó, de once, en los meses anteriores. Vistas después, la mejor llegó a "
          f"{vistas[0]} y a {vistas[1]}.", 13, TENUE)
    letra(28, 370, f"Solo con compras de un ítem: {uno[0][0]} frente a {uno[0][1]} en la prueba, y {uno[1][0]} frente a "
          f"{uno[1][1]} en el examen.", 13, TENUE)
    letra(28, 392, "Fuente: OECE, a través de Open Contracting Partnership, CC BY 4.0. Datos transformados.", 13, TENUE)
    return "\n".join([*p, "</g>", "</svg>"]) + "\n"


def con_monto(con, llaves):
    """Que porcentaje de esas compras tenia un monto mayor que cero en una copia de los datos."""
    con.execute("CREATE OR REPLACE TEMP TABLE buscadas (id_entidad VARCHAR, nomenclatura VARCHAR)")
    con.executemany("INSERT INTO buscadas VALUES (?, ?)", [list(k) for k in llaves])
    return con.execute("""SELECT 100.0 * avg((coalesce(r.monto, 0) > 0)::INT) FROM buscadas b
        JOIN convocatoria v USING (id_entidad, nomenclatura) JOIN registro r ON r.ocid = v.id""").fetchall()[0][0]


def monto_en_las_dos_copias():
    """La trampa del monto, vista de frente. Solo despues de abrir el examen, y en las compras que estan en ambas."""
    despues = examen.segunda_copia()
    estan = set(despues.execute("SELECT id_entidad, nomenclatura FROM convocatoria").fetchall())
    abiertas = {examen.llave(f) for f in examen.leer_csv(examen.SIN_RESOLVER)}
    llaves = [k for f in examen.leer_csv(examen.PREDICHO) if (k := examen.llave(f)) in abiertas & estan]
    with duckdb.connect(str(examen.DATOS / "base.duckdb"), read_only=True, config=c.LIMITES) as antes:
        return len(llaves), con_monto(antes, llaves), con_monto(despues, llaves)


def fila(nombre, r):
    def x(k, veces, d):
        return " a ".join(f"{veces * v:.{d}f}" for v in k[1:])
    q, g = r["modelo"], r["regla_precision"]
    return (f"| {nombre} | {r['convocatorias']:,} | **{100 * q['precision'][0]:.1f}** ({x(q['precision'], 100, 1)}) | "
            f"{100 * g['precision'][0]:.1f} | {100 * r['mejor_regla_aqui']['precision']:.1f} | "
            f"{100 * r['tasa']:.1f} | {q['calibracion'][0]:.2f} |")


CABEZA = ("| Compras | Cuántas | Modelo | Regla elegida antes | Mejor regla, vista después | Al azar | "
          "Observadas / esperadas |\n"
          "|---|---|---|---|---|---|---|")


def del_examen():
    r = json.loads(examen.RESULTADO.read_text(encoding="utf-8"))
    n, antes, despues = monto_en_las_dos_copias()
    t, sin = r["total"], sum(r["estados"]["cohorte"].get(k, 0) for k in ("abierta", "anulada", "no aparece"))
    peor, mejor = (r["extremos"][k]["cohorte"] for k in ("ninguna desierta", "todas desiertas"))
    return f"""Las predicciones de 11,215 compras publicadas del 1 de agosto al 2 de octubre se guardaron, y su huella se publicó, antes de recibir los datos
de diciembre. {"**Cumplió las cuatro condiciones**" if r["cumple"] else "**No cumplió las cuatro condiciones**"} en las {t["convocatorias"]:,} que ya tenían resultado.

{CABEZA}
{fila("**Todas**", t)}
{fila("**Solo un ítem**", r["un_item"])}
{fila("Cortas", r["cortas"])}
{fila("Largas", r["largas"])}
{fila("Las que seguían abiertas el 4 de octubre", r["abiertas"])}

- **Ventaja:** {100 * t["dif_precision"][0]:.1f} desiertas más por cada 100 marcadas que la regla elegida antes ({100 * t["dif_precision"][1]:.1f} a {100 * t["dif_precision"][2]:.1f}). Frente a la mejor regla vista después
  serían {100 * (t["modelo"]["precision"][0] - t["mejor_regla_aqui"]["precision"]):.1f}.
- **Las que seguían abiertas** son la comprobación más limpia: nadie podía conocer su final al predecir. Ahí no se exige calibración, porque
  seguir abierta ya es información que el modelo no tenía.
- **Largas:** esta vez {"sí" if r["sirve_en_largas"] else "tampoco"} pasó la regla de uso, pero en la prueba no. Se mantiene el consejo de no usarlo en ellas.
- **{sin:,} compras no tienen resultado:** {r["estados"]["cohorte"]["abierta"]} siguen abiertas, {r["estados"]["cohorte"]["anulada"]} se anularon y {r["estados"]["cohorte"]["no aparece"]} no aparecen. Algunas anuladas pudieron volver a
  registrarse en noviembre o diciembre, meses que no se revisaron. Según cómo terminaran todas, la ventaja quedaría entre
  {100 * peor["dif_precision"]:.1f} y {100 * mejor["dif_precision"]:.1f}, pero observadas / esperadas iría de {peor["calibracion"]:.3f} a {mejor["calibracion"]:.3f}, fuera de lo permitido en ambos extremos.
- **La trampa del monto:** de {n:,} compras abiertas en octubre, tenía monto el {antes:.1f} % en esa copia y el {despues:.1f} % en la de diciembre. El
  dato aparece cuando la compra avanza; por eso el modelo no lo usa."""  # noqa: E501  (texto en Markdown)


def una_sola_copia():
    cambios = json.loads(examen.COPIAS.read_text(encoding="utf-8"))["cambio_por_dato"]
    usa = max(v[1] for k, v in cambios.items() if k != "tiene_proyecto")
    return (f"no se ve cómo estaba cada aviso el día en que se publicó. Entre el 4 de octubre y el 28 de\n"
            f"  diciembre casi nada cambió: el dato que más cambió, de los que usa el modelo, lo hizo en el "
            f"{usa:.2f} % de las compras.")


def ficha(r, congelado, final):
    t, u, g = r["total"], r["un_item"], r["largas"]
    falla = r["abiertas"]["extremos"]
    extremos = [falla[k]["total"]["calibracion"] for k in ("ninguna desierta", "todas desiertas")]
    return f"""# Ficha del modelo: riesgo de que una compra quede desierta

Generada por `modelo/12_ficha.py` con los resultados guardados.

## Para qué sirve

El día en que una entidad publica una compra, estima la probabilidad de que termine **desierta**: con al menos un ítem sin proveedor.
Sirve para decidir **qué compras revisar primero**, por ejemplo sus requisitos o su plazo.

**No sirve para** calificar a entidades o proveedores, detectar corrupción, explicar por qué una compra falla ni decidir sola.
**Tampoco se debe usar en compras largas** (licitación pública y concurso público que no son abreviados): en la prueba no pasó la regla fijada de antemano.

## Con qué se hizo

- **Datos:** convocatorias públicas del OECE desde 2025, con copia del 4 de octubre de 2026. El modelo de la prueba aprendió de
  {congelado["filas_para_aprender"]:,} compras publicadas de julio de 2025 a enero de 2026; el del examen final, de {final["filas_para_aprender"]:,}, hasta abril.
- **Qué mira:** lo que dice el aviso (procedimiento, rubro, número de ítems, si es la primera convocatoria), qué pasó con compras parecidas
  en los 180 días previos y el texto del objeto. Lo que más pesa es el número de convocatoria y el de ítems.
- **Qué no mira:** el monto, porque suele publicarse cuando la compra avanza y delataría el resultado. Tampoco el nombre ni el código de la entidad,
  aunque sí su tipo y sus resultados anteriores.
- **Tipo de modelo:** 400 árboles de decisión pequeños que se suman (LightGBM). [Un ejemplo inventado](modelo_ejemplo.md) muestra sus razones.

## Cómo le fue

![De cada 100 compras marcadas, cuántas quedaron desiertas con el modelo, con una regla simple y al azar, en la prueba y en el examen](modelo_precision.svg)

En las tablas, el modelo, las reglas y el azar dicen cuántas quedaron desiertas **de cada 100 marcadas**. La regla con la que se compara
se eligió antes, con los meses anteriores. La de al lado es la que más acertó de las once en cada fila: solo se conoce después.

## La prueba

Las condiciones se escribieron antes de entrenar. El modelo se congeló y la prueba de mayo y junio de 2026 se abrió **una sola vez**.

{CABEZA}
{fila("**Todas**", t)}
{fila("**Solo un ítem**", u)}
{fila("Cortas", r["cortas"])}
{fila("Largas", g)}

**Lo bueno:** cumplió las cuatro condiciones. Encuentra {100 * t["dif_precision"][0]:.1f} desiertas más por cada 100 marcadas que la regla simple
({100 * t["dif_precision"][1]:.1f} a {100 * t["dif_precision"][2]:.1f}) y también ordena mejor toda la lista (PR-AUC de {t["modelo"]["pr_auc"][0]:.3f} frente a {t["regla_pr_auc"]["pr_auc"][0]:.3f}).

**Lo malo:**

- **Largas:** hubo reglas simples que marcaron igual de bien ({100 * g["mejor_regla_aqui"]["precision"]:.1f} frente a {100 * g["modelo"]["precision"][0]:.1f}) y ordenaron mejor (PR-AUC de {g["mejor_regla_aqui"]["pr_auc"]:.3f} frente a {g["modelo"]["pr_auc"][0]:.3f}).
- **Exageró algo el riesgo:** hubo {100 * t["modelo"]["calibracion"][0]:.0f} desiertas por cada 100 que esperaba.
- **Un solo ítem:** otra regla, distinta de la elegida de antemano, llegó a {100 * u["mejor_regla_aqui"]["precision"]:.1f} %. Frente a esa, la ventaja sería de {100 * (u["modelo"]["precision"][0] - u["mejor_regla_aqui"]["precision"]):.1f} puntos.
- **{r["abiertas"]["total"]} compras seguían abiertas.** Según cómo terminen, ese {100 * t["modelo"]["calibracion"][0]:.0f} quedaría entre {100 * extremos[0]:.0f} y {100 * extremos[1]:.0f}, fuera de lo permitido (90 a 110) en ambos extremos.

## Examen final

{del_examen()}

## Otros límites

- **Varios ítems:** basta que uno falle para contar como desierta. Parte de la ventaja viene de esa definición; por eso se informa siempre
  también el resultado con un solo ítem.
- **Copias de los datos:** {una_sola_copia()}
- **Menos de la mitad de las marcadas queda desierta:** la mayoría de los avisos de riesgo son falsas alarmas.

## Riesgos y cuidados

- No se publican predicciones ni listas por entidad: un riesgo alto no es una falta de nadie.
- No usa nombres ni identidades de personas: de los ganadores anteriores solo cuenta cuántos distintos hubo. El texto de las compras no sale de la laptop.
- **Una persona decide.** Usarlo para descartar compras o sancionar sería un mal uso.
- Si las entidades cambian sus avisos para bajar el riesgo, por ejemplo separando ítems, el modelo dejaría de medir lo mismo.

## Cuándo revisarlo o retirarlo

Las reglas están en el [seguimiento mensual](modelo_seguimiento.md): revisar los datos si cambian mucho, recalibrar si falla el nivel del riesgo dos
meses seguidos y dejar de usarlo si una regla simple acierta más.

## Versión

| | Aprendió hasta | Huella del modelo |
|---|---|---|
| Prueba | {congelado["entrena"][1]} | `{congelado["modelo"][:19]}` |
| Examen final | {final["entrena"][1]} | `{final["modelo"][:19]}` |

Son los primeros 16 caracteres. Las huellas completas están en `modelo/congelado.json` y `modelo/examen_congelado.json`; el diseño, en
[modelo_diseno.md](modelo_diseno.md).
"""  # noqa: E501  (texto en Markdown)


def main():
    r, congelado, final = (json.loads(x.read_text(encoding="utf-8")) for x in
                           (DOCS / "modelo_prueba.json", AQUI / "congelado.json", examen.CONGELADO))
    resultado = json.loads(examen.RESULTADO.read_text(encoding="utf-8"))
    for nombre, x in (("modelo_precision.svg", grafico(r, resultado)), ("modelo_ficha.md", ficha(r, congelado, final))):
        (DOCS / nombre).write_text(x, encoding="utf-8", newline="\n")
        print(nombre)


if __name__ == "__main__":
    main()
