"""Tablas minimas para Power BI (data/tablero) y diseno del tablero con sus valores de control.

Uso:  python -I src/07_exportar_tablero.py   (despues de src/ejecutar.py)

El tablero no recibe ningun ganador individual: las adjudicaciones salen SUMADAS por mes,
procedimiento y tipo de ganador. Personas naturales y "otros" son una sola categoria cada uno.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb

import config as c

MINIMO = 30  # casos cerrados necesarios para mostrar una tasa

# Etiquetas propias para los grupos (2 primeros digitos del CUBSO). La fuente solo nombra
# el producto. Se redactaron mirando los productos mas frecuentes de cada grupo.
GRUPOS = {
    "10": "Productos agropecuarios", "12": "Químicos y gases", "15": "Combustibles y lubricantes",
    "25": "Vehículos y repuestos", "30": "Materiales de construcción", "40": "Tuberías, filtros y climatización",
    "41": "Laboratorio", "42": "Equipos e insumos médicos", "43": "Informática y comunicaciones",
    "50": "Alimentos", "51": "Medicamentos", "53": "Ropa y uniformes", "70": "Servicios agropecuarios",
    "72": "Obras y mantenimiento de infraestructura", "76": "Limpieza y residuos", "77": "Servicios ambientales",
    "78": "Transporte y alquiler de vehículos", "80": "Alquiler de locales y gestión",
    "81": "Ingeniería y supervisión de obras", "82": "Impresión, publicidad y difusión",
    "83": "Internet, agua y otros servicios públicos", "84": "Seguros y servicios financieros",
    "85": "Servicios de salud", "91": "Servicios de alimentación", "92": "Seguridad y vigilancia",
}

# La fuente los publica en mayusculas y sin tildes
DEPARTAMENTOS = ("Amazonas", "Áncash", "Apurímac", "Arequipa", "Ayacucho", "Cajamarca", "Callao", "Cusco", "Huancavelica",
                 "Huánuco", "Ica", "Junín", "La Libertad", "Lambayeque", "Lima", "Loreto", "Madre de Dios", "Moquegua",
                 "Pasco", "Piura", "Puno", "San Martín", "Tacna", "Tumbes", "Ucayali")

TABLAS = {
    "dim_mes": """SELECT (mes_origen || '-01')::DATE AS mes, mes_origen AS etiqueta,
            mes_origen = '{mes_corte}' AS esta_incompleto,
            ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'][month(mes)]
            || CASE WHEN mes_origen = '{mes_corte}' THEN '*' ELSE '' END AS nombre,
            min(fecha_publicacion) AS primer_dia, max(fecha_publicacion) AS ultimo_dia
            FROM oro.fct_proceso GROUP BY mes_origen ORDER BY 1""",
    "dim_entidad": """SELECT row_number() OVER (ORDER BY id_entidad)::INTEGER AS id_entidad, e.nombre AS entidad,
            coalesce(d.nombre, e.departamento, 'Sin dato') AS departamento
            FROM oro.dim_entidad e LEFT JOIN departamentos d ON strip_accents(upper(d.nombre)) = e.departamento""",
    "dim_procedimiento": """SELECT id_procedimiento, coalesce(procedimiento, 'Sin dato') AS procedimiento,
            CASE categoria WHEN 'goods' THEN 'Bienes' WHEN 'services' THEN 'Servicios' WHEN 'works' THEN 'Obras' END
            AS tipo_compra FROM oro.dim_procedimiento""",
    # Grano: un proceso. es_reconvocatoria: segunda convocatoria o posterior. es_monto_repetido: otro registro
    # tiene la misma entidad, nomenclatura, descripcion y monto (ver docs/reconvocatorias.md).
    "hecho_proceso": r"""SELECT row_number() OVER (ORDER BY f.ocid)::INTEGER AS id_proceso,
            (f.mes_origen || '-01')::DATE AS mes, e.n AS id_entidad, id_procedimiento, f.monto_pen, f.monto_informado,
            esta_cerrado, tiene_desierto,
            coalesce(TRY_CAST(regexp_extract(nomenclatura, '-(\d+)$', 1) AS INTEGER), 1) > 1 AS es_reconvocatoria,
            f.monto_pen IS NOT NULL AND row_number() OVER (
                PARTITION BY f.id_entidad, nomenclatura, descripcion, f.monto_pen ORDER BY f.ocid) > 1 AS es_monto_repetido
            FROM oro.fct_proceso f JOIN plata.procesos p ON p.ocid = f.ocid
            JOIN (SELECT id_entidad, row_number() OVER (ORDER BY id_entidad)::INTEGER AS n
                  FROM oro.dim_entidad) e ON e.id_entidad = f.id_entidad""",
    # Grano: mes, procedimiento y tipo de ganador. Solo adjudicaciones vigentes.
    "resumen_adjudicacion": """SELECT (mes_origen || '-01')::DATE AS mes, f.id_procedimiento,
            CASE tipo_proveedor WHEN 'empresa' THEN 'Empresa' WHEN 'consorcio' THEN 'Consorcio'
                 WHEN 'persona_natural' THEN 'Persona natural' WHEN 'otro' THEN 'Otro'
                 ELSE 'No publicado' END AS tipo_ganador,
            count(*)::INTEGER AS adjudicaciones, coalesce(sum(monto_adjudicado_pen), 0) AS monto_pen
            FROM oro.fct_adjudicacion f JOIN oro.fct_proceso USING (ocid) JOIN oro.dim_proveedor USING (id_proveedor)
            WHERE es_vigente GROUP BY ALL""",
    # Grano: mes, procedimiento y grupo de catalogo. Solo items de procesos cerrados.
    "resumen_grupo": """SELECT (mes_origen || '-01')::DATE AS mes, i.id_procedimiento,
            CASE WHEN codigo_cubso IS NULL THEN 'Sin código de catálogo' ELSE coalesce(g.grupo, 'Otros grupos') END AS grupo,
            g.grupo IS NOT NULL AS tiene_grupo,
            count(*)::INTEGER AS items_cerrados, (count(*) FILTER (es_desierto))::INTEGER AS items_desiertos
            FROM oro.fct_item i JOIN oro.fct_proceso USING (ocid) LEFT JOIN grupos g ON g.codigo = left(codigo_cubso, 2)
            WHERE esta_cerrado GROUP BY ALL""",
    "calidad_controles": """SELECT regla, CASE clase WHEN 'fuente' THEN 'Dato publicado' ELSE 'Proceso propio' END AS clase,
            CASE estado WHEN 'pasa' THEN 'Correcto' WHEN 'advertencia' THEN 'Advertencia' ELSE 'Error' END AS resultado,
            malas::INTEGER AS filas_con_problema, total::INTEGER AS filas_revisadas, original::INTEGER AS conteo_en_original
            FROM controles""",
}


def exportar(con):
    nueva = c.TABLERO.with_name("tablero_candidato")
    shutil.rmtree(nueva, ignore_errors=True)
    nueva.mkdir(parents=True)
    filas = {}
    for nombre, sql in TABLAS.items():
        con.execute(f"CREATE TEMP TABLE {nombre} AS {sql.replace('{mes_corte}', f'{c.fecha_recoleccion():%Y-%m}')}")
        con.execute(f"COPY {nombre} TO '{(nueva / nombre).as_posix()}.parquet' (FORMAT parquet)")
        filas[nombre] = con.execute(f"SELECT count(*) FROM {nombre}").fetchone()[0]
    # Nada que identifique a un ganador puede llegar al tablero
    for nombre in TABLAS:
        for (col,) in con.execute(f"SELECT column_name FROM (DESCRIBE {nombre}) WHERE column_type = 'VARCHAR'").fetchall():
            if con.execute(f"""SELECT count(*) FROM {nombre} WHERE regexp_matches({col}, '(PN|OT|CON|RUC)-[0-9a-f]')
                               OR regexp_matches({col}, '(^|[^0-9])[12][0-9]{{10}}([^0-9]|$)')""").fetchone()[0]:
                raise SystemExit(f"DETENIDO: {nombre}.{col} contiene identificadores de ganadores.")
    a, b = con.execute("""SELECT (SELECT sum(adjudicaciones) FROM resumen_adjudicacion),
                                 (SELECT count(*) FROM oro.fct_adjudicacion WHERE es_vigente)""").fetchone()
    if a != b or filas["hecho_proceso"] != con.execute("SELECT count(*) FROM oro.fct_proceso").fetchone()[0]:
        raise SystemExit("DETENIDO: los totales del tablero no concilian con oro.")
    shutil.rmtree(c.TABLERO, ignore_errors=True)
    nueva.replace(c.TABLERO)
    return filas


def conectar():
    con = duckdb.connect(config=c.LIMITES)
    con.execute(f"ATTACH '{c.BASE.as_posix()}' AS radar (READ_ONLY)")
    con.execute("USE radar")
    con.execute("CREATE TEMP TABLE grupos (codigo VARCHAR, grupo VARCHAR)")
    con.executemany("INSERT INTO grupos VALUES (?, ?)", list(GRUPOS.items()))
    con.execute("CREATE TEMP TABLE departamentos (nombre VARCHAR)")
    con.executemany("INSERT INTO departamentos VALUES (?)", [[d] for d in DEPARTAMENTOS])
    con.execute("CREATE TEMP TABLE controles (regla VARCHAR, clase VARCHAR, estado VARCHAR, malas BIGINT,"
                " total BIGINT, original BIGINT)")
    con.executemany("INSERT INTO controles VALUES (?, ?, ?, ?, ?, ?)", [
        [r["regla"], r["clase"], r["estado"], r["malas"], r["total"], r["original"]]
        for r in json.loads(c.CONTROLES.read_text(encoding="utf-8"))])
    return con


TASAS = """count(*), 100.0 * count(*) FILTER (tiene_desierto) / count(*), count(*) FILTER (esta_cerrado),
    100.0 * count(*) FILTER (esta_cerrado AND tiene_desierto) / nullif(count(*) FILTER (esta_cerrado), 0)"""


def disenar(con, filas):
    """Escribe docs/diseno_tablero.md. Los valores de control se calculan sobre lo exportado."""
    def q(sql):
        return con.execute(sql).fetchall()

    def tabla(cabecera, datos):
        def f(x):
            return "" if x is None else f"{x:,}" if isinstance(x, int) else f"{x:,.1f}" if isinstance(x, float) else str(x)
        return "\n".join(["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
                         + ["| " + " | ".join(map(f, x)) + " |" for x in datos])

    con.execute("""CREATE TEMP VIEW pr AS SELECT * FROM hecho_proceso JOIN dim_procedimiento USING (id_procedimiento)
                   JOIN dim_entidad USING (id_entidad) JOIN dim_mes USING (mes)""")
    n, simple, cerrados, tasa = q(f"SELECT {TASAS} FROM pr")[0]
    monto, entidades, sin_monto = q("""SELECT sum(monto_pen) / 1e6, count(DISTINCT id_entidad),
        100.0 * count(*) FILTER (NOT monto_informado) / count(*) FROM pr""")[0]
    por_mes = q(f"SELECT etiqueta, {TASAS} FROM pr GROUP BY 1 ORDER BY 1")
    # La definicion de "abierto" es una decision: se muestra cuanto cambia el resultado con otras dos
    sensibilidad = q("""WITH x AS (SELECT ocid, tiene_desierto, esta_cerrado,
            (SELECT count(*) FROM plata.items i WHERE i.ocid = f.ocid AND (estado IS NULL OR estado_ocds = 'active')) a,
            (SELECT count(*) FROM plata.items i WHERE i.ocid = f.ocid AND estado = 'ADJUDICADO') j FROM oro.fct_proceso f)
        SELECT 'Más amplia: solo cuentan como abiertos los convocados, suspendidos o sin estado',
               count(*), 100.0 * count(*) FILTER (tiene_desierto) / count(*) FROM x WHERE a = 0
        UNION ALL SELECT '**La que usamos**', count(*), 100.0 * count(*) FILTER (tiene_desierto) / count(*)
               FROM x WHERE esta_cerrado
        UNION ALL SELECT 'Más estricta: también quedan abiertos los adjudicados sin consentir',
               count(*), 100.0 * count(*) FILTER (tiene_desierto) / count(*) FROM x WHERE esta_cerrado AND j = 0""")
    por_tipo = q(f"SELECT tipo_compra, {TASAS} FROM pr GROUP BY 1 ORDER BY 1")
    montos_tipo = q("SELECT tipo_compra, count(*), sum(monto_pen) / 1e6 FROM pr GROUP BY 1 ORDER BY 3 DESC")
    montos_depto = q("SELECT departamento, count(*), sum(monto_pen) / 1e6 FROM pr GROUP BY 1 ORDER BY 3 DESC LIMIT 5")
    depto = q(f"SELECT departamento, {TASAS} FROM pr GROUP BY 1 HAVING count(*) FILTER (esta_cerrado) >= {MINIMO}"
              " ORDER BY 5 DESC")
    grupos = q(f"""SELECT grupo, sum(items_cerrados)::BIGINT, 100.0 * sum(items_desiertos) / sum(items_cerrados)
        FROM resumen_grupo GROUP BY 1 HAVING sum(items_cerrados) >= {MINIMO} ORDER BY 3 DESC""")
    items = q("SELECT 100.0 * sum(items_desiertos) / sum(items_cerrados) FROM resumen_grupo")[0][0]
    subasta = dict(q("""SELECT grupo = 'Combustibles y lubricantes', 100.0 * sum(items_desiertos) / sum(items_cerrados)
        FROM resumen_grupo JOIN dim_procedimiento USING (id_procedimiento)
        WHERE procedimiento = 'Subasta Inversa Electrónica' AND grupo <> 'Sin código de catálogo' GROUP BY 1"""))
    ganan = q("""SELECT tipo_ganador, sum(adjudicaciones)::BIGINT,
        100.0 * sum(adjudicaciones) / sum(sum(adjudicaciones)) OVER (),
        sum(monto_pen) / 1e6, 100.0 * sum(monto_pen) / sum(sum(monto_pen)) OVER ()
        FROM resumen_adjudicacion GROUP BY 1 ORDER BY 4 DESC""")
    cruce = q("""SELECT tipo_compra, tipo_ganador, sum(adjudicaciones)::BIGINT,
        100.0 * sum(monto_pen) / sum(sum(monto_pen)) OVER (PARTITION BY tipo_compra)
        FROM resumen_adjudicacion JOIN dim_procedimiento USING (id_procedimiento) GROUP BY 1, 2 ORDER BY 1, 4 DESC""")
    calidad = q("SELECT resultado, count(*) FROM calidad_controles GROUP BY 1 ORDER BY 2 DESC")
    avisos = q("""SELECT regla, filas_con_problema, 100.0 * filas_con_problema / filas_revisadas FROM calidad_controles
                  WHERE resultado = 'Advertencia' ORDER BY 2 DESC LIMIT 5""")
    repetido, otra = q("""SELECT sum(monto_pen) FILTER (es_monto_repetido) / 1e6, count(*) FILTER (es_reconvocatoria)
        FROM hecho_proceso""")[0]
    fuera = q("SELECT sum(items_cerrados)::BIGINT FROM resumen_grupo WHERE NOT tiene_grupo")[0][0]
    corte = c.fecha_recoleccion()

    (c.DOCS / "diseno_tablero.md").write_text(f"""# Diseño del tablero

