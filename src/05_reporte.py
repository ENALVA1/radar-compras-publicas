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
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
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


def exigir(condicion, frase):
    """Las conclusiones redactadas a mano solo se publican si los datos las sostienen."""
    if not condicion:
        raise SystemExit(f"Una frase del reporte ya no es cierta: {frase}. Revisa el texto antes de publicarlo.")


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

    corte = c.fecha_recoleccion()
    fecha = f"{corte.day} de {MESES[corte.month - 1]} de {corte.year}"
    ultimo = con.execute("SELECT max(fecha_publicacion) FROM oro.fct_proceso").fetchone()[0]
    ultimo = f"{ultimo.day} de {MESES[ultimo.month - 1]}"
    faltan = [MESES[m - 1] for m in range(1, 13) if f"{c.ANIO}-{m:02}" not in {r[0] for r in meses}]
    abiertos = con.execute("""SELECT mes_origen, 100.0 * count(*) FILTER (ocid IN
        (SELECT ocid FROM plata.items WHERE estado_ocds = 'active')) / count(*) FROM plata.procesos
        GROUP BY 1 ORDER BY 1""").fetchall()
    completo = [r for r in abiertos if r[0] < f"{corte:%Y-%m}"]
    (mes_ini, ab_ini), (mes_fin, ab_fin) = completo[0], completo[-1]
    cero, cero_adj, cero_abierto = con.execute("""
        SELECT count(*), count(*) FILTER (adj), count(*) FILTER (NOT adj AND abierto) FROM (
            SELECT EXISTS (SELECT 1 FROM plata.adjudicaciones a WHERE a.ocid = p.ocid) AS adj,
                   EXISTS (SELECT 1 FROM plata.items i WHERE i.ocid = p.ocid AND i.estado LIKE 'CONVOCADO%') AS abierto
            FROM plata.procesos p WHERE NOT monto_informado)""").fetchone()
    max_prov, sin_cambio = con.execute("""SELECT
        (SELECT max(n) FROM (SELECT count(*) n FROM plata.adjudicacion_proveedor GROUP BY ocid, id_adjudicacion)),
        (SELECT count(*) FROM plata.adjudicaciones WHERE monto IS NOT NULL AND monto_pen IS NULL)""").fetchone()
    repite = dict((t, (n, m)) for t, n, m in con.execute("""
        SELECT tipo_proveedor, count(*), count(*) FILTER (n > 1) FROM (
            SELECT id_proveedor, count(*) n FROM oro.fct_adjudicacion GROUP BY 1)
        JOIN oro.dim_proveedor USING (id_proveedor) GROUP BY 1""").fetchall())
    # Nombre normalizado: sin tildes, signos ni la palabra "consorcio"
    nombres_rep, codigos_rep = con.execute("""
        SELECT count(*), sum(n)::BIGINT FROM (SELECT count(*) n FROM (
            SELECT trim(regexp_replace(regexp_replace(upper(strip_accents(nombre)), '[^A-Z0-9]+', ' ', 'g'),
                        '^(EL )?CONSORCIO | CONSORCIO$', '', 'g')) k
            FROM oro.dim_proveedor WHERE es_consorcio AND nombre NOT LIKE '[TEXTO%') GROUP BY k HAVING n > 1)""").fetchone()
    otro_anio = con.execute(f"""SELECT count(*) FROM bronce
        WHERE left(json_extract_string(documento, '$.date'), 4) <> '{c.ANIO}'""").fetchone()[0]

    general, obras, resto = [float(x[3].split()[0]) for x in cuotas[:4]], cuotas[4], cuotas[5]
    dif_items = medido["Ítems"] - CONTROL_MARZO["Ítems"]
    exigir(min(general) > 50, "más de la mitad del dinero va a consorcios en todos los recuentos generales")
    exigir(float(obras[3].split()[0]) > 50 > float(resto[3].split()[0]), "la mayoría de consorcios se debe a las obras")
    exigir(max_prov == 1, "ninguna adjudicación tiene más de un proveedor")
    exigir(repite["consorcio"][1] == 0, "ningún código de consorcio gana más de una vez")
    exigir(cero == cero_adj + cero_abierto, "todo proceso sin monto ni adjudicación tiene ítems convocados")
    exigir(otro_anio == 0, "el archivo agrupa por fecha de actualización")
    exigir(ab_fin > ab_ini, "los últimos meses tienen más procesos abiertos que los primeros")
    exigir(rep < dif_items < medido["Ítems"] - solo_conv, "la diferencia de ítems de marzo no se explica por repetidos")
    exigir(corte.day < 28, "el último mes está incompleto")
    exigir(repite["empresa"][1] > 0, "hay empresas que ganan más de una vez")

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

