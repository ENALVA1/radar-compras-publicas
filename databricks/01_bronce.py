"""Bronce: carga los archivos del volumen a una tabla Delta, sin transformarlos.

Es incremental e idempotente. Cada archivo es un mes y se identifica por su huella SHA-256:
  - si la huella ya esta cargada, no se hace nada;
  - si el mes es nuevo o cambio, se REEMPLAZA ese mes entero (replaceWhere).
Por eso repetir la carga no duplica filas.
"""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.getOrCreate()
ENTRADA = "/Volumes/workspace/radar_bronce/entrada"
TABLA = "workspace.radar_bronce.procesos"

spark.sql(f"""CREATE TABLE IF NOT EXISTS {TABLA} (
    mes STRING, ocid STRING, linea STRING, archivo STRING, sha256 STRING)""")
spark.sql("""CREATE TABLE IF NOT EXISTS workspace.radar_bronce.cargas (
    momento TIMESTAMP, lote STRING, meses_cargados INT, filas_escritas BIGINT, filas_en_tabla BIGINT)""")

# 1. El lote mas reciente que este completo. Cada subida va a su propia carpeta y
#    totales_esperados.json se sube al final: si no esta, la subida no termino.
archivos = (spark.read.format("binaryFile").option("recursiveFileLookup", "true").load(ENTRADA)
            .select("path", "modificationTime", F.sha2("content", 256).alias("sha256")).collect())
totales = [a for a in archivos if a.path.endswith("/totales_esperados.json")]
if not totales:
    raise Exception("No hay ningun lote completo en el volumen.")
lote = max(totales, key=lambda a: a.modificationTime).path.removeprefix("dbfs:").rsplit("/", 1)[0]

# 2. Solo los meses nuevos o distintos
cargadas = {f.sha256 for f in spark.table(TABLA).select("sha256").distinct().collect()}
nuevos = [(a.path.removeprefix("dbfs:"), a.sha256) for a in archivos
          if a.path.removeprefix("dbfs:").startswith(lote + "/procesos_") and a.sha256 not in cargadas]

# 3. Una linea del archivo = una fila. El JSON se guarda tal como llego.
filas = 0
if nuevos:
    huellas = spark.createDataFrame([(ruta.rsplit("/", 1)[1], sha) for ruta, sha in nuevos], "archivo STRING, sha256 STRING")
    datos = (spark.read.text([ruta for ruta, _ in nuevos])
             .select(F.col("value").alias("linea"), F.col("_metadata.file_name").alias("archivo"))
             .join(huellas, "archivo")
             .select(F.regexp_extract("archivo", r"(\d{4}-\d{2})", 1).alias("mes"),
                     F.get_json_object("linea", "$.ocid").alias("ocid"), "linea", "archivo", "sha256"))
    meses = ", ".join(f"'{ruta[-16:-9]}'" for ruta, _ in nuevos)
    datos.write.mode("overwrite").option("replaceWhere", f"mes IN ({meses})").saveAsTable(TABLA)
    filas = spark.table(TABLA).where(f"mes IN ({meses})").count()

# 4. Bitacora: deja ver que hizo cada ejecucion
total = spark.table(TABLA).count()
spark.sql(f"""INSERT INTO workspace.radar_bronce.cargas
    VALUES (current_timestamp(), '{lote}', {len(nuevos)}, {filas}, {total})""")
print(f"Lote {lote}: {len(nuevos)} meses cargados, {filas} filas escritas, {total} en la tabla.")