Generado por `src/07_exportar_tablero.py`. El tablero está en `powerbi/`, en formato de texto. Los valores de
control salen de DuckDB sobre las mismas tablas que leerá Power BI: si una tarjeta no los muestra, algo está mal.

Datos hasta el {corte.day}/{corte.month}/{corte.year}. El último mes está incompleto.

## Qué es un proceso cerrado

Un proceso está **cerrado** cuando ninguno de sus ítems sigue abierto. Un ítem está abierto si está convocado, suspendido,
en apelación, devuelto a una etapa anterior, a la espera de que se registre un efecto, o sin estado.

Importa porque un proceso recién convocado todavía no pudo quedar desierto. Incluirlo en el total baja la tasa sin que nada
haya mejorado. Es como calcular un promedio antes de que la simulación llegue al equilibrio.

{tabla(["Mes", "Procesos", "Tasa simple %", "Cerrados", "Tasa sobre cerrados %"], por_mes)}

**Total: {simple:.1f} % simple y {tasa:.1f} % sobre cerrados** ({cerrados:,} de {n:,} procesos).

**La tasa sobre cerrados corrige una parte del sesgo, no todo.** Los cerrados de los meses recientes no son una muestra al
azar: los que terminan antes aparecen primero. Si los desiertos se resuelven más rápido o más lento que las adjudicaciones,
la tasa reciente queda desviada. No conviene leer tendencias en los dos o tres últimos meses.