**Montos en cero: {cero:,} procesos, y la reserva explica casi todos, no todos.** La
[política de publicación del OECE](https://contratacionesabiertas.oece.gob.pe/downloads/politica_publicacion.pdf)
(sección "Exclusiones y Omisiones") indica que esos campos valen cero hasta la buena pro, y cita el numeral 53.4 del
artículo 53 del Reglamento de la Ley 32069: no es obligatorio dar a conocer la cuantía durante la selección, salvo que
sirva de referencia para presentar ofertas. La cita se tomó de la política, no del texto del Reglamento.

- **{cero_abierto:,}** no tienen adjudicación y mantienen algún ítem convocado: es lo que se espera con la reserva.
- **{cero_adj:,}** ya tienen al menos una adjudicación y siguen en cero. La reserva no basta para explicarlos y no se
  conoce la causa.

## Archivos cargados

{tabla(["Archivo", "Bytes", "SHA-256", "Modificado en origen", "Descargado (UTC)"],
       [(n, m["bytes"], f"`{m['sha256'][:16]}…`", m["modificado_en_origen"], m["descargado_utc"]) for n, m in man.items()])}

El archivo "2026" agrupa por fecha de actualización, no de convocatoria: trae {total_bronce:,} procesos, de los que
{del_anio:,} se convocaron en {c.ANIO}. Bronce los conserva todos; plata y oro usan solo los de {c.ANIO}.

## Conteos por mes y capa

{tabla(cabecera_mes, meses)}

- **{MESES[corte.month - 1].capitalize()} está incompleto**: la copia de los datos es del {fecha}
  y el último proceso que contiene se publicó el {ultimo}.
  Meses sin datos: {", ".join(faltan) or "ninguno"}.
- **Los últimos meses no son comparables con los primeros**: en {mes_fin}, el {ab_fin:.0f} % de los procesos
  tenía ítems abiertos, frente al {ab_ini:.0f} % en {mes_ini}.
  Tener menos desiertos o contratos no indica que hayan ido mejor.

## Comparación con los valores de control (marzo 2026)

{tabla(["Medida", "Portal, 28 dic", f"Este proyecto, {corte.day} {MESES[corte.month - 1][:3]}", "Diferencia", "%"],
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

{tabla(["Tipo", "Códigos distintos", "Adjudicaciones", "Millones de soles"], ganadores)}

**No compares los códigos distintos de consorcios con los de empresas.** El RUC de una empresa es siempre el mismo; el código
de un consorcio parece asignarse de nuevo en cada participación:

- Contando todas las adjudicaciones, de {repite["consorcio"][0]:,} códigos de consorcio,
  {repite["consorcio"][1]} ganan más de una vez.
  De {repite["empresa"][0]:,} empresas, lo hacen {repite["empresa"][1]:,}.
- {nombres_rep:,} nombres de consorcio, ya normalizados, aparecen con más de un código ({codigos_rep:,} códigos en total).
  Un mismo nombre tampoco prueba que sea el mismo consorcio.

Con estos datos **no se sabe cuántas veces gana un mismo consorcio ni qué empresas lo integran**.

### ¿Cuánto del dinero va a consorcios?

{tabla(["Cómo se cuenta", "Adjudicaciones", "Millones de soles", "% a consorcios", "Peso de las 10 mayores",
        "% a consorcios sin las 10 mayores"], cuotas)}

La conclusión "más de la mitad del dinero" se mantiene en todos los recuentos generales, pero **se debe a las obras**. Fuera
de las obras, los consorcios reciben una parte mucho menor. Ninguna adjudicación tiene más de un proveedor, así que nada se
cuenta dos veces por ese motivo. Todo está en soles; quedan fuera {sin_cambio} montos sin tipo de
cambio publicado. Es una descripción de la copia del {fecha},
no una prueba de que asociarse aumente la probabilidad de ganar.

## Todos los controles

{tabla(["Resultado", "Clase", "Control", "Incumplen", "Revisadas"],
       [(ICONO[r["estado"]], r["clase"], r["regla"], r["malas"], r["total"]) for r in res])}

## Filas por tabla

{tabla(["Tabla", "Filas"], tablas)}
""", encoding="utf-8")
    # El README se escribe a mano: avisa si alguna de sus cifras quedo vieja.
    especial = con.execute("""SELECT count(*) FROM plata.contratos t JOIN plata.procesos p USING (ocid)
        WHERE t.fecha_firma < coalesce(p.fecha_convocatoria, p.fecha_publicacion::DATE)
          AND p.procedimiento = 'Regímen Especial'""").fetchone()[0]  # escrito asi en la fuente
    cifras = [f"{n:,}" for _, n in tablas if _.startswith("oro.")] + [f"{x:,}" for x in (
        cero, cero_abierto, cero_adj, especial, repite["consorcio"][0], repite["empresa"][1])]
    cifras += [f"{float(x[3].split()[0]):.0f} %" for x in (cuotas[1], obras, resto)] + [fecha]
    cifras += [f"{next(r['malas'] for r in res if 'se firma antes' in r['regla']):,}", f"{len(res)}: pasan {cuenta['pasa']}"]
    viejas = [x for x in cifras if x not in (c.RAIZ / "README.md").read_text(encoding="utf-8")]
    if viejas:
        print("AVISO: el README no contiene estas cifras actuales:", viejas)
    print(f"Reporte listo: {cuenta}")


if __name__ == "__main__":
    main()
