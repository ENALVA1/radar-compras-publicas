"""Pruebas de calidad. Cada consulta devuelve (filas que incumplen, filas revisadas).

Tolerancia: CERO en todas. Hay dos grupos:
  * tuberia: si falla, el error es nuestro.
  * origen:  si falla, el dato publicado es incoherente. Se deja en rojo a
             proposito: se documenta, no se esconde.
"""
import pytest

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
FORANEAS = [  # (hija, columnas, madre, columnas en la madre, grupo)
    ("plata.procesos", "id_entidad", "plata.entidades", "id_entidad", "tuberia"),
    ("plata.items", "ocid", "plata.procesos", "ocid", "tuberia"),
    ("plata.adjudicaciones", "ocid", "plata.procesos", "ocid", "tuberia"),
    ("plata.adjudicacion_proveedor", "ocid, id_adjudicacion", "plata.adjudicaciones", "ocid, id_adjudicacion", "tuberia"),
    ("plata.adjudicacion_proveedor", "id_proveedor", "plata.proveedores", "id_proveedor", "tuberia"),
    ("plata.adjudicacion_items", "ocid, id_item", "plata.items", "ocid, id_item", "origen"),
    ("plata.contratos", "ocid, id_adjudicacion", "plata.adjudicaciones", "ocid, id_adjudicacion", "origen"),
    ("oro.fct_proceso", "id_entidad", "oro.dim_entidad", "id_entidad", "tuberia"),
    ("oro.fct_proceso", "id_procedimiento", "oro.dim_procedimiento", "id_procedimiento", "tuberia"),
    ("oro.fct_proceso", "fecha_publicacion", "oro.dim_fecha", "fecha", "tuberia"),
    ("oro.fct_item", "ocid", "oro.fct_proceso", "ocid", "tuberia"),
    ("oro.fct_adjudicacion", "id_proveedor", "oro.dim_proveedor", "id_proveedor", "tuberia"),
    ("oro.fct_adjudicacion", "fecha_adjudicacion", "oro.dim_fecha", "fecha", "tuberia"),
]
REGLAS = {  # nombre: (grupo, descripcion, condicion de INCUMPLIMIENTO, tabla)
    "nulos_items_estado": ("origen", "Todo ítem tiene estado", "estado IS NULL", "plata.items"),
    "nulos_items_cubso": ("origen", "Todo ítem tiene código de catálogo CUBSO", "codigo_cubso IS NULL", "plata.items"),
    "nulos_procesos_procedimiento": ("origen", "Todo proceso indica el tipo de procedimiento", "procedimiento IS NULL", "plata.procesos"),
    "nulos_procesos_monto": ("origen", "Todo proceso publica un monto mayor que cero", "monto IS NULL", "plata.procesos"),
    "monto_sin_tipo_cambio": ("origen", "Todo monto en otra moneda puede pasarse a soles", "monto IS NOT NULL AND monto_pen IS NULL", "plata.procesos"),
    "montos_procesos": ("origen", "Montos de proceso entre 0 y 10 mil millones de soles", "monto_pen < 0 OR monto_pen > 1e10", "plata.procesos"),
    "montos_adjudicaciones": ("origen", "Montos adjudicados positivos y bajo 10 mil millones", "monto IS NULL OR monto < 0 OR monto_pen > 1e10", "plata.adjudicaciones"),
    "montos_contratos": ("origen", "Montos contratados positivos y bajo 10 mil millones", "monto IS NULL OR monto < 0 OR monto_pen > 1e10", "plata.contratos"),
    "convocatoria_orden": ("origen", "La convocatoria no termina antes de empezar", "fecha_fin_convocatoria < fecha_convocatoria", "plata.procesos"),
    "contrato_orden": ("origen", "El contrato no termina antes de empezar", "fecha_fin < fecha_inicio", "plata.contratos"),
    "contrato_firma_futura": ("origen", "Ningún contrato firmado después de la recolección (4 oct 2026)", "fecha_firma > DATE '2026-10-04'", "plata.contratos"),
    "contrato_duracion": ("origen", "Ningún contrato dura más de 10 años", "fecha_fin > fecha_inicio + INTERVAL 10 YEAR", "plata.contratos"),
    "tipo_consorcio": ("tuberia", "es_consorcio coincide con el tipo y nunca lleva RUC", "es_consorcio <> (tipo_proveedor = 'consorcio') OR (es_consorcio AND ruc IS NOT NULL)", "plata.proveedores"),
    "persona_sin_datos": ("tuberia", "Personas naturales y otros códigos sin nombre ni RUC", "tipo_proveedor IN ('persona_natural', 'otro') AND (ruc IS NOT NULL OR nombre IS NOT NULL)", "plata.proveedores"),
    "mes_2026": ("tuberia", "Solo procesos convocados en 2026", "mes_origen NOT BETWEEN '2026-01' AND '2026-12'", "plata.procesos"),
}