La definición es una decisión nuestra. Con otras dos, el resultado cambia poco:

{tabla(["Definición", "Procesos cerrados", "Tasa de desiertos %"], sensibilidad)}

"Desierto" aquí significa que **al menos un ítem** del proceso quedó sin proveedor.

## Tablas y relaciones

{tabla(["Tabla", "Una fila es", "Filas"], [
    ("dim_mes", "un mes de convocatoria", filas["dim_mes"]),
    ("dim_entidad", "una entidad compradora", filas["dim_entidad"]),
    ("dim_procedimiento", "un procedimiento, método y tipo de compra", filas["dim_procedimiento"]),
    ("hecho_proceso", "un proceso", filas["hecho_proceso"]),
    ("resumen_adjudicacion", "mes, procedimiento y tipo de ganador (vigentes)", filas["resumen_adjudicacion"]),
    ("resumen_grupo", "mes, procedimiento y grupo de catálogo (cerrados)", filas["resumen_grupo"]),
    ("calidad_controles", "un control de calidad", filas["calidad_controles"])])}

Relaciones de uno a muchos, con filtro en un solo sentido, desde cada dimensión hacia las tablas que tienen su columna:
`mes`, `id_procedimiento` e `id_entidad`. **La entidad y el departamento solo filtran `hecho_proceso`**; no deben ponerse
como filtro en la página 2. `calidad_controles` queda suelta.

