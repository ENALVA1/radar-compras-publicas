"""Genera docs/reporte_calidad.md con los resultados REALES de la ultima corrida.

Uso:  python -m pytest ; python -I src/04_reporte.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as c
import duckdb

# Leidos del archivo de marzo del portal el 28-dic-2026
CONTROL_MARZO = {"Procesos": 8273, "Ítems": 9281, "Procesos con ítem DESIERTO": 1197}


def tabla(cabecera, filas):
    def f(x):
        return "" if x is None else f"{x:,}" if isinstance(x, int) else str(x)
    return "\n".join(["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
                     + ["| " + " | ".join(map(f, r)) + " |" for r in filas])


def main():
    res = json.loads((c.PROCESADO / "resultados_pruebas.json").read_text(encoding="utf-8"))
    man = json.loads(c.MANIFIESTO.read_text(encoding="utf-8"))
    con = duckdb.connect(str(c.BASE), read_only=True)
    con.execute(f"CREATE TEMP VIEW bronce AS SELECT * FROM read_parquet('{(c.BRONCE / '*.parquet').as_posix()}')")
    total_bronce, de_2026 = con.execute(
        "SELECT count(*), count(*) FILTER (mes_origen LIKE '2026-%') FROM bronce").fetchone()
    meses = con.execute("""
        WITH b AS (SELECT mes_origen m, count(DISTINCT ocid) n FROM bronce WHERE mes_origen LIKE '2026-%' GROUP BY 1),
             p AS (SELECT mes_origen m, count(*) n, count(*) FILTER (NOT monto_informado) sm FROM plata.procesos GROUP BY 1),
             i AS (SELECT mes_origen m, count(*) n FROM plata.items JOIN plata.procesos USING (ocid) GROUP BY 1),
             a AS (SELECT mes_origen m, count(*) n FROM plata.adjudicaciones JOIN plata.procesos USING (ocid) GROUP BY 1),
             k AS (SELECT mes_origen m, count(*) n FROM plata.contratos JOIN plata.procesos USING (ocid) GROUP BY 1),
             o AS (SELECT mes_origen m, count(*) n, count(*) FILTER (tiene_desierto) d FROM oro.fct_proceso GROUP BY 1)
        SELECT m, b.n, p.n, o.n, i.n, a.n, k.n, o.d, p.sm
        FROM b JOIN p USING (m) JOIN o USING (m) LEFT JOIN i USING (m) LEFT JOIN a USING (m) LEFT JOIN k USING (m)
        ORDER BY m""").fetchall()
    meses.append(("**Total**", *[sum(r[j] or 0 for r in meses) for j in range(1, 9)]))
    marzo = next(r for r in meses if r[0] == "2026-03")
    medido = dict(zip(CONTROL_MARZO, (marzo[2], marzo[4], marzo[7])))
    tablas = [(f"{e}.{t}", con.execute(f"SELECT count(*) FROM {e}.{t}").fetchone()[0]) for e, t in con.execute(
        """SELECT schema_name, table_name FROM duckdb_tables() WHERE schema_name IN ('plata','oro')
           ORDER BY schema_name DESC, table_name""").fetchall()]
    ganadores = con.execute("""SELECT tipo_proveedor, count(DISTINCT id_proveedor), count(*),
        round(sum(monto_adjudicado_pen) / 1e6)::BIGINT FROM oro.fct_adjudicacion JOIN oro.dim_proveedor USING (id_proveedor)
        GROUP BY 1 ORDER BY 3 DESC""").fetchall()

    fallan = [r for r in res if r["estado"] != "passed"]
    bien = len(res) - len(fallan)
    del_origen = sum(r.get("grupo") == "origen" for r in fallan)
    signo = {"passed": "✅ pasa", "failed": "❌ falla"}
    pct = lambda r: f"{100 * r['malas'] / r['total']:.2f} %" if r.get("total") else ""
    archivos = [(n, m["bytes"], f"`{m['sha256'][:16]}…`", m["modificado_en_origen"], m["descargado_utc"])
                for n, m in man.items()]

    (c.DOCS / "reporte_calidad.md").write_text(f"""# Reporte de calidad de datos

Generado por `src/04_reporte.py`. Los números salen de la última corrida; ninguno está escrito a mano,
salvo los valores de control.

**Resultado: {bien} de {len(res)} pruebas pasan y {len(fallan)} fallan.** De las que fallan, {del_origen} señalan
incoherencias en los datos publicados y {len(fallan) - del_origen} son errores de este código. La tolerancia es cero en todas:
las fallas del origen se dejan en rojo a propósito.

## Archivos cargados

{tabla(["Archivo", "Bytes", "SHA-256", "Modificado en origen", "Descargado (UTC)"], archivos)}

El archivo "2026" agrupa por fecha de actualización, no de convocatoria: trae {total_bronce:,} procesos, de los que
{de_2026:,} se convocaron en 2026. Bronce los conserva todos; plata y oro usan solo los de 2026.

## Conteos por mes y capa

{tabla(["Mes", "Bronce: procesos", "Plata: procesos", "Oro: procesos", "Ítems", "Adjudicaciones", "Contratos", "Procesos con DESIERTO", "Procesos sin monto"], meses)}

- **Octubre está incompleto**: la recolección es del 4 de octubre. Faltan noviembre y diciembre.
- **Los últimos meses no son comparables con los primeros**: muchos procesos de agosto y septiembre seguían abiertos,
  así que tienen menos desiertos y contratos porque aún no terminaban, no porque hayan ido mejor.

## Comparación con los valores de control (marzo 2026)

{tabla(["Medida", "Portal, 28 dic", "Este proyecto, 4 oct", "Diferencia", "%"],
       [(k, v, medido[k], f"{medido[k] - v:+,}", f"{100 * (medido[k] - v) / v:+.2f} %") for k, v in CONTROL_MARZO.items()])}

Son dos fotos del mismo mes con casi tres meses de distancia, así que no tienen por qué coincidir.
La causa exacta de cada diferencia no se comprobó: haría falta el archivo de marzo del portal.

## Pruebas que fallan

{tabla(["Regla", "Filas que incumplen", "Revisadas", "%", "Grupo"],
       [(r["descripcion"], r["malas"], r["total"], pct(r), r["grupo"]) for r in sorted(fallan, key=lambda r: -r["malas"])])}

## Todas las pruebas

{tabla(["Resultado", "Grupo", "Prueba", "Incumplen", "Revisadas"],
       [(signo[r["estado"]], r["grupo"], r["descripcion"], r["malas"], r["total"]) for r in res])}

## Quién gana

{tabla(["Tipo", "Ganadores distintos", "Adjudicaciones", "Millones de soles"], ganadores)}

Montos no convertibles a soles quedan fuera de la suma. "Otro" son códigos que no son RUC peruanos válidos.

## Filas por tabla

{tabla(["Tabla", "Filas"], tablas)}
""", encoding="utf-8")
    print(f"{bien} pasan, {len(fallan)} fallan -> docs/reporte_calidad.md")


if __name__ == "__main__":
    main()