def evaluar(con, anotar, grupo, descripcion, sql):
    malas, total = con.execute(sql).fetchone()
    anotar(grupo, descripcion, malas, total)
    assert malas == 0, f"{malas:,} de {total:,} filas incumplen: {descripcion}"


@pytest.mark.parametrize("tabla", CLAVES)
def test_clave_unica(con, anotar, tabla):
    k = CLAVES[tabla]
    nulos = " OR ".join(f"{x.strip()} IS NULL" for x in k.split(","))
    evaluar(con, anotar, "tuberia", f"Clave única y sin nulos: {tabla} ({k})",
            f"SELECT (SELECT count(*) FROM {tabla}) - (SELECT count(*) FROM (SELECT DISTINCT {k} FROM {tabla}))"
            f" + (SELECT count(*) FROM {tabla} WHERE {nulos}), (SELECT count(*) FROM {tabla})")


@pytest.mark.parametrize("hija,ch,madre,cm,grupo", FORANEAS, ids=lambda x: str(x).replace(", ", "+"))
def test_clave_foranea(con, anotar, hija, ch, madre, cm, grupo):
    union = " AND ".join(f"h.{a.strip()} = m.{b.strip()}" for a, b in zip(ch.split(","), cm.split(",")))
    evaluar(con, anotar, grupo, f"{hija} ({ch}) existe en {madre}",
            f"SELECT count(*) FILTER (NOT EXISTS (SELECT 1 FROM {madre} m WHERE {union})), count(*) FROM {hija} h")


@pytest.mark.parametrize("regla", REGLAS)
def test_regla(con, anotar, regla):
    grupo, desc, malo, tabla = REGLAS[regla]
    evaluar(con, anotar, grupo, desc, f"SELECT count(*) FILTER ({malo}), count(*) FROM {tabla}")


def test_adjudicacion_despues_de_convocatoria(con, anotar):
    evaluar(con, anotar, "origen", "Ninguna adjudicación es anterior a la convocatoria",
            """SELECT count(*) FILTER (a.fecha < coalesce(p.fecha_convocatoria, p.fecha_publicacion::DATE)), count(*)
               FROM plata.adjudicaciones a JOIN plata.procesos p USING (ocid)""")


def test_contrato_despues_de_convocatoria(con, anotar):
    evaluar(con, anotar, "origen", "Ningún contrato se firma antes de la convocatoria",
            """SELECT count(*) FILTER (k.fecha_firma < coalesce(p.fecha_convocatoria, p.fecha_publicacion::DATE)), count(*)
               FROM plata.contratos k JOIN plata.procesos p USING (ocid)""")


def test_suma_items_igual_proceso(con, anotar):
    evaluar(con, anotar, "origen", "La suma de los ítems equivale al monto del proceso (±1)",
            """SELECT count(*) FILTER (abs(coalesce(s, 0) - coalesce(monto, 0)) > 1), count(*)
               FROM plata.procesos LEFT JOIN (SELECT ocid, sum(monto) s FROM plata.items GROUP BY 1) USING (ocid)""")


def test_ruc_digito_verificador(con, anotar):
    """El ultimo digito del RUC se calcula con los otros diez (modulo 11)."""
    evaluar(con, anotar, "origen", "Dígito verificador correcto en los RUC de empresas",
            """SELECT count(*) FILTER ((11 - list_sum(list_transform(range(1, 11),
                   lambda i: substr(ruc, i::INT, 1)::INT * [5,4,3,2,7,6,5,4,3,2][i])) % 11) % 10
                   <> substr(ruc, 11, 1)::INT), count(*)
               FROM plata.proveedores WHERE ruc IS NOT NULL""")