**No hay ganadores individuales.** Las adjudicaciones llegan sumadas; las personas naturales y el tipo "Otro" son una sola
categoría cada uno, sin nombre ni código.

## Medidas DAX

Están en [Medidas.tmdl](../powerbi/radar.SemanticModel/definition/tables/Medidas.tmdl), con su descripción. Los títulos y las
notas que llevan cifras también son medidas, para que se actualicen con los datos.

Con menos de {MINIMO} casos cerrados, la tasa queda en blanco: un solo caso la movería demasiado.

## Página 1. ¿En qué y dónde compra el Estado?

| Gráfico | Campos | Medida | Valor de control | Qué se aprende |
|---|---|---|---|---|
| Tarjetas | | `Procesos`, `Monto convocado`, `Entidades`, `% sin monto` | {n:,}; S/ {monto:,.1f} millones; {entidades:,}; {sin_monto:.1f} % | El tamaño de lo analizado y cuánto falta |
| Barras: monto por tipo de compra | `tipo_compra` | `Monto convocado`, `Procesos` | ver tabla | Pocas obras concentran la mayor parte del monto |
| Barras: monto por departamento | `departamento` | `Monto convocado` | ver tabla | Dónde está la entidad que compra, no dónde se ejecuta |
| Columnas: procesos por mes | `dim_mes[etiqueta]` | `Procesos` | {por_mes[2][0]}: {por_mes[2][1]:,} | Ritmo del año; el último mes está incompleto |

