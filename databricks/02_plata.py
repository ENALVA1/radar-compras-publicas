"""Plata: desanida el JSON en tablas con tipos. Las reglas son las mismas de sql/01_plata.sql.
Las descripciones no estan: son texto libre y se quedan en la laptop.

Se reconstruye completa en cada ejecucion: son pocos datos y asi el resultado depende
solo de bronce, no de cuantas veces se ejecuto. Delta cambia cada tabla de una sola vez.
"""
from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

spark = SparkSession.builder.getOrCreate()
VALOR = "STRUCT<amount: DOUBLE, currency: STRING, exchangeRates: ARRAY<STRUCT<rate: DOUBLE, currency: STRING>>>"
PERIODO = "STRUCT<startDate: STRING, endDate: STRING>"
ESQUEMA = f"""
    ocid STRING, date STRING,
    buyer STRUCT<id: STRING, ruc: STRING, name: STRING, department: STRING, province: STRING, district: STRING>,
    tender STRUCT<title: STRING, datePublished: STRING, tenderPeriod: {PERIODO},
        procurementMethod: STRING, procurementMethodDetails: STRING, mainProcurementCategory: STRING,
        numberOfTenderers: INT, value: STRUCT<amount: DOUBLE, currency: STRING, amount_PEN: DOUBLE>,
        items: ARRAY<STRUCT<id: STRING, position: STRING, quantity: DOUBLE, status: STRING, statusDetails: STRING,
            unit: STRUCT<name: STRING>, classification: STRUCT<id: STRING, description: STRING>,
            totalValue: STRUCT<amount: DOUBLE, currency: STRING>>>>,
    awards ARRAY<STRUCT<id: STRING, date: STRING, value: {VALOR},
        suppliers: ARRAY<STRUCT<id: STRING, type: STRING, ruc: STRING, name: STRING>>,
        items: ARRAY<STRUCT<id: STRING, totalValue: STRUCT<amount: DOUBLE, currency: STRING>>>>>,
    contracts ARRAY<STRUCT<id: STRING, awardID: STRING, dateSigned: STRING, statusDetails: STRING,
        period: {PERIODO}, value: {VALOR}>>
"""


def fecha(columna):
    """La hora ya viene en hora de Lima (-05:00): basta con los 10 primeros caracteres."""
    return F.to_date(F.substring(columna, 1, 10))


def sin_cero(columna):
    """La fuente publica 0 cuando no informa el monto: en plata eso es nulo."""
    return F.when(F.col(columna) != 0, F.col(columna))


def a_soles(valor):
    """Soles tal cual; otra moneda, con el tipo de cambio que trae el propio registro."""
    cambio = F.get(F.col(f"{valor}.exchangeRates"), F.lit(0))
    return (F.when(F.col(f"{valor}.currency") == "PEN", sin_cero(f"{valor}.amount"))
             .when(cambio["currency"] == "PEN", sin_cero(f"{valor}.amount") * cambio["rate"]))


def guardar(datos, tabla):
    datos.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"workspace.radar_plata.{tabla}")


p = (spark.table("workspace.radar_bronce.procesos")
     .select("mes", F.from_json("linea", ESQUEMA).alias("d")).select("mes", "d.*"))

# ---------------------------------------------------------------- procesos
guardar(p.select(
    "ocid", F.col("buyer.id").alias("id_entidad"), F.col("mes").alias("mes_origen"),
    F.col("tender.title").alias("nomenclatura"),
    F.col("tender.procurementMethodDetails").alias("procedimiento"), F.col("tender.procurementMethod").alias("metodo_ocds"),
    F.col("tender.mainProcurementCategory").alias("categoria"),
    fecha("tender.datePublished").alias("fecha_publicacion"),
    fecha("tender.tenderPeriod.startDate").alias("fecha_convocatoria"),
    F.col("tender.value.currency").alias("moneda"), sin_cero("tender.value.amount").alias("monto"),
    F.when(F.col("tender.value.currency") == "PEN", sin_cero("tender.value.amount"))
     .otherwise(sin_cero("tender.value.amount_PEN")).alias("monto_pen"),
    (F.coalesce("tender.value.amount", F.lit(0.0)) > 0).alias("monto_informado"),
    F.col("tender.numberOfTenderers").alias("n_participantes_publicados")), "procesos")

