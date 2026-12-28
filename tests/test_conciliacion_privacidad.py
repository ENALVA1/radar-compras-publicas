"""Conciliacion de conteos entre capas y busqueda de datos personales.

Ambas parten de los datos CRUDOS, no de lo que calculo el pipeline.
"""
import pytest


@pytest.fixture(scope="module")
def crudo(con):
    con.execute("""CREATE TEMP TABLE crudo AS SELECT ocid, mes_origen,
          json_array_length(j, '$.tender.items') AS items,
          coalesce(json_array_length(j, '$.awards'), 0) AS adjudicaciones,
          coalesce(json_array_length(j, '$.contracts'), 0) AS contratos,
          (j->>'$.tender.value.amount')::DOUBLE AS monto,
          json_extract_string(j, '$.parties[*].id') AS ids,
          json_extract_string(j, '$.parties[*].name') AS nombres,
          j->>'date' AS actualizado, fuente
        FROM (SELECT ocid, mes_origen, fuente, documento::JSON AS j FROM bronce WHERE mes_origen LIKE '2026-%')
        QUALIFY row_number() OVER (PARTITION BY ocid ORDER BY actualizado DESC, fuente) = 1""")
    return con


@pytest.mark.parametrize("campo,plata", [
    ("1", "plata.procesos"), ("items", "plata.items"),
    ("adjudicaciones", "plata.adjudicaciones"), ("contratos", "plata.contratos")])
def test_bronce_igual_plata(crudo, anotar, campo, plata):
    """Compara mes por mes: un total correcto podria esconder errores que se compensan."""
    mes = "mes_origen" if plata == "plata.procesos" else "p.mes_origen"
    union = "" if plata == "plata.procesos" else "JOIN plata.procesos p USING (ocid)"
    malas, total = crudo.execute(f"""
        WITH b AS (SELECT mes_origen m, sum({campo}) n FROM temp.crudo GROUP BY 1),
             s AS (SELECT {mes} m, count(*) n FROM {plata} t {union} GROUP BY 1)
        SELECT coalesce(sum(abs(coalesce(b.n, 0) - coalesce(s.n, 0))), 0)::BIGINT, sum(b.n)::BIGINT
        FROM b FULL JOIN s USING (m)""").fetchone()
    anotar("tuberia", f"Bronce y {plata} tienen los mismos registros en cada mes", malas, total)
    assert malas == 0


@pytest.mark.parametrize("plata,oro,medida_plata,medida_oro", [
    ("plata.procesos", "oro.fct_proceso", "monto_pen", "monto_pen"),
    ("plata.items", "oro.fct_item", "monto_pen", "monto_pen"),
    ("plata.adjudicaciones", "oro.fct_adjudicacion", "monto_pen", "monto_adjudicado_pen")])
def test_plata_igual_oro(con, anotar, plata, oro, medida_plata, medida_oro):
    n1, s1 = con.execute(f"SELECT count(*), sum({medida_plata}) FROM {plata}").fetchone()
    n2, s2 = con.execute(f"SELECT count(*), sum({medida_oro}) FROM {oro}").fetchone()
    anotar("tuberia", f"{plata} y {oro}: mismas filas y mismo dinero", abs(n1 - n2), n1)
    assert n1 == n2 and s1 == pytest.approx(s2, rel=1e-9)


@pytest.fixture(scope="module")
def textos(con):
    """Todas las columnas de texto de plata y oro, en una sola tabla."""
    cols = con.execute("""SELECT schema_name || '.' || table_name, column_name FROM duckdb_columns()
        WHERE database_name = 'radar' AND schema_name IN ('plata', 'oro') AND data_type = 'VARCHAR'""").fetchall()
    con.execute("CREATE TEMP TABLE textos AS " + " UNION ALL ".join(
        f"SELECT '{t}.{x}' AS columna, {x} AS texto FROM (SELECT DISTINCT {x} FROM {t} WHERE {x} IS NOT NULL)"
        for t, x in cols))
    return con


def test_sin_documentos_de_personas(crudo, textos, anotar):
    """Ningun RUC real de persona (ni su DNI) aparece en ninguna columna de texto."""
    malas, total = textos.execute("""
        WITH personas AS (SELECT DISTINCT substr(x, 8) ruc FROM (SELECT unnest(ids) x FROM temp.crudo)
                          WHERE regexp_matches(x, '^PE-RUC-1[057][0-9]{9}$')),
             prohibido AS (SELECT ruc AS n FROM personas UNION
                           SELECT substr(ruc, 3, 8) FROM personas WHERE ruc LIKE '10%'),
             numeros AS (SELECT columna, unnest(regexp_extract_all(texto, '[0-9]+')) n FROM temp.textos)
        SELECT count(*) FILTER (n IN (SELECT n FROM prohibido) AND length(n) IN (8, 11)), count(*) FROM numeros
        WHERE length(n) = 11 OR (length(n) = 8 AND columna LIKE '%descripcion')""").fetchone()
    anotar("tuberia", "Ningún RUC ni DNI de persona natural en plata u oro", malas, total)
    assert malas == 0


def test_sin_nombres_de_personas(crudo, textos, anotar):
    """Busca nombres completos de TODAS las personas participantes, en orden
    'apellidos nombres' y 'nombres apellidos', en todos los textos."""
    malas, total = textos.execute(r"""
        WITH n AS (SELECT DISTINCT string_split_regex(trim(upper(strip_accents(nombre))), '[^A-Z0-9]+') p
                   FROM (SELECT unnest(ids) id, unnest(nombres) nombre FROM temp.crudo)
                   WHERE regexp_matches(id, '^PE-RUC-1[057][0-9]{9}$')),
             frases AS (SELECT array_to_string(p, ' ') f FROM n WHERE len(p) BETWEEN 3 AND 6 UNION
                        SELECT array_to_string(p[3:] || p[1:2], ' ') FROM n WHERE len(p) BETWEEN 3 AND 6),
             t AS (SELECT row_number() OVER () id, columna,
                          string_split_regex(upper(strip_accents(texto)), '[^A-Z0-9]+') w FROM temp.textos
                   WHERE regexp_matches(columna, 'descripcion|nomenclatura|nombre')),
             g AS (SELECT id, unnest(flatten(list_transform([3,4,5,6], lambda k:
                          list_transform(range(1, len(w) - k + 2), lambda i: array_to_string(w[i:i+k-1], ' '))))) f FROM t)
        SELECT (SELECT count(DISTINCT id) FROM g WHERE f IN (SELECT f FROM frases)), (SELECT count(*) FROM t)""").fetchone()
    anotar("tuberia", "Ningún nombre completo de persona natural en los textos de plata u oro", malas, total)
    assert malas == 0
