"""Controles de calidad sobre los datos REALES. Aprueba o rechaza la base candidata.

Uso:  python -I src/04_controles.py

Tolerancia cero en todas las reglas. Hay dos clases:
  integridad  claves, relaciones, conciliacion entre capas y datos personales.
              Si una falla es ERROR: el pipeline se detiene y la base no se publica.
  fuente      coherencia de lo que publico la entidad. Si falla, se cuenta lo mismo
              en el archivo original (src/origen.py). Solo si los dos numeros son
              IGUALES es ADVERTENCIA; si difieren, el fallo es nuestro y es ERROR.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb

import config as c
import origen

CLAVES = {  # tabla: columnas que deben identificar UNA fila
    "plata.procesos": "ocid", "plata.items": "ocid, id_item", "plata.entidades": "id_entidad",
    "plata.proveedores": "id_proveedor", "plata.adjudicaciones": "ocid, id_adjudicacion",
    "plata.adjudicacion_proveedor": "ocid, id_adjudicacion, id_proveedor",
    "plata.adjudicacion_items": "ocid, id_adjudicacion, id_item",
    "plata.contratos": "ocid, id_contrato",
    "oro.dim_fecha": "fecha", "oro.dim_entidad": "id_entidad", "oro.dim_proveedor": "id_proveedor",
    "oro.dim_procedimiento": "id_procedimiento", "oro.fct_proceso": "ocid",
    "oro.fct_item": "ocid, id_item", "oro.fct_adjudicacion": "ocid, id_adjudicacion",
}
FORANEAS = [  # (tabla hija, columnas, tabla madre)
    ("plata.procesos", "id_entidad", "plata.entidades"),
    ("plata.items", "ocid", "plata.procesos"),
    ("plata.adjudicaciones", "ocid", "plata.procesos"),
    ("plata.adjudicacion_proveedor", "ocid, id_adjudicacion", "plata.adjudicaciones"),
    ("plata.adjudicacion_proveedor", "id_proveedor", "plata.proveedores"),
    ("oro.fct_proceso", "id_entidad", "oro.dim_entidad"),
    ("oro.fct_proceso", "id_procedimiento", "oro.dim_procedimiento"),
    ("oro.fct_proceso", "fecha_publicacion", "oro.dim_fecha"),
    ("oro.fct_item", "ocid", "oro.fct_proceso"),
    ("oro.fct_adjudicacion", "id_proveedor", "oro.dim_proveedor"),
    ("oro.fct_adjudicacion", "fecha_adjudicacion", "oro.dim_fecha"),
]
CONVOCATORIA = "coalesce(p.fecha_convocatoria, p.fecha_publicacion::DATE)"
# clave (la misma que en origen.py): (descripcion, condicion de INCUMPLIMIENTO, tabla)
FUENTE = {
    "nulos_items_cubso": ("Todo ítem tiene código de catálogo CUBSO", "codigo_cubso IS NULL", "plata.items"),
    "nulos_procesos_monto": ("Todo proceso publica un monto mayor que cero", "monto IS NULL", "plata.procesos"),
    "contrato_antes": ("Ningún contrato se firma antes de la convocatoria", f"t.fecha_firma < {CONVOCATORIA}",
                       "plata.contratos t JOIN plata.procesos p USING (ocid)"),
    "item_en_varias_adjudicaciones": ("Ningún ítem figura en más de una adjudicación", "veces > 1",
        "(SELECT count(*) AS veces FROM plata.adjudicacion_items GROUP BY ocid, id_item)"),
    "suma_items": ("La suma de los ítems equivale al monto del proceso (±1)",
                   "abs(coalesce(s, 0) - coalesce(monto, 0)) > 1",
                   "plata.procesos LEFT JOIN (SELECT ocid, sum(monto) s FROM plata.items GROUP BY 1) USING (ocid)"),
    "contrato_huerfano": ("Todo contrato apunta a una adjudicación que existe",
        "NOT EXISTS (SELECT 1 FROM plata.adjudicaciones a"
        " WHERE a.ocid = t.ocid AND a.id_adjudicacion = t.id_adjudicacion)", "plata.contratos t"),
    "monto_sin_tipo_cambio": ("Todo monto en otra moneda puede pasarse a soles",
                              "monto IS NOT NULL AND monto_pen IS NULL", "plata.procesos"),
    "adjudicacion_antes": ("Ninguna adjudicación es anterior a la convocatoria", f"t.fecha < {CONVOCATORIA}",
                           "plata.adjudicaciones t JOIN plata.procesos p USING (ocid)"),
    "contrato_firma_futura": ("Ningún contrato firmado después de la recolección",
                              "fecha_firma > DATE '{corte}'", "plata.contratos"),
    "nulos_items_estado": ("Todo ítem tiene estado", "estado IS NULL", "plata.items"),
    "contrato_duracion": ("Ningún contrato dura más de 10 años",
                          "fecha_fin > fecha_inicio + INTERVAL 10 YEAR", "plata.contratos"),
    "montos_adjudicaciones": ("Montos adjudicados positivos y bajo 10 mil millones",
                              "monto IS NULL OR monto < 0 OR monto_pen > 1e10", "plata.adjudicaciones"),
    "nulos_procesos_procedimiento": ("Todo proceso indica el tipo de procedimiento",
                                     "procedimiento IS NULL", "plata.procesos"),
    "montos_procesos": ("Montos de proceso entre 0 y 10 mil millones de soles",
                        "monto_pen < 0 OR monto_pen > 1e10", "plata.procesos"),
    "montos_contratos": ("Montos contratados positivos y bajo 10 mil millones",
                         "monto IS NULL OR monto < 0 OR monto_pen > 1e10", "plata.contratos"),
    "convocatoria_orden": ("La convocatoria no termina antes de empezar",
                           "fecha_fin_convocatoria < fecha_convocatoria", "plata.procesos"),
    "contrato_orden": ("El contrato no termina antes de empezar", "fecha_fin < fecha_inicio", "plata.contratos"),
    "adjudicacion_item_huerfano": ("Todo ítem adjudicado existe en su proceso",
        "NOT EXISTS (SELECT 1 FROM plata.items i WHERE i.ocid = t.ocid AND i.id_item = t.id_item)",
        "plata.adjudicacion_items t"),
    "ruc_digito": ("Dígito verificador correcto en los RUC de empresas",
        "(11 - list_sum(list_transform(range(1, 11), lambda i: substr(ruc, i::INT, 1)::INT"
        " * [5,4,3,2,7,6,5,4,3,2][i])) % 11) % 10 <> substr(ruc, 11, 1)::INT",
        "(SELECT ruc FROM plata.proveedores WHERE ruc IS NOT NULL)"),
}

CRUDO = """CREATE TEMP TABLE crudo AS SELECT ocid, mes_origen,
      json_array_length(j, '$.tender.items') AS items,
      coalesce(json_array_length(j, '$.awards'), 0) AS adjudicaciones,
      coalesce(json_array_length(j, '$.contracts'), 0) AS contratos,
      json_extract_string(j, '$.parties[*].id') AS ids,
      json_extract_string(j, '$.parties[*].name') AS nombres,
      j->>'date' AS actualizado, fuente
    FROM (SELECT ocid, mes_origen, fuente, documento::JSON AS j FROM bronce WHERE left(mes_origen, 4) = '{anio}')
    QUALIFY row_number() OVER (PARTITION BY ocid ORDER BY actualizado DESC, fuente) = 1"""

SIN_DOCUMENTOS = """
    WITH personas AS (SELECT DISTINCT substr(x, 8) ruc FROM (SELECT unnest(ids) x FROM temp.crudo)
                      WHERE regexp_matches(x, '^PE-RUC-1[057][0-9]{9}$')),
         prohibido AS (SELECT ruc AS n FROM personas UNION
                       SELECT substr(ruc, 3, 8) FROM personas WHERE ruc LIKE '10%'),
         numeros AS (SELECT columna, unnest(regexp_extract_all(texto, '[0-9]+')) n FROM temp.textos)
    SELECT count(*) FILTER (n IN (SELECT n FROM prohibido)), count(*) FROM numeros
    WHERE length(n) = 11 OR (length(n) = 8 AND columna LIKE '%descripcion')"""

# Nombres completos de TODAS las personas participantes, en orden "apellidos
# nombres" y "nombres apellidos", buscados en todos los textos.
SIN_NOMBRES = r"""
    WITH n AS (SELECT DISTINCT string_split_regex(trim(upper(strip_accents(nombre))), '[^A-Z0-9]+') p
               FROM (SELECT unnest(ids) id, unnest(nombres) nombre FROM temp.crudo)
               WHERE regexp_matches(id, '^PE-RUC-1[057][0-9]{9}$')),
         frases AS (SELECT array_to_string(p, ' ') f FROM n WHERE len(p) BETWEEN 3 AND 6 UNION
                    SELECT array_to_string(p[3:] || p[1:2], ' ') FROM n WHERE len(p) BETWEEN 3 AND 6),
         t AS (SELECT row_number() OVER () id, string_split_regex(upper(strip_accents(texto)), '[^A-Z0-9]+') w
               FROM temp.textos WHERE regexp_matches(columna, 'descripcion|nomenclatura|nombre')),
         g AS (SELECT id, unnest(flatten(list_transform([3,4,5,6], lambda k:
                      list_transform(range(1, len(w) - k + 2),
                                     lambda i: array_to_string(w[i:i+k-1], ' '))))) f FROM t)
    SELECT (SELECT count(DISTINCT id) FROM g WHERE f IN (SELECT f FROM frases)), (SELECT count(*) FROM t)"""


def integridad(con):
    """Genera (descripcion, filas que incumplen, filas revisadas)."""
    def uno(sql):
        return con.execute(sql).fetchone()

    for tabla, k in CLAVES.items():
        nulos = " OR ".join(f"{x.strip()} IS NULL" for x in k.split(","))
        total = uno(f"SELECT count(*) FROM {tabla}")[0]
        distintas = uno(f"SELECT count(*) FROM (SELECT DISTINCT {k} FROM {tabla})")[0]
        yield (f"Clave única y sin nulos: {tabla} ({k})",
               total - distintas + uno(f"SELECT count(*) FROM {tabla} WHERE {nulos}")[0], total)
    for hija, k, madre in FORANEAS:
        union = " AND ".join(f"h.{x.strip()} = m.{x.strip().replace('fecha_publicacion', 'fecha')}"
                             if madre != "oro.dim_fecha" else f"h.{x.strip()} = m.fecha" for x in k.split(","))
        yield (f"{hija} ({k}) existe en {madre}", *uno(
            f"SELECT count(*) FILTER (NOT EXISTS (SELECT 1 FROM {madre} m WHERE {union})), count(*) FROM {hija} h"))
    yield ("es_consorcio coincide con el tipo y nunca lleva RUC", *uno(
        "SELECT count(*) FILTER (es_consorcio <> (tipo_proveedor = 'consorcio') OR (es_consorcio AND"
        " ruc IS NOT NULL)), count(*) FROM plata.proveedores"))
    yield (f"Solo procesos convocados en {c.ANIO}", *uno(
        f"SELECT count(*) FILTER (left(mes_origen, 4) <> '{c.ANIO}'), count(*) FROM plata.procesos"))

    # Conciliacion mes por mes: un total correcto podria esconder errores que se compensan.
    for campo, tabla in (("1", "plata.procesos"), ("items", "plata.items"),
                         ("adjudicaciones", "plata.adjudicaciones"), ("contratos", "plata.contratos")):
        origen_mes = "plata.procesos" if tabla == "plata.procesos" else f"{tabla} JOIN plata.procesos USING (ocid)"
        yield (f"Bronce y {tabla}: mismos registros en cada mes", *uno(f"""
            WITH b AS (SELECT mes_origen m, sum({campo}) n FROM temp.crudo GROUP BY 1),
                 s AS (SELECT mes_origen m, count(*) n FROM {origen_mes} GROUP BY 1)
            SELECT sum(abs(coalesce(b.n, 0) - coalesce(s.n, 0)))::BIGINT, sum(b.n)::BIGINT
            FROM b FULL JOIN s USING (m)"""))
    for plata, oro, medida in (("plata.procesos", "oro.fct_proceso", "monto_pen"),
                               ("plata.items", "oro.fct_item", "monto_pen"),
                               ("plata.adjudicaciones", "oro.fct_adjudicacion", "monto_adjudicado_pen")):
        n1, s1 = uno(f"SELECT count(*), coalesce(sum(monto_pen), 0) FROM {plata}")
        n2, s2 = uno(f"SELECT count(*), coalesce(sum({medida}), 0) FROM {oro}")
        distinto = abs(s1 - s2) > 1e-9 * max(abs(s1), 1)
        yield f"{plata} y {oro}: mismas filas y mismo dinero", max(abs(n1 - n2), int(distinto)), n1

    yield ("Personas naturales y otros códigos sin nombre ni RUC", *uno(
        "SELECT count(*) FILTER (tipo_proveedor IN ('persona_natural', 'otro') AND (ruc IS NOT NULL OR"
        " nombre IS NOT NULL)), count(*) FROM plata.proveedores"))
    yield ("Ningún RUC ni DNI de persona natural en plata u oro", *uno(SIN_DOCUMENTOS))
    yield ("Ningún nombre completo de persona participante en los textos", *uno(SIN_NOMBRES))


def clasificar(malas, en_original):
    """Regla de severidad para las incoherencias de la fuente."""
    if malas != en_original:
        return "error"
    return "advertencia" if malas else "pasa"


def evaluar(base):
    con = duckdb.connect(config=c.LIMITES)
    con.execute(f"ATTACH '{base.as_posix()}' AS radar (READ_ONLY)")
    con.execute("USE radar")
    con.execute(f"CREATE TEMP VIEW bronce AS SELECT * FROM read_parquet('{(c.BRONCE / '*.parquet').as_posix()}')")
    con.execute(CRUDO.format(anio=c.ANIO))
    cols = con.execute("""SELECT schema_name || '.' || table_name, column_name FROM duckdb_columns()
        WHERE database_name = 'radar' AND schema_name IN ('plata', 'oro') AND data_type = 'VARCHAR'""").fetchall()
    con.execute("CREATE TEMP TABLE textos AS " + " UNION ALL ".join(
        f"SELECT '{t}.{x}' AS columna, {x} AS texto FROM (SELECT DISTINCT {x} FROM {t} WHERE {x} IS NOT NULL)"
        for t, x in cols))
    res = [dict(clase="integridad", regla=d, malas=m, total=t, original=None, estado="error" if m else "pasa")
           for d, m, t in integridad(con)]
    original, corte = origen.contar(), c.fecha_recoleccion().isoformat()
    for clave, (desc, malo, tabla) in FUENTE.items():
        malo = malo.replace("{corte}", corte)
        malas, total = con.execute(f"SELECT count(*) FILTER ({malo}), count(*) FROM {tabla}").fetchone()
        o = original.get(clave, 0)
        res.append(dict(clase="fuente", regla=desc, malas=malas, total=total, original=o,
                        estado=clasificar(malas, o)))
    con.close()
    return res


def main():
    candidata = c.CANDIDATA.exists()
    res = evaluar(c.CANDIDATA if candidata else c.BASE)
    c.CONTROLES.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    for r in res:
        if r["estado"] != "pasa":
            print(f"{r['estado'].upper():<12}{r['malas']:>8,} de {r['total']:>8,}  {r['regla']}")
    cuenta = {e: sum(r["estado"] == e for r in res) for e in ("pasa", "advertencia", "error")}
    print(cuenta)
    if cuenta["error"]:
        raise SystemExit("RECHAZADA: hay errores. La base oficial no se modifico.")
    if candidata:
        c.CANDIDATA.replace(c.BASE)
        print(f"APROBADA: publicada en {c.BASE.name}")


if __name__ == "__main__":
    main()
