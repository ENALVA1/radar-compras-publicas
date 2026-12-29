"""Mide todo lo que decide el diseno del modelo y escribe docs/modelo_diseno.md. No entrena nada.

Uso:  python -I modelo/04_auditoria.py   (despues de modelo/03_convocatorias.py)

De agosto a octubre de 2026 solo se mira si un campo viene lleno, nunca cuantas quedaron desiertas.
"""
import importlib
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import duckdb
import metricas as m

import config as c

armar = importlib.import_module("03_convocatorias")
ENTRENA, VALIDA, PRUEBA = ("2025-07-01", "2025-11-30"), ("2026-03-01", "2026-04-30"), ("2026-05-01", "2026-06-30")
RESUELTA = "estado IN ('desierta', 'con proveedor')"
TASA = f"100.0 * count(*) FILTER (estado = 'desierta') / count(*) FILTER ({RESUELTA})"
LARGOS = "('Licitación Pública', 'Concurso Público de Servicios', 'Concurso Público para Consultoría')"
MINIMO = 30


def entre(fechas, columna="dia"):
    return f"{columna} BETWEEN DATE '{fechas[0]}' AND DATE '{fechas[1]}'"


def tabla(cabecera, filas):
    def f(x):
        return "—" if x is None else f"{x:,}" if isinstance(x, int) else f"{x:,.1f}" if isinstance(x, float) else str(x)
    return "\n".join(["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
                     + ["| " + " | ".join(map(f, x)) + " |" for x in filas])


def campos_llenos(con):
    """Que porcentaje de registros trae cada campo: recien publicados y abiertos, frente a ya resueltos."""
    con.execute("""CREATE TEMP TABLE lleno AS
        SELECT p.estado, p.procedimiento, p.publicado, r.monto > 0 AS monto, r.presupuesto IS NOT NULL AS presupuesto,
               r.n_participantes IS NOT NULL AS participantes, coalesce(r.reservado, false) AS reservado,
               r.consulta_fin IS NOT NULL AS consulta, p.rubro IS NOT NULL AS rubro, r.tiene_proyecto AS proyecto,
               r.departamento IS NOT NULL AS departamento, r.fin = r.inicio AS plazo_un_dia
        FROM por_registro p JOIN registro r USING (ocid)""")
    nuevas = "estado = 'abierta' AND publicado >= TIMESTAMP '2026-09-20'"
    viejas = f"{RESUELTA} AND publicado BETWEEN TIMESTAMP '2025-07-01' AND TIMESTAMP '2026-07-31'"
    r = {}
    for campo in ("monto", "presupuesto", "participantes", "reservado", "consulta", "rubro", "proyecto", "departamento",
                  "plazo_un_dia"):
        r[campo] = con.execute(f"""SELECT 100.0 * avg({campo}::INT) FILTER ({nuevas}),
                                          100.0 * avg({campo}::INT) FILTER ({viejas}) FROM lleno""").fetchall()[0]
    r["n"] = con.execute(f"SELECT count(*) FILTER ({nuevas}), count(*) FILTER ({viejas}) FROM lleno").fetchall()[0]
    r["monto_por_procedimiento"] = con.execute(f"""SELECT procedimiento, count(*) FILTER ({nuevas}),
        100.0 * avg(monto::INT) FILTER ({nuevas}), 100.0 * avg(monto::INT) FILTER ({viejas}) FROM lleno
        GROUP BY 1 HAVING count(*) FILTER ({nuevas}) >= {MINIMO} ORDER BY 2 DESC""").fetchall()
    r["consulta_dias"] = con.execute("""SELECT procedimiento,
        median(d) FILTER (estado = 'abierta')::INT, median(d) FILTER (estado <> 'abierta')::INT
        FROM (SELECT *, date_diff('day', publicado, consulta_fin) AS d FROM por_registro
              WHERE publicado >= TIMESTAMP '2025-07-01' AND consulta_fin IS NOT NULL)
        GROUP BY 1 HAVING count(*) FILTER (estado = 'abierta') >= 300 ORDER BY 1""").fetchall()
    r["consulta_movida"] = con.execute("""SELECT 100.0 * avg((p.consulta_fin > f)::INT) FROM por_registro p JOIN
        (SELECT ocid, min(publicado)::TIMESTAMP AS f FROM documento WHERE tipo = 'clarifications' GROUP BY 1) USING (ocid)
        WHERE p.publicado >= TIMESTAMP '2025-07-01' AND p.consulta_fin IS NOT NULL""").fetchall()[0][0]
    return r


def futuro_no_influye(con, dias=("2025-09-15", "2025-12-10", "2026-04-15")):
    """Invierte todos los resultados conocidos desde un dia y comprueba que los historiales de ese dia no cambian."""
    revisadas = 0
    for dia in dias:
        antes = con.execute("SELECT * FROM variables WHERE dia = ? ORDER BY id", [dia]).fetchall()
        otra = duckdb.connect()
        for t in ("convocatoria", "adjudicacion"):
            otra.register("t", con.sql(f"SELECT * FROM {t}").to_arrow_table())
            otra.execute(f"CREATE TABLE {t} AS SELECT * FROM t")
        otra.execute("""UPDATE convocatoria SET estado = CASE estado WHEN 'desierta' THEN 'con proveedor' ELSE 'desierta' END
                        WHERE dia_conocido >= ?""", [dia])
        otra.execute(armar.HISTORIALES)
        nombres = [x[0] for x in otra.execute("SELECT * FROM variables LIMIT 0").description]
        salto = {nombres.index("estado"), nombres.index("dia_conocido")}
        despues = otra.execute("SELECT * FROM variables WHERE dia = ? ORDER BY id", [dia]).fetchall()

        def limpio(filas, salto=salto):
            return [[v for i, v in enumerate(f) if i not in salto] for f in filas]
        if not antes or limpio(antes) != limpio(despues):
            raise SystemExit(f"FUGA: un resultado posterior cambia los historiales del {dia}")
        revisadas += len(antes)
        otra.close()
    return revisadas


REGLAS = {
    "Primera o posterior": ("numero > 1",),
    "Procedimiento y primera o posterior": ("procedimiento", "numero > 1"),
    "Tipo de entidad y primera o posterior": ("tipo_entidad", "numero > 1"),
    "**Rubro y primera o posterior**": ("rubro", "numero > 1"),
}
ELEGIDA = "**Rubro y primera o posterior**"            # mejor PR-AUC
PRECISA = "Procedimiento y primera o posterior"         # mejor precision arriba


def predecir(con, claves):
    """La tasa que tuvo su grupo en entrenamiento; si el grupo tiene pocos casos, la tasa general."""
    grupo = ", ".join(f"{k} AS k{i}" for i, k in enumerate(claves))
    union = " AND ".join(f"g.k{i} = v.k{i}" for i in range(len(claves)))
    aprende = f"{entre(ENTRENA)} AND {RESUELTA} AND dia_conocido < DATE '{VALIDA[0]}'"
    return con.execute(f"""
        WITH e AS (SELECT {grupo}, (estado = 'desierta')::INT AS y FROM variables WHERE {aprende}),
        g AS (SELECT * EXCLUDE (y), avg(y) AS tasa FROM e GROUP BY ALL HAVING count(*) >= {MINIMO}),
        v AS (SELECT id, id_entidad, {grupo}, (estado = 'desierta')::INT AS y FROM variables
              WHERE {entre(VALIDA)} AND {RESUELTA})
        SELECT coalesce(g.tasa, (SELECT avg(y) FROM e)), v.y, 1, v.id_entidad FROM v LEFT JOIN g ON {union}
        ORDER BY v.id""").fetchall()


def historial(con, parte, total):
    general = con.execute(f"SELECT avg((estado = 'desierta')::INT) FROM variables WHERE {entre(ENTRENA)} AND {RESUELTA} "
                          f"AND dia_conocido < DATE '{VALIDA[0]}'").fetchall()[0][0]
    return con.execute(f"""SELECT CASE WHEN {total} >= 10 THEN {parte} / {total} ELSE {general} END,
        (estado = 'desierta')::INT, 1, id_entidad FROM variables WHERE {entre(VALIDA)} AND {RESUELTA}
        ORDER BY id""").fetchall()


def evaluar(filas):
    f = [x[:3] for x in filas]
    return 100 * m.precision_arriba(f), m.pr_auc(f), m.gini(f), m.calibracion(f)


def medir(con):
    def q(sql):
        return con.execute(sql).fetchall()
    r = {"campos": campos_llenos(con), "revisadas": futuro_no_influye(con)}
    amplio = entre(("2025-07-01", PRUEBA[1]))
    r["registros"] = q(f"""SELECT count(*), count(DISTINCT id_entidad || nomenclatura) FROM por_registro
        WHERE {entre(('2025-07-01', PRUEBA[1]), 'publicado::DATE')}""")[0]
    r["estados"] = q(f"""SELECT estado, count(*), 100.0 * count(*) / sum(count(*)) OVER () FROM convocatoria WHERE {amplio}
                         GROUP BY 1 ORDER BY 2 DESC""")
    r["tasas"] = q(f"""SELECT {TASA}, 100.0 * count(*) FILTER (estado = 'desierta') / count(*) FILTER (estado <> 'abierta'),
        count(*) FILTER (estado = 'desierta' AND n_items > 1), count(*) FILTER (estado = 'desierta')
        FROM convocatoria WHERE {amplio}""")[0]
    r["excluidos"] = q(f"""SELECT count(*) FROM registro WHERE NOT compite(procedimiento)
                           AND {entre(('2025-07-01', PRUEBA[1]), 'publicado::TIMESTAMP::DATE')}""")[0][0]
    maduras = entre(("2025-07-01", "2026-01-31"))
    r["madurez"] = [(f"{n} días", *q(f"""SELECT
        100.0 * count(*) FILTER (NOT largo AND ya) / count(*) FILTER (NOT largo),
        100.0 * count(*) FILTER (largo AND ya) / count(*) FILTER (largo), 100.0 * count(*) FILTER (ya) / count(*),
        100.0 * count(*) FILTER (ya AND estado = 'desierta') / count(*) FILTER (ya)
        FROM (SELECT *, procedimiento IN {LARGOS} AS largo, coalesce(dia_conocido - dia <= {n}, false) AS ya
              FROM convocatoria WHERE {maduras} AND estado <> 'anulada')""")[0])
        for n in (15, 30, 45, 60, 90, 120, 180, 245)]
    r["largas"] = q(f"""SELECT 100.0 * count(*) FILTER (dia_conocido - dia <= 90 AND estado = 'desierta')
            / count(*) FILTER (dia_conocido - dia <= 90), {TASA} FROM convocatoria
        WHERE {maduras} AND procedimiento IN {LARGOS}""")[0]
    r["abiertas_prueba"] = q(f"""SELECT 100.0 * avg((estado = 'abierta')::INT) FILTER (procedimiento NOT IN {LARGOS}),
        100.0 * avg((estado = 'abierta')::INT) FILTER (procedimiento IN {LARGOS})
        FROM convocatoria WHERE {entre(PRUEBA)}""")[0]
    r["mediana"] = q(f"""SELECT median(dia_conocido - dia) FILTER (procedimiento NOT IN {LARGOS})::INT,
        median(dia_conocido - dia) FILTER (procedimiento IN {LARGOS})::INT FROM convocatoria WHERE {maduras}
        AND estado = 'con proveedor'""")[0]
    r["regimen"] = q(f"""SELECT strftime(dia, '%Y-%m'), count(*),
        100.0 * avg((procedimiento LIKE 'Adjudicación Simplificada%'
        OR procedimiento = 'Concurso Público')::INT), {TASA} FROM convocatoria
        WHERE {entre(('2025-02-01', ENTRENA[1]))} GROUP BY 1 ORDER BY 1""")
    r["comparacion"] = q(f"""SELECT {TASA} FROM convocatoria WHERE procedimiento = 'Comparación de Precios'
        AND dia BETWEEN DATE '2025-01-01' AND DATE '2025-06-30' GROUP BY dia >= DATE '2025-05-01'
        ORDER BY min(dia)""")
    r["solo_2025"] = q("""SELECT count(*), 100.0 * avg((archivo = 2026)::INT)
        FROM registro WHERE left(publicado, 4) = '2025'""")[0]
    r["particiones"] = [(n, f"{f[0]} a {f[1]}", *q(f"""SELECT count(*), count(*) FILTER ({RESUELTA}),
        100.0 * count(*) FILTER (estado = 'abierta') / count(*) FROM convocatoria WHERE {entre(f)}""")[0])
        for n, f in (("Entrenamiento", ENTRENA), ("Validación", VALIDA), ("Prueba", PRUEBA))]
    r["tarde"] = q(f"SELECT count(*) FROM convocatoria WHERE {entre(ENTRENA)} AND dia_conocido >= DATE '{VALIDA[0]}'")[0][0]
    r["cobertura"] = q(f"""SELECT 100.0 * avg((entidad_n >= 10)::INT), 100.0 * avg((rubro_n >= 10)::INT),
        100.0 * avg((rubro <> 'sin código')::INT) FROM variables WHERE {entre(ENTRENA)}""")[0]
    candidatas = {n: predecir(con, k) for n, k in REGLAS.items()}
    candidatas["Tasa previa de la entidad"] = historial(con, "entidad_desiertas", "entidad_n")
    candidatas["Tasa previa del rubro en la zona"] = historial(con, "rubro_desiertas", "rubro_n")
    r["reglas"] = [(n, f"{p:.1f}", f"{a:.3f}", f"{g:.2f}", f"{k:.2f}")
                   for n, f in candidatas.items() for p, a, g, k in [evaluar(f)]]
    elegida = candidatas[ELEGIDA]
    if max(candidatas, key=lambda n: m.pr_auc([x[:3] for x in candidatas[n]])) != ELEGIDA:
        raise SystemExit("La regla elegida ya no es la de mejor PR-AUC: revisa el documento.")
    if max(candidatas, key=lambda n: evaluar(candidatas[n])[0]) != PRECISA:
        raise SystemExit("Otra regla tiene ahora la mejor precision: revisa el documento.")
    f, e = [x[:3] for x in elegida], [x[3] for x in elegida]
    r["regla"], r["base"] = evaluar(elegida), 100 * sum(x[1] for x in f) / len(f)
    r["intervalos"] = {n: m.intervalo(f, e, g) for n, g in (("p", m.precision_arriba), ("a", m.pr_auc), ("g", m.gini))}
    r["validacion"] = len(f), len(set(e))
    orden = sorted(f, key=lambda x: x[0])  # solo por riesgo: los empates conservan el orden del codigo
    r["grupos"] = [(f"{i + 1}", len(t), 100 * sum(x[0] for x in t) / len(t), 100 * sum(x[1] for x in t) / len(t))
                   for i in range(5) for t in [orden[len(f) * i // 5:len(f) * (i + 1) // 5]]]
    examen = f"dia >= DATE '{armar.INICIO_EXAMEN}'"
    r["examen"] = q(f"""SELECT count(*) FILTER ({examen}), count(*) FILTER ({examen} AND estado = 'abierta'),
        count(*) FILTER (NOT {examen} AND estado = 'abierta'), max(dia)::VARCHAR FROM convocatoria
        WHERE dia >= DATE '2025-07-01'""")[0]
    r["hash"] = [armar.huella(ruta) for ruta in armar.RESERVAS]
    # Un resultado se conoce el dia de publicacion o despues: los historiales anteriores al examen no pueden incluirlo
    if q("SELECT count(*) FROM convocatoria WHERE dia_conocido < dia")[0][0]:
        raise SystemExit("FUGA: hay resultados con fecha anterior a su publicacion.")
    return r


def redactar(r):
    k = r["campos"]

    def par(campo):
        return f"{k[campo][0]:.0f} % / {k[campo][1]:.0f} %"
    iv, (prec, area, gi, cal) = r["intervalos"], r["regla"]
    des_multi, des = r["tasas"][2:]
    return f"""# Fase 2: diseño del modelo, antes de entrenar

Generado por `modelo/04_auditoria.py`. Todavía no se ha entrenado ningún modelo.

**Pregunta:** ¿qué probabilidad tiene una convocatoria de quedar desierta, usando solo lo que se sabe el día que se publica?
Sirve para que quien convoca revise plazo, requisitos y precio antes de publicar. No juzga a nadie, y no se publican
predicciones ni listas por entidad.

## 1. Qué se predice

**Una fila es una convocatoria** (entidad y nomenclatura), porque una misma convocatoria puede tener varios registros: de julio
de 2025 a junio de 2026 hay {r["registros"][0]:,} registros y {r["registros"][1]:,} convocatorias. Lo que se sabe al publicar sale
del primer registro; el resultado, del último registro resuelto. **Desierta** significa que al menos un ítem quedó sin proveedor.

{tabla(["Resultado final", "Convocatorias", "%"], r["estados"])}

- **Las anuladas por completo quedan fuera:** nunca se supo si habría habido proveedor. Contarlas como "no desiertas" bajaría
  la tasa de {r["tasas"][0]:.1f} % a {r["tasas"][1]:.1f} %.
- De las {des:,} desiertas, {des_multi:,} tenían varios ítems: algunas consiguieron proveedor para una parte.
- **Solo entran procedimientos en los que se compite.** Quedan fuera {r["excluidos"]:,} registros de contratación directa, convenios,
  contratación internacional, régimen especial y adjudicación abreviada. Casi nunca quedan desiertos o tienen reglas propias:
  incluirlos haría ver mejor al modelo sin que acierte más en las compras que importan.

## 2. Cuándo se puede confiar en el resultado

Convocatorias de julio de 2025 a enero de 2026, vistas el 4 de octubre de 2026:

{tabla(["Después de publicar", "Resueltas, cortas %", "Resueltas, largas %", "Resueltas, todas %", "Tasa entre las resueltas %"], r["madurez"])}

"Largas" son licitación pública, concurso de servicios y consultoría. Hasta adjudicar pasan {r["mediana"][0]} días en las cortas y
{r["mediana"][1]} en las largas (mediana).

**Se confía en la etiqueta desde los 90 días en las cortas.** En las largas falta esperar más: a los 90 días la tasa entre las
resueltas es {r["largas"][0]:.1f} % y la final, {r["largas"][1]:.1f} %. Un grupo pequeño sigue abierto muchos meses
después y no tiene resultado.

## 3. Qué se sabe el día de la publicación

La fuente solo guarda la última versión de cada proceso. Para saber qué se llena después, se compara qué porcentaje trae cada
campo en {k["n"][0]:,} registros abiertos publicados desde el 20 de septiembre y en {k["n"][1]:,} ya resueltos:

| Campo | Lleno: recientes / resueltos | Decisión |
|---|---|---|
| Monto | {par("monto")} | **Fuera.** Se publica después |
| Presupuesto | {par("presupuesto")} | **Fuera.** Se llena al contratar |
| Número de participantes (`numberOfTenderers`) | {par("participantes")} | **Fuera.** Se llena durante el proceso |
| Marca de información reservada | {par("reservado")} | **Fuera.** Cambia al adjudicar y delata el estado |
| Fecha de fin de la convocatoria | {par("plazo_un_dia")} son iguales al inicio | **Fuera.** No mide ningún plazo |
| Documentos, adjudicaciones, contratos, estado | | **Fuera.** Ocurren después |
| Plazo de consultas | {par("consulta")} | Entra con reserva |
| Grupo de catálogo (rubro) | {par("rubro")} | Entra; "sin código" es una categoría más |
| Proyecto de inversión asociado | {par("proyecto")} | Entra con reserva |
| Departamento | {par("departamento")} | Entra |
| Tipo de compra, procedimiento, número de convocatoria, ítems, tipo de entidad | Definidos al convocar | Entran |

**El monto es la trampa principal.** En los datos de hoy casi todas las resueltas lo tienen, pero el día de publicación no:

{tabla(["Procedimiento", "Recientes", "Con monto, recientes %", "Con monto, resueltas %"], k["monto_por_procedimiento"])}

No se puede saber cuáles de las antiguas lo mostraban desde el inicio, así que no se usa en ninguna.

**El plazo de consultas** tiene la misma mediana en abiertas y resueltas ({"; ".join(f"{p}: {a} y {b} días" for p, a, b in k["consulta_dias"])}).
En el {k["consulta_movida"]:.1f} % termina después de la primera respuesta publicada, señal de que pudo moverse. No existe en subasta
inversa ni en comparación de precios.

**Límite:** esta comparación muestra si un campo se llena después, no si su valor se corrige. Eso solo se verá con copias de
distintas fechas.

## 4. Variables candidatas

Tipo de compra, procedimiento, primera convocatoria o posterior, número de ítems, rubro, departamento, tipo de entidad, proyecto,
plazo de consultas y dos historiales de los 180 días previos:

- **De la entidad:** cuántas de sus convocatorias se resolvieron y cuántas quedaron desiertas.
- **Del rubro en la zona:** lo mismo, más los ganadores distintos (empresas y personas; los consorcios cambian de código).

**Los historiales solo usan resultados que ya eran públicos.** La fecha es la del último aviso de resultado. Si falta, o si
primero se adjudicó y luego quedó desierta, se usa la última actualización, que nunca es anterior. Para comprobarlo se
invirtieron todos los resultados posteriores a tres fechas y se recalculó todo: los historiales de las {r["revisadas"]:,}
convocatorias publicadas esos días no cambiaron. `tests/test_modelo.py` lo repite con datos inventados.

En entrenamiento, el {r["cobertura"][0]:.0f} % tiene al menos 10 casos previos de su entidad y el {r["cobertura"][1]:.0f} %, de su rubro y zona.

## 5. Datos de 2025 y desde cuándo entrenar

El registro reparte los procesos por el año de su **última actualización**. De {r["solo_2025"][0]:,} procesos publicados en 2025, el
{r["solo_2025"][1]:.0f} % está en el archivo de 2026. Usar uno solo daría una muestra sesgada; juntos no repiten ninguno.

La Ley 32069 empezó a aplicarse el 22 de abril de 2025 y cambió los procedimientos y la tasa:

{tabla(["Mes", "Convocatorias", "Con procedimientos anteriores %", "Tasa de desiertas %"], r["regimen"])}

No es solo por los nombres nuevos: la comparación de precios se llama igual y pasó de {r["comparacion"][0][0]:.1f} % (enero a abril) a
{r["comparacion"][1][0]:.1f} % (mayo y junio). **Se entrena desde el 1 de julio de 2025**: ya domina la nueva ley y los historiales tienen
sus 180 días completos. Los de los primeros meses aún incluyen resultados de la ley anterior.

## 6. Particiones en el tiempo

{tabla(["Parte", "Publicadas", "Convocatorias", "Con resultado", "Aún abiertas %"], r["particiones"])}

- Entre entrenamiento y validación hay 90 días. Además, {r["tarde"]:,} resultados que se conocieron después de empezar la validación
  no se usan para aprender.
- Para la prueba se repite el esquema: se entrena hasta el 31 de enero de 2026. La prueba se mira **una sola vez**.
- En la prueba sigue abierto el {r["abiertas_prueba"][0]:.1f} % de las cortas y el {r["abiertas_prueba"][1]:.1f} % de las largas. Por eso las largas se informarán
  también aparte.
- El mes no entra como variable. Julio no se usa para comparar, y de agosto a octubre solo se miró si los campos venían llenos.

## 7. Examen final

Se predice con el modelo ya congelado y se compara con lo que muestre el portal en diciembre. Hay dos resultados:

1. **Principal, la cohorte completa:** las {r["examen"][0]:,} convocatorias publicadas del 1 de agosto al 2 de octubre, resueltas o no.
   Es lo que el modelo promete: predecir el día de la publicación. Usar solo las que tardan daría otra tasa.
2. **Segundo, el más limpio:** las {r["examen"][1]:,} de ese grupo que seguían abiertas en la copia del 4 de octubre. Nadie podía
   conocer su desenlace al predecir. Sus resultados no representan a todas, porque faltan las que se resolvieron rápido.

- **Se informará cuántas siguen abiertas o se anularon en diciembre**, porque no se pueden evaluar.
- **Nada publicado desde el 1 de agosto se usa para entrenar, validar, calibrar o elegir**, ni aporta resultados a los
  historiales de las filas usadas para eso. El modelo que da el examen solo aprende de resultados conocidos hasta el 31 de julio.
- El historial de una convocatoria del examen sí puede usar resultados de agosto o septiembre, si ya eran públicos antes de su
  publicación. Es lo mismo que se sabría en la práctica.
- **La copia del 4 de octubre ya contiene parte de los resultados de la cohorte.** No se miran hasta congelar el modelo. Las tasas
  generales de esos meses ya se conocían por la fase 1.
- Otras {r["examen"][2]:,} convocatorias anteriores a agosto seguían abiertas. Se informan aparte: llevan meses detenidas.

Las listas están solo en la laptop, sin estados ni resultados. Su SHA-256 demuestra que no cambian:
cohorte `{r["hash"][0][:32]}` `{r["hash"][0][32:]}`; abiertas `{r["hash"][1][:32]}` `{r["hash"][1][32:]}`.

## 8. La regla simple que hay que superar

Cada regla asigna a una convocatoria la tasa que tuvo su grupo en entrenamiento, o en los 180 días previos si usa historial.
Resultados en validación ({r["validacion"][0]:,} convocatorias de {r["validacion"][1]:,} entidades; {r["base"]:.1f} % desiertas):

{tabla(["Regla", "Desiertas en el 10 % de mayor riesgo %", "PR-AUC", "Gini", "Observadas / esperadas"], r["reglas"])}

**La referencia es la de rubro y número de convocatoria**, por tener el mejor PR-AUC. En precisión, la mejor es la de
procedimiento, aunque la diferencia es menor que el margen de error. El modelo tendrá que superar a las dos. La de rubro, con
intervalos del 95 % por entidad, obtiene:

- **Precisión en el 10 % de mayor riesgo:** {prec:.1f} % ({100 * iv["p"][0]:.1f} a {100 * iv["p"][1]:.1f}). Al azar sería {r["base"]:.1f} %.
- **PR-AUC:** {area:.3f} ({iv["a"][0]:.3f} a {iv["a"][1]:.3f}). Al azar sería {r["base"] / 100:.3f}.
- **Gini:** {gi:.2f} ({iv["g"][0]:.2f} a {iv["g"][1]:.2f}). Cero es ordenar al azar y uno, ordenar perfecto.
- **Calibración:** hubo {cal:.2f} desiertas por cada una esperada. Por grupos, de menor a mayor riesgo:

{tabla(["Grupo", "Convocatorias", "Tasa esperada %", "Tasa observada %"], r["grupos"])}

**Lectura honesta:** la regla ordena mejor que el azar, pero por poco. El modelo puede terminar siendo solo modesto.

## 9. Criterio de éxito, escrito antes de entrenar

Se usará un modelo solo si en la prueba cumple **las cuatro condiciones** frente a las reglas, aprendidas con los mismos datos:

1. **Precisión en el 10 % de mayor riesgo:** al menos 5 puntos más que la regla de procedimiento, y el intervalo del
   95 % de la diferencia queda sobre cero.
2. **PR-AUC:** mejor que la regla de rubro; el intervalo del 95 % de la diferencia queda sobre cero.
3. **Calibración:** entre 0.90 y 1.10 desiertas observadas por cada una esperada.
4. **Estabilidad:** supera a la regla de procedimiento en precisión tanto en mayo como en junio.

Los intervalos remuestrean entidades completas y comparan modelo y reglas en las mismas convocatorias. Los 5 puntos son una decisión
práctica: de cada 100 convocatorias marcadas, 5 desiertas más encontradas. **Si no se cumple, se publica que la regla basta.**
"""  # noqa: E501  (texto en Markdown)


def main():
    with duckdb.connect(str(armar.CARPETA / "base.duckdb"), read_only=True, config=c.LIMITES) as con:
        con.execute(armar.CONVOCATORIAS.split("-- Una convocatoria puede tener varios registros")[0])
        texto = redactar(medir(con))
    (c.DOCS / "modelo_diseno.md").write_text(texto, encoding="utf-8", newline="\n")
    print(texto)


if __name__ == "__main__":
    main()