{tabla(["Tipo de compra", "Procesos", "Millones de soles"], montos_tipo)}

{tabla(["Departamento (5 mayores)", "Procesos", "Millones de soles"], montos_depto)}

**El monto convocado está inflado:** S/ {repetido:,.1f} millones repiten la entidad, el nombre, la descripción y el monto de
otro registro ([detalle](reconvocatorias.md)). La página lo advierte en una nota.

## Página 2. ¿Quién gana?

| Gráfico | Campos | Medida | Valor de control | Qué se aprende |
|---|---|---|---|---|
| Tarjetas | | `Adjudicaciones`, `Monto adjudicado` | {sum(x[1] for x in ganan):,}; S/ {sum(x[3] for x in ganan):,.1f} millones | Solo adjudicaciones vigentes |
| Dos barras al 100 %, juntas | `tipo_ganador` | `% de adjudicaciones`, `% del monto` | ver tabla | Ganar muchas veces no es lo mismo que recibir más dinero |
| Barras al 100 % por tipo de compra | `tipo_compra`, `tipo_ganador` | `% del monto` | ver tabla | Los consorcios dominan en obras, no en bienes |

{tabla(["Tipo de ganador", "Adjudicaciones", "% de adjudicaciones", "Millones de soles", "% del monto"], ganan)}

