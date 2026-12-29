"""Compara DuckDB (laptop) con Databricks (nube) y escribe docs/comparacion_databricks.md.

Uso:  python -I src/10_comparar_databricks.py   (despues de ejecutar el job)

No corrige nada: si algo difiere, lo muestra y termina con error.
"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb

import config as c

# Consultas escritas para que las dos bases las entiendan igual. {b} y {o} son los esquemas plata y oro.
POR_MES = {
    "Procesos": ("SELECT mes_origen, count(*) FROM {b}.procesos GROUP BY 1", 0),
    "Ítems": ("SELECT mes_origen, count(*) FROM {b}.items i JOIN {b}.procesos p ON p.ocid = i.ocid GROUP BY 1", 0),
    "Adjudicaciones": ("SELECT mes_origen, count(*) FROM {b}.adjudicaciones a JOIN {b}.procesos p ON p.ocid = a.ocid"
                       " GROUP BY 1", 0),
    "Contratos": ("SELECT mes_origen, count(*) FROM {b}.contratos k JOIN {b}.procesos p ON p.ocid = k.ocid GROUP BY 1", 0),
    "Monto convocado (S/)": ("SELECT mes_origen, sum(monto_pen) FROM {b}.procesos GROUP BY 1", 0.05),
    "Monto adjudicado vigente (S/)": ("SELECT p.mes_origen, sum(a.monto_adjudicado_pen) FROM {o}.fct_adjudicacion a"
        " JOIN {o}.fct_proceso p ON p.ocid = a.ocid WHERE a.es_vigente GROUP BY 1", 0.05),
    "Monto contratado (S/)": ("SELECT mes_origen, sum(k.monto_pen) FROM {b}.contratos k JOIN {b}.procesos p"
                              " ON p.ocid = k.ocid GROUP BY 1", 0.05),
    "Tasa de desiertos sobre cerrados (%)": ("SELECT mes_origen, 100.0 * sum(CASE WHEN tiene_desierto THEN 1 ELSE 0 END)"
        " / count(*) FROM {o}.fct_proceso WHERE esta_cerrado GROUP BY 1", 1e-6),
    "Adjudicado a consorcios (%)": ("SELECT p.mes_origen, 100.0 * sum(CASE WHEN d.tipo_proveedor = 'consorcio' THEN"
        " a.monto_adjudicado_pen END) / sum(a.monto_adjudicado_pen) FROM {o}.fct_adjudicacion a"
        " JOIN {o}.fct_proceso p ON p.ocid = a.ocid JOIN {o}.dim_proveedor d ON d.id_proveedor = a.id_proveedor"
        " WHERE a.es_vigente GROUP BY 1", 1e-6),
}
# Totales iguales podrian esconder errores que se compensan: tambien se compara fila por fila.
# El monto (cuarta columna) se compara completo, sin redondear: DuckDB y Databricks redondean
# distinto el medio centimo (10070.925) y eso mostraria diferencias que no existen.
FILAS = {
    "fct_proceso": """SELECT ocid, id_entidad, CAST(fecha_publicacion AS STRING), monto_pen,
        n_items, n_items_desiertos, n_items_abiertos FROM {o}.fct_proceso""",
    "fct_adjudicacion": """SELECT id_adjudicacion, id_proveedor, CAST(fecha_adjudicacion AS STRING),
        monto_adjudicado_pen, CAST(es_vigente AS STRING), n_contratos, ocid
        FROM {o}.fct_adjudicacion""",
}


def comparar(local, nube, tolerancia):
    """Devuelve las claves cuyo valor difiere mas que la tolerancia, o que faltan en un lado."""
    return sorted(k for k in set(local) | set(nube)
                  if k not in local or k not in nube or abs(float(local[k] or 0) - float(nube[k] or 0)) > tolerancia)


def normalizar(filas):
    """La nube devuelve todo como texto: el monto pasa a numero y lo demas, a texto."""
    return {tuple("" if v is None else float(v) if i == 3 else str(v) for i, v in enumerate(f)) for f in filas}


def consultar_nube(w, warehouse, sql):
    from databricks.sdk.service.sql import StatementState
    r = w.statement_execution.execute_statement(sql, warehouse, wait_timeout="50s")
    if r.status.state != StatementState.SUCCEEDED:
        raise SystemExit(f"La consulta no termino: {r.status.state} {r.status.error and r.status.error.message}")
    filas, parte = list(r.result.data_array or []), r.result
    while parte.next_chunk_index is not None:
        parte = w.statement_execution.get_statement_result_chunk_n(r.statement_id, parte.next_chunk_index)
        filas += parte.data_array or []
    return filas


def tabla(cabecera, filas):
    def f(x):
        return f"{x:,}" if isinstance(x, int) else f"{x:,.2f}" if isinstance(x, float) else str(x)
    return "\n".join(["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
                     + ["| " + " | ".join(map(f, x)) + " |" for x in filas])


def main():
    w = importlib.import_module("08_databricks").cliente()
    warehouse = next(iter(w.warehouses.list())).id
    con = duckdb.connect(str(c.BASE), read_only=True, config=c.LIMITES)
    aqui = {"b": "plata", "o": "oro"}
    alla = {"b": "workspace.radar_plata", "o": "workspace.radar_oro"}
    resumen, detalle, diferencias = [], [], 0
    for nombre, (sql, tolerancia) in POR_MES.items():
        local = dict(con.execute(sql.format(**aqui)).fetchall())
        nube = {m: float(v or 0) for m, v in consultar_nube(w, warehouse, sql.format(**alla))}
        malos = comparar(local, nube, tolerancia)
        diferencias += len(malos)
        entero = tolerancia == 0
        if "%" not in nombre:
            a, b = sum(v or 0 for v in local.values()), sum(nube.values())
            resumen.append((nombre, int(a) if entero else float(a), int(b) if entero else b, len(malos)))
        for mes in sorted(set(local) | set(nube)):
            a, b = local.get(mes) or 0, nube.get(mes, 0)
            detalle.append((nombre, mes, int(a) if entero else float(a), int(b) if entero else b,
                            "difiere" if mes in malos else "igual"))
    for nombre, sql in (
            ("Tasa de desiertos sobre cerrados (%)", "SELECT 100.0 * sum(CASE WHEN tiene_desierto THEN 1 ELSE 0 END)"
             " / count(*) FROM {o}.fct_proceso WHERE esta_cerrado"),
            ("Adjudicado a consorcios (%)", "SELECT 100.0 * sum(CASE WHEN d.tipo_proveedor = 'consorcio' THEN"
             " a.monto_adjudicado_pen END) / sum(a.monto_adjudicado_pen) FROM {o}.fct_adjudicacion a"
             " JOIN {o}.dim_proveedor d ON d.id_proveedor = a.id_proveedor WHERE a.es_vigente")):
        a = float(con.execute(sql.format(**aqui)).fetchone()[0])
        b = float(consultar_nube(w, warehouse, sql.format(**alla))[0][0])
        meses = sum(1 for d in detalle if d[0] == nombre and d[4] == "difiere")
        diferencias += abs(a - b) > 1e-6
        resumen.append((nombre, a, b, meses))
    por_fila = []
    for nombre, sql in FILAS.items():
        local = normalizar(con.execute(sql.format(**aqui)).fetchall())
        nube = normalizar(consultar_nube(w, warehouse, sql.format(**alla)))
        por_fila.append((nombre, len(local), len(nube), len(local ^ nube)))
        diferencias += len(local ^ nube)
    cargas = consultar_nube(w, warehouse, """SELECT date_format(from_utc_timestamp(momento, 'America/Lima'),
        'dd/MM/yyyy HH:mm'),
        meses_cargados, filas_escritas, filas_en_tabla FROM workspace.radar_bronce.cargas ORDER BY momento""")
    controles = consultar_nube(w, warehouse, """SELECT date_format(from_utc_timestamp(momento, 'America/Lima'),
        'dd/MM/yyyy HH:mm'), capa, count(*), count_if(correcto) FROM workspace.radar_oro.controles
        GROUP BY momento, capa ORDER BY momento""")
    corte = c.fecha_recoleccion()
    (c.DOCS / "comparacion_databricks.md").write_text(f"""# DuckDB y Databricks: ¿dan lo mismo?

