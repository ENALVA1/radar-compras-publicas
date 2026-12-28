"""Genera docs/reporte_calidad.md con los resultados REALES de los ultimos controles.

Uso:  python -I src/05_reporte.py   (despues de src/04_controles.py)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb

import config as c

# Leidos del archivo de marzo del portal el 28-dic-2026
CONTROL_MARZO = {"Procesos": 8273, "Ítems": 9281, "Procesos con ítem DESIERTO": 1197}
ICONO = {"pasa": "✅ pasa", "advertencia": "⚠️ advertencia", "error": "❌ error"}
CUOTA = """
    WITH x AS (SELECT p.es_consorcio AS con, f.{monto} AS m, row_number() OVER (ORDER BY f.{monto} DESC NULLS LAST) AS k
               FROM oro.fct_adjudicacion f JOIN oro.dim_proveedor p USING (id_proveedor)
               JOIN oro.dim_procedimiento d USING (id_procedimiento) WHERE {filtro})
    SELECT count(*), round(sum(m) / 1e6)::BIGINT, 100 * sum(m) FILTER (con) / sum(m),
           100 * sum(m) FILTER (k <= 10) / sum(m), 100 * sum(m) FILTER (con AND k > 10) / sum(m) FILTER (k > 10) FROM x"""
ESCENARIOS = [
    ("Todas las adjudicaciones publicadas", "true", "monto_adjudicado_pen"),
    ("**Solo vigentes** (la que usamos)", "es_vigente", "monto_adjudicado_pen"),
    ("Vigentes, sin ítems repetidos", "es_vigente AND NOT tiene_item_repetido", "monto_adjudicado_pen"),
    ("Monto de contratos firmados", "n_contratos > 0", "monto_contratado_pen"),
    ("Vigentes, solo obras", "es_vigente AND d.categoria = 'works'", "monto_adjudicado_pen"),
    ("Vigentes, sin obras", "es_vigente AND d.categoria <> 'works'", "monto_adjudicado_pen"),
]


def tabla(cabecera, filas):
    def f(x):
        return "" if x is None else f"{x:,}" if isinstance(x, int) else str(x)
    return "\n".join(["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
                     + ["| " + " | ".join(map(f, r)) + " |" for r in filas])


def porcentaje(x):
    return f"{x:.1f} %"


def conclusion(r):
    if r["estado"] == "error":
        return "Error nuestro"
    return "Viene de la fuente" if r["malas"] else "Sin casos"


def main():
    res = json.loads(c.CONTROLES.read_text(encoding="utf-8"))
    man = json.loads(c.MANIFIESTO.read_text(encoding="utf-8"))
    con = duckdb.connect(str(c.BASE), read_only=True)
    con.execute(f"CREATE TEMP VIEW bronce AS SELECT * FROM read_parquet('{(c.BRONCE / '*.parquet').as_posix()}')")
    total_bronce, del_anio = con.execute(
        f"SELECT count(*), count(*) FILTER (left(mes_origen, 4) = '{c.ANIO}') FROM bronce").fetchone()
    por_mes = "SELECT mes_origen m, count(*) n FROM {} JOIN plata.procesos USING (ocid) GROUP BY 1"
    meses = con.execute(f"""
        WITH b AS (SELECT mes_origen m, count(DISTINCT ocid) n FROM bronce GROUP BY 1),
             p AS (SELECT mes_origen m, count(*) n, count(*) FILTER (NOT monto_informado) sm FROM plata.procesos GROUP BY 1),
             i AS ({por_mes.format("plata.items")}), a AS ({por_mes.format("plata.adjudicaciones")}),
             k AS ({por_mes.format("plata.contratos")}),
             o AS (SELECT mes_origen m, count(*) n, count(*) FILTER (tiene_desierto) d FROM oro.fct_proceso GROUP BY 1)
        SELECT m, b.n, p.n, o.n, i.n, a.n, k.n, o.d, p.sm
        FROM p JOIN b USING (m) JOIN o USING (m) LEFT JOIN i USING (m) LEFT JOIN a USING (m) LEFT JOIN k USING (m)
        ORDER BY m""").fetchall()
    meses.append(("**Total**", *[sum(r[j] or 0 for r in meses) for j in range(1, 9)]))
    marzo = next(r for r in meses if r[0] == "2026-03")
    medido = dict(zip(CONTROL_MARZO, (marzo[2], marzo[4], marzo[7]), strict=True))
    solo_conv, rep = con.execute("""
        SELECT (SELECT count(*) FROM plata.items JOIN plata.procesos USING (ocid)
                WHERE strftime(fecha_convocatoria, '%Y-%m') = '2026-03'),
               (SELECT count(*) - count(DISTINCT id_item) FROM plata.items JOIN plata.procesos USING (ocid)
                WHERE mes_origen = '2026-03')""").fetchone()
    tablas = [(f"{e}.{t}", con.execute(f"SELECT count(*) FROM {e}.{t}").fetchone()[0]) for e, t in con.execute(
        """SELECT schema_name, table_name FROM duckdb_tables() WHERE schema_name IN ('plata','oro')
           ORDER BY schema_name DESC, table_name""").fetchall()]
    ganadores = con.execute("""SELECT tipo_proveedor, count(DISTINCT id_proveedor), count(*),
        round(sum(monto_adjudicado_pen) / 1e6)::BIGINT FROM oro.fct_adjudicacion JOIN oro.dim_proveedor USING (id_proveedor)
        WHERE es_vigente GROUP BY 1 ORDER BY 3 DESC""").fetchall()
    cuotas = []
    for nombre, filtro, monto in ESCENARIOS:
        n, total, cuota, top, sin_top = con.execute(CUOTA.format(filtro=filtro, monto=monto)).fetchone()
        cuotas.append((nombre, n, total, porcentaje(cuota), porcentaje(top), porcentaje(sin_top)))

    cuenta = {e: sum(r["estado"] == e for r in res) for e in ICONO}
    avisos = sorted((r for r in res if r["estado"] == "advertencia"), key=lambda r: -r["malas"])
    fuente = sorted((r for r in res if r["clase"] == "fuente"), key=lambda r: -r["malas"])
    cabecera_mes = ["Mes", "Bronce: procesos", "Plata: procesos", "Oro: procesos", "Ítems", "Adjudicaciones",
                    "Contratos", "Procesos con DESIERTO", "Procesos sin monto"]

    (c.DOCS / "origen_de_las_fallas.md").write_text(f"""# ¿De quién es el error: de la fuente o nuestro?

