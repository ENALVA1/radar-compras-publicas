"""Particiones en el tiempo y reglas simples que el modelo debe superar. Las reglas son tablas de tasas."""
import metricas as m

ENTRENA, VALIDA, PRUEBA = ("2025-07-01", "2025-11-30"), ("2026-03-01", "2026-04-30"), ("2026-05-01", "2026-06-30")
RESUELTA = "estado IN ('desierta', 'con proveedor')"
MINIMO = 30


def entre(fechas, columna="dia"):
    return f"{columna} BETWEEN DATE '{fechas[0]}' AND DATE '{fechas[1]}'"


def aprende(entrena=ENTRENA, evalua=VALIDA):
    """Filas para aprender: publicadas en el periodo y con resultado conocido ANTES de empezar a evaluar."""
    return f"{entre(entrena)} AND {RESUELTA} AND dia_conocido < DATE '{evalua[0]}'"


# Cada regla es una lista de tablas, de la mas fina a la mas general. Si el grupo tiene menos de 30 casos, se pasa
# a la siguiente y, al final, a la tasa general.
RUBRO, PROCEDIMIENTO = ("rubro", "numero > 1"), ("procedimiento", "numero > 1")
TRAMO = "CASE WHEN n_items = 1 THEN 1 WHEN n_items < 5 THEN 2 ELSE 5 END"  # 1, de 2 a 4, 5 o mas
ITEMS = (TRAMO, "numero > 1")
REGLAS = {
    "Primera o posterior": [("numero > 1",)],
    "Procedimiento y primera o posterior": [PROCEDIMIENTO],
    "Tipo de entidad y primera o posterior": [("tipo_entidad", "numero > 1")],
    "Rubro y primera o posterior": [RUBRO],
    "Rubro, tipo de entidad y primera o posterior": [("rubro", "tipo_entidad", "numero > 1"), RUBRO],
    "Rubro, procedimiento y primera o posterior": [("rubro", "procedimiento", "numero > 1"), RUBRO],
    # Agregadas al ver en validacion que los items pesan mucho, antes de abrir la prueba. Solo suben la vara.
    "Ítems y primera o posterior": [ITEMS],
    "Rubro, ítems y primera o posterior": [("rubro", *ITEMS), ITEMS],
    "Procedimiento, ítems y primera o posterior": [("procedimiento", *ITEMS), ITEMS],
}


# Las mejores en validacion: el modelo debe superar a cada una en su metrica
MEJOR_AREA = "Rubro, ítems y primera o posterior"
MEJOR_PRECISION = "Procedimiento, ítems y primera o posterior"
# Lo mismo, solo entre las convocatorias de un item
UN_ITEM_AREA = "Rubro, tipo de entidad y primera o posterior"
UN_ITEM_PRECISION = "Rubro, procedimiento y primera o posterior"


def predecir(con, tablas, entrena=ENTRENA, evalua=VALIDA, cuales=RESUELTA):
    """Filas (riesgo, desierta, 1, entidad) de las convocatorias evaluadas, ordenadas por id."""
    base = aprende(entrena, evalua)
    general = con.execute(f"SELECT avg((estado = 'desierta')::INT) FROM variables WHERE {base}").fetchall()[0][0]
    riesgo, uniones = [], []
    for t, claves in enumerate(tablas):
        grupo = ", ".join(f"{k} AS k{i}" for i, k in enumerate(claves))
        igual = " AND ".join(f"g{t}.k{i} = ({k})" for i, k in enumerate(claves))
        uniones.append(f"""LEFT JOIN (SELECT {grupo}, avg((estado = 'desierta')::INT) AS tasa FROM variables
            WHERE {base} GROUP BY ALL HAVING count(*) >= {MINIMO}) g{t} ON {igual}""")
        riesgo.append(f"g{t}.tasa")
    return con.execute(f"""SELECT coalesce({", ".join(riesgo)}, {general}), (estado = 'desierta')::INT, 1, id_entidad
        FROM (SELECT * FROM variables WHERE {entre(evalua)} AND {cuales}) v {" ".join(uniones)}
        ORDER BY id""").fetchall()


def historial(con, parte, total, entrena=ENTRENA, evalua=VALIDA, cuales=RESUELTA):
    """Usa como riesgo la tasa previa del grupo; con menos de 10 casos, la tasa general de entrenamiento."""
    return con.execute(f"""SELECT CASE WHEN {total} >= 10 THEN {parte} / {total}
            ELSE (SELECT avg((estado = 'desierta')::INT) FROM variables WHERE {aprende(entrena, evalua)}) END,
        (estado = 'desierta')::INT, 1, id_entidad FROM variables WHERE {entre(evalua)} AND {cuales}
        ORDER BY id""").fetchall()


def todas(con, entrena=ENTRENA, evalua=VALIDA, cuales=RESUELTA):
    r = {n: predecir(con, t, entrena, evalua, cuales) for n, t in REGLAS.items()}
    r["Tasa previa de la entidad"] = historial(con, "entidad_desiertas", "entidad_n", entrena, evalua, cuales)
    r["Tasa previa del rubro en la zona"] = historial(con, "rubro_desiertas", "rubro_n", entrena, evalua, cuales)
    return r


def evaluar(filas):
    f = [x[:3] for x in filas]
    return 100 * m.precision_arriba(f), m.pr_auc(f), m.gini(f), m.calibracion(f)