Generado por `src/10_comparar_databricks.py` con datos hasta el {corte.day}/{corte.month}/{corte.year}.

**Diferencias encontradas: {diferencias}.** Las transformaciones se escribieron dos veces: en SQL para DuckDB y en PySpark y
SQL para Databricks. Las dos parten del mismo archivo original y aplican las mismas reglas, así que esto comprueba que
ambas versiones hacen lo mismo; no comprueba que las reglas sean las correctas.

## Totales

{tabla(["Medida", "DuckDB", "Databricks", "Meses que difieren"], resumen)}

## Fila por fila

Totales iguales pueden esconder errores que se compensan. Por eso también se compara cada fila, con su entidad o ganador,
fecha, monto sin redondear y estado:

{tabla(["Tabla", "Filas en DuckDB", "Filas en Databricks", "Filas distintas"], por_fila)}

La primera versión de esta comparación redondeaba a céntimos y mostraba 5 adjudicaciones en dólares distintas por un
céntimo. El valor guardado era idéntico (por ejemplo, 10070.925); cada motor redondea distinto el medio céntimo.

## Repetir el job no duplica datos

{tabla(["Ejecución (hora de Lima)", "Meses cargados", "Filas escritas", "Filas en bronce"], cargas)}

Una ejecución sin archivos nuevos carga 0 meses y la tabla conserva el mismo número de filas.

{tabla(["Controles (hora de Lima)", "Capa", "Controles", "Correctos"], controles)}

## Un control detiene el job: falla provocada

El 28/12/2026 se subió **a propósito** un lote con un total falso: un proceso de más en mayo (7,636 en lugar de 7,635). Los
archivos de datos eran los mismos. El job se activó solo y pasó esto:

| Tarea | Resultado |
|---|---|
| bronce | Correcta: reconoció los archivos y cargó 0 meses |
| plata | Correcta: reconstruyó las tablas con los mismos datos |
| controles_plata | **Falló en sus dos intentos:** "procesos 2026-05: esperado 7636.0, obtenido 7635.0" |
| oro | No se ejecutó |
| controles_oro | No se ejecutó |

Las siete tablas del modelo en oro conservaron la misma versión de Delta. Por eso hay dos filas con 99 de 100 controles
correctos en la tabla anterior. Después se borró el lote de prueba y el job volvió a terminar bien.

Límite: el control protege a oro, no a plata, que ya se había reconstruido cuando se detectó la falla.

## Detalle por mes

{tabla(["Medida", "Mes", "DuckDB", "Databricks", "Resultado"], detalle)}
""", encoding="utf-8")
    print(tabla(["Medida", "DuckDB", "Databricks", "Meses que difieren"], resumen), por_fila, cargas, controles, sep="\n")
    if diferencias:
        raise SystemExit(f"Hay {diferencias} diferencias: revisar docs/comparacion_databricks.md")


if __name__ == "__main__":
    main()