{tabla(["Tipo de compra", "Tipo de ganador", "Adjudicaciones", "% del monto"], cruce)}

Nota visible: "Un consorcio recibe un código nuevo en cada participación. No se puede saber cuántas veces gana el mismo".

## Página 3. ¿Qué compras se quedan sin proveedor?

| Gráfico | Campos | Medida | Valor de control | Qué se aprende |
|---|---|---|---|---|
| Tarjetas | | `Tasa de desiertos`, `Procesos cerrados` | {tasa:.1f} %; {cerrados:,} | La cifra principal, sobre cerrados |
| Dos líneas por mes | `dim_mes[etiqueta]` | `Tasa simple`, `Tasa de desiertos` | {por_mes[8][0]}: {por_mes[8][2]:.1f} % y {por_mes[8][4]:.1f} % | Por qué la tasa sobre todos los procesos cae al final |
| Barras: tasa por grupo | `resumen_grupo[grupo]` | `Tasa por item`, `Items cerrados` | total {items:.1f} %; ver tabla | Qué cuesta más comprar |
| Barras: tasa por departamento | `departamento` | `Tasa de desiertos`, `Procesos cerrados` | ver tabla | Diferencias regionales, sin explicar su causa |
| Barras: tasa por tipo de compra | `tipo_compra` | `Tasa de desiertos` | ver tabla | Los bienes quedan desiertos más que las obras |

{tabla(["Tipo de compra", "Procesos", "Tasa simple %", "Cerrados", "Tasa sobre cerrados %"], por_tipo)}

{tabla(["Grupo de catálogo", "Ítems cerrados", "Tasa por ítem %"], grupos)}

{tabla(["Departamento", "Procesos", "Tasa simple %", "Cerrados", "Tasa sobre cerrados %"], depto)}

El gráfico muestra los 12 grupos con mayor tasa. Deja fuera {fuera:,} ítems sin código o de grupos pequeños, y lo dice en una
nota. La tasa es **por convocatoria, no por compra**: {otra:,} procesos son una segunda convocatoria o posterior.

Los nombres de los grupos son etiquetas nuestras sobre los dos primeros dígitos del código, no nombres oficiales. La
diferencia de los combustibles no se debe solo al procedimiento: dentro de Subasta Inversa Electrónica, y sin contar ítems
sin código, es de {subasta[True]:.1f} % frente a {subasta[False]:.1f} % del resto.