# ---------------------------------------------------------------- entidades: la version mas reciente de cada una
reciente = Window.partitionBy("id_entidad").orderBy(F.desc("date"), "ocid")
guardar(p.select(
    F.col("buyer.id").alias("id_entidad"), F.col("buyer.ruc").alias("ruc"), F.col("buyer.name").alias("nombre"),
    F.col("buyer.department").alias("departamento"), F.col("buyer.province").alias("provincia"),
    F.col("buyer.district").alias("distrito"), "date", "ocid")
    .withColumn("n", F.row_number().over(reciente)).where("n = 1").drop("n", "date", "ocid"), "entidades")

# ---------------------------------------------------------------- items: explode crea una fila por elemento
cambio = sin_cero("tender.value.amount_PEN") / sin_cero("tender.value.amount")
i = p.select("ocid", F.col("tender.value.currency").alias("moneda_proceso"), cambio.alias("cambio"),
             F.explode("tender.items").alias("i"))
guardar(i.select(
    "ocid", F.col("i.id").alias("id_item"), F.col("i.position").alias("posicion"),
    F.col("i.classification.id").alias("codigo_cubso"), F.col("i.classification.description").alias("rubro_cubso"),
    F.col("i.quantity").alias("cantidad"), F.col("i.unit.name").alias("unidad"),
    F.col("i.totalValue.currency").alias("moneda"), sin_cero("i.totalValue.amount").alias("monto"),
    F.when(F.col("i.totalValue.currency") == "PEN", sin_cero("i.totalValue.amount"))
     .when(F.col("i.totalValue.currency") == F.col("moneda_proceso"), sin_cero("i.totalValue.amount") * F.col("cambio"))
     .alias("monto_pen"),
    F.col("i.statusDetails").alias("estado"), F.col("i.status").alias("estado_ocds")), "items")

# ---------------------------------------------------------------- adjudicaciones, sus items y sus proveedores
a = p.select("ocid", "date", F.explode("awards").alias("a"))
guardar(a.select(
    "ocid", F.col("a.id").alias("id_adjudicacion"), fecha("a.date").alias("fecha"),
    F.col("a.value.currency").alias("moneda"),
    sin_cero("a.value.amount").alias("monto"), a_soles("a.value").alias("monto_pen")), "adjudicaciones")
guardar(a.select("ocid", F.col("a.id").alias("id_adjudicacion"), F.explode("a.items").alias("i"))
         .select("ocid", "id_adjudicacion", F.col("i.id").alias("id_item"),
                 sin_cero("i.totalValue.amount").alias("monto")), "adjudicacion_items")
s = a.select("ocid", "date", F.col("a.id").alias("id_adjudicacion"), F.explode("a.suppliers").alias("s"))
guardar(s.select("ocid", "id_adjudicacion", F.col("s.id").alias("id_proveedor")).distinct(), "adjudicacion_proveedor")
reciente = Window.partitionBy("id_proveedor").orderBy(F.desc("date"), "ocid")
guardar(s.select(F.col("s.id").alias("id_proveedor"), F.col("s.type").alias("tipo_proveedor"),
                 F.col("s.ruc").alias("ruc"), F.col("s.name").alias("nombre"), "date", "ocid")
         .withColumn("n", F.row_number().over(reciente)).where("n = 1").drop("n", "date", "ocid"), "proveedores")

# ---------------------------------------------------------------- contratos
k = p.select("ocid", F.explode("contracts").alias("k"))
guardar(k.select(
    "ocid", F.col("k.id").alias("id_contrato"), F.col("k.awardID").alias("id_adjudicacion"),
    fecha("k.dateSigned").alias("fecha_firma"), fecha("k.period.startDate").alias("fecha_inicio"),
    fecha("k.period.endDate").alias("fecha_fin"), F.col("k.value.currency").alias("moneda"),
    sin_cero("k.value.amount").alias("monto"), a_soles("k.value").alias("monto_pen"),
    F.col("k.statusDetails").alias("estado")), "contratos")
print("Plata lista.")