Generado por `src/05_reporte.py`. Cada regla se contó dos veces por caminos separados:

1. **En el archivo original**, con `src/origen.py`: Python puro sobre el archivo descargado, sin DuckDB, SQL ni bronce.
2. **En nuestras tablas**, con `src/04_controles.py`: SQL sobre plata.

Si los números coinciden, la incoherencia ya venía publicada. Si no, el error sería nuestro y el pipeline se detiene.

{tabla(["Regla", "En el original", "En nuestras tablas", "Conclusión"],
       [(r["regla"], r["original"], r["malas"], conclusion(r)) for r in fuente])}

**Límite de esta comprobación:** demuestra que no introdujimos la incoherencia al transformar. No dice por qué existe en el
SEACE, ni descarta un cambio hecho por Open Contracting Partnership al republicar el archivo.
""", encoding="utf-8")

    (c.DOCS / "reporte_calidad.md").write_text(f"""# Reporte de calidad de datos

Generado por `src/05_reporte.py`. Los números salen de la última corrida, salvo los valores de control de marzo.

**Resultado: {len(res)} controles. {cuenta["pasa"]} pasan, {cuenta["advertencia"]} son advertencias
y {cuenta["error"]} son errores.**

- **Error:** clave duplicada, conteos que no cuadran entre capas, dato personal visible o incoherencia creada por nosotros.
  Detiene el pipeline y la base no se publica.
- **Advertencia:** incoherencia que ya venía en el archivo original, [comprobada regla por regla](origen_de_las_fallas.md).
  Se cuenta y se muestra. La tolerancia es cero en todas las reglas.

## Advertencias