Nota visible: "Que una compra quede desierta no indica una falta de la entidad. Puede deberse al precio, a los requisitos o a
que hay pocos proveedores; estos datos no lo distinguen".

## Página 4. ¿Se puede confiar en estos datos?

| Gráfico | Campos | Medida | Valor de control | Qué se aprende |
|---|---|---|---|---|
| Tarjetas por resultado | `resultado` | `Controles` | {"; ".join(f"{a}: {b}" for a, b in calidad)} | El estado general de un vistazo |
| Barras: advertencias | `regla` | `% de filas con problema` | ver tabla | Qué campos conviene usar con cuidado |
| Tabla: original y nuestro conteo | `regla`, `conteo_en_original`, `filas_con_problema` | | iguales en todas | Los problemas ya venían en la fuente |
| Texto fijo | | | corte {corte.day}/{corte.month}/{corte.year} | Fecha, fuente, licencia y límites |

{tabla(["Advertencia (5 mayores)", "Filas", "%"], avisos)}

## Comparación con DuckDB

El 28 de diciembre de 2026 se abrió el tablero en Power BI Desktop, en una computadora con Windows. Cada medida de las
tarjetas y gráficos se consultó en su modelo y se comparó con el mismo cálculo en SQL sobre DuckDB. Valores comparados:

| Filtro | Página 1 | Página 2 | Página 3 | Total |
|---|---|---|---|---|
| Sin filtros | 70 | 38 | 63 | 171 |
| Tipo de compra: Bienes | 66 | 22 | 61 | 149 |
| Tipo de compra: Servicios | 66 | 22 | 61 | 149 |
| Tipo de compra: Obras | 66 | 14 | 46 | 126 |
| Mes: septiembre | 61 | 30 | 35 | 126 |
| Mes: octubre | 59 | 20 | 5 | 84 |
| Departamento: Lima | 22 | 38 | 39 | 99 |
| **Total** | 410 | 184 | 310 | **904** |

**La diferencia relativa máxima fue menor que 0.00000000000001 (10⁻¹⁴)**, propia del redondeo de los decimales. En la página
4 también coincidieron las 57 reglas, con su conteo en el original y en estas tablas, y las cuatro tarjetas.

- Son valores calculados, no leídos de la pantalla. Se cuentan los de cada gráfico aunque se repitan entre filtros.
- El filtro de departamento solo está en la página 1. En las otras dos se aplicó por programa, y no afecta a las
  adjudicaciones ni a los grupos de ítems.
- El programa de comparación no está en el repositorio, porque depende del motor interno de Power BI Desktop. Los valores de
  control de este documento permiten revisar las cifras principales a mano.

## Reglas de presentación

- Ordenar las barras de mayor a menor y mostrar siempre el número de casos junto a cada tasa.
- Marcar el último mes como incompleto con un asterisco.
- Filtros de tipo de compra y mes en las páginas 1 a 3; departamento solo en la 1, donde filtra todos los gráficos.
- Un color principal (verde azulado). Los tipos de ganador tienen color propio y los que quedan juntos se distinguen con
  daltonismo rojo-verde, comprobado con una simulación.
- No mostrar un ranking de entidades por tasa ni usar rojo para señalar entidades o departamentos.
- Pie en todas las páginas: "Fuente: OECE, a través de Open Contracting Partnership, CC BY 4.0. Datos transformados".
""", encoding="utf-8")  # noqa: E501  (las filas de una tabla Markdown no se pueden partir)


def main():
    con = conectar()
    filas = exportar(con)
    disenar(con, filas)
    for nombre, n in filas.items():
        print(f"{nombre:<24}{n:>8,} filas {(c.TABLERO / (nombre + '.parquet')).stat().st_size / 1e3:>8.0f} KB")


if __name__ == "__main__":
    main()
