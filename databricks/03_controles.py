"""Controles: si algo no cuadra, la tarea falla y las siguientes no se ejecutan.

Uso en el job:  03_controles.py plata   (antes de construir oro)
                03_controles.py oro     (al final)
Compara con totales_esperados.json, que la laptop calculo con DuckDB, y guarda cada
resultado en radar_oro.controles antes de decidir si se detiene.
"""
import json
import sys

from pyspark.sql import SparkSession

spark = SparkSession.builder.getOrCreate()
capa = sys.argv[1]
lote = spark.sql("SELECT max_by(lote, momento) FROM workspace.radar_bronce.cargas").first()[0]
esperado = json.loads(spark.read.text(f"{lote}/totales_esperados.json", wholetext=True).first()[0])
resultados = []   # (control, esperado, obtenido)


def uno(sql):
    return float(spark.sql(sql).first()[0] or 0)


def por_mes(sql):
    """La consulta devuelve el mes y columnas con los mismos nombres del archivo de totales."""
    filas = {f["mes"]: f.asDict() for f in spark.sql(sql).collect()}
    for mes in sorted(set(filas) | set(esperado["por_mes"])):
        for medida in next(iter(filas.values())):
            if medida != "mes":
                resultados.append((f"{medida} {mes}", float(esperado["por_mes"].get(mes, {}).get(medida, 0)),
                                   float(filas.get(mes, {}).get(medida) or 0)))


spark.sql("USE CATALOG workspace")
if capa == "plata":
    por_mes("""SELECT mes_origen AS mes, count(*) AS procesos, count_if(NOT monto_informado) AS procesos_sin_monto,
                      sum(monto_pen) AS monto_procesos_pen FROM radar_plata.procesos GROUP BY 1""")
    for tabla, conteo, monto in (("items", "items", "monto_items_pen"),
                                 ("adjudicaciones", "adjudicaciones", "monto_adjudicado_pen"),
                                 ("contratos", "contratos", "monto_contratado_pen")):
        por_mes(f"""SELECT mes_origen AS mes, count(*) AS {conteo}, sum(t.monto_pen) AS {monto}
                    FROM radar_plata.{tabla} t JOIN radar_plata.procesos USING (ocid) GROUP BY 1""")
    # Una clave repetida seria la señal de una carga duplicada
    for tabla, clave in (("procesos", "ocid"), ("items", "ocid, id_item"), ("adjudicaciones", "ocid, id_adjudicacion"),
                         ("contratos", "ocid, id_contrato"), ("entidades", "id_entidad"), ("proveedores", "id_proveedor")):
        resultados.append((f"claves repetidas en {tabla}", 0.0, uno(
            f"SELECT count(*) FROM (SELECT 1 FROM radar_plata.{tabla} GROUP BY {clave} HAVING count(*) > 1)")))
    # Las incoherencias de la fuente deben llegar intactas: ni mas ni menos
    for regla, sql in {
        "Todo ítem tiene código de catálogo CUBSO": "SELECT count(*) FROM radar_plata.items WHERE codigo_cubso IS NULL",
        "Todo ítem tiene estado": "SELECT count(*) FROM radar_plata.items WHERE estado IS NULL",
        "Todo contrato apunta a una adjudicación que existe": """SELECT count(*) FROM radar_plata.contratos
            LEFT ANTI JOIN radar_plata.adjudicaciones USING (ocid, id_adjudicacion)""",
        "Ningún contrato se firma antes de la convocatoria": """SELECT count(*) FROM radar_plata.contratos
            JOIN radar_plata.procesos USING (ocid) WHERE fecha_firma < coalesce(fecha_convocatoria, fecha_publicacion)""",
    }.items():
        resultados.append((f"fuente: {regla}", float(esperado["incoherencias_esperadas"][regla]), uno(sql)))
else:
    por_mes("""SELECT mes_origen AS mes, count(*) AS procesos, count_if(tiene_desierto) AS procesos_con_desierto,
                      count_if(esta_cerrado) AS procesos_cerrados,
                      count_if(esta_cerrado AND tiene_desierto) AS cerrados_con_desierto
               FROM radar_oro.fct_proceso GROUP BY 1""")
    por_mes("""SELECT p.mes_origen AS mes, count(*) AS adjudicaciones, count_if(es_vigente) AS adjudicaciones_vigentes,
                      sum(monto_adjudicado_pen) FILTER (WHERE es_vigente) AS monto_adjudicado_vigente_pen
               FROM radar_oro.fct_adjudicacion JOIN radar_oro.fct_proceso p USING (ocid) GROUP BY 1""")
    resultados.append(("items en oro", float(esperado["total"]["items"]), uno("SELECT count(*) FROM radar_oro.fct_item")))

# Los conteos deben ser iguales; en los montos se admiten 5 centimos por redondeo
filas = [(capa, control, a, b, abs(a - b) <= (0.05 if "monto_" in control else 0)) for control, a, b in resultados]
(spark.createDataFrame(filas, "capa STRING, control STRING, esperado DOUBLE, obtenido DOUBLE, correcto BOOLEAN")
 .selectExpr("current_timestamp() AS momento", "*").write.mode("append").saveAsTable("radar_oro.controles"))
fallas = [f for f in filas if not f[4]]
print(f"{capa}: {len(filas) - len(fallas)} de {len(filas)} controles correctos.")
if fallas:
    raise Exception("DETENIDO. No cuadra:\n" + "\n".join(f"{f[1]}: esperado {f[2]}, obtenido {f[3]}" for f in fallas))