{tabla(["Regla", "Incumplen", "Revisadas", "%"],
       [(r["regla"], r["malas"], r["total"], f"{100 * r['malas'] / r['total']:.2f} %") for r in avisos])}

**Los montos en cero son esperables, no un descuido.** La
[política de publicación del OECE](https://contratacionesabiertas.oece.gob.pe/downloads/politica_publicacion.pdf)
(sección "Exclusiones y Omisiones") indica que esos campos valen cero hasta la buena pro, y cita el numeral 53.4 del
artículo 53 del Reglamento de la Ley 32069: no es obligatorio dar a conocer la cuantía durante la selección, salvo que
sirva de referencia para presentar ofertas. La cita se tomó de la política, no del texto del Reglamento.

## Archivos cargados

{tabla(["Archivo", "Bytes", "SHA-256", "Modificado en origen", "Descargado (UTC)"],
       [(n, m["bytes"], f"`{m['sha256'][:16]}…`", m["modificado_en_origen"], m["descargado_utc"]) for n, m in man.items()])}

El archivo "2026" agrupa por fecha de actualización, no de convocatoria: trae {total_bronce:,} procesos, de los que
{del_anio:,} se convocaron en {c.ANIO}. Bronce los conserva todos; plata y oro usan solo los de {c.ANIO}.

## Conteos por mes y capa

{tabla(cabecera_mes, meses)}

- **Octubre está incompleto**: la recolección es del 4 de octubre. Faltan noviembre y diciembre.
- **Los últimos meses no son comparables con los primeros**: muchos procesos seguían abiertos. Tienen menos desiertos y
  contratos porque aún no terminaban, no porque hayan ido mejor.

## Comparación con los valores de control (marzo 2026)

{tabla(["Medida", "Portal, 28 dic", "Este proyecto, 4 oct", "Diferencia", "%"],
       [(k, v, medido[k], f"{medido[k] - v:+,}", f"{100 * (medido[k] - v) / v:+.2f} %") for k, v in CONTROL_MARZO.items()])}

Llama la atención que la foto antigua tenga más ítems. Lo que se pudo comprobar:

- **No son repetidos.** No hay procesos duplicados ni ítems duplicados dentro de un proceso. {rep} identificadores de ítem
  aparecen en dos procesos distintos; quitarlos no explica la diferencia.
- **La regla del mes pesa más que la diferencia.** Contando solo procesos con fecha de convocatoria en marzo serían
  {solo_conv:,} ítems; con la regla del portal son {medido["Ítems"]:,}. Un criterio algo distinto bastaría para explicarla.
- **La causa exacta no se sabe.** Haría falta comparar proceso por proceso con el archivo de marzo del portal.

## Quién gana

Solo adjudicaciones **vigentes**: todos sus ítems están contratados, consentidos o adjudicados. El portal conserva también
las de ítems que después se anularon, quedaron desiertos o están en apelación; sumarlas inflaría el total.

{tabla(["Tipo", "Ganadores distintos", "Adjudicaciones", "Millones de soles"], ganadores)}

### ¿Cuánto del dinero va a consorcios?

{tabla(["Cómo se cuenta", "Adjudicaciones", "Millones de soles", "% a consorcios", "Peso de las 10 mayores",
        "% a consorcios sin las 10 mayores"], cuotas)}

La conclusión "más de la mitad del dinero" se mantiene en todos los recuentos generales, pero **se debe a las obras**. Fuera
de las obras, los consorcios reciben una parte mucho menor. Ninguna adjudicación tiene más de un proveedor, así que nada se
cuenta dos veces por ese motivo. Todo está en soles; los montos sin tipo de cambio publicado quedan fuera. Es una descripción
de lo publicado hasta el 4 de octubre, no una prueba de que asociarse aumente la probabilidad de ganar.

## Todos los controles

{tabla(["Resultado", "Clase", "Control", "Incumplen", "Revisadas"],
       [(ICONO[r["estado"]], r["clase"], r["regla"], r["malas"], r["total"]) for r in res])}

## Filas por tabla

{tabla(["Tabla", "Filas"], tablas)}
""", encoding="utf-8")
    print(f"Reporte listo: {cuenta}")


if __name__ == "__main__":
    main()
