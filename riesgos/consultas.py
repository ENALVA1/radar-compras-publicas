"""Control 3: una lista de lo permitido en una consulta. Lo que no esta en la lista, no pasa.

La regla de fondo: lo que se muestra debe salir de una columna de las tres tablas, no de algo escrito en la consulta.
"""
import json
import re

import comprobaciones as k

COLUMNAS = {
    "procesos": """mes fecha_publicacion tipo_compra procedimiento departamento provincia entidad monto_convocado_soles
        monto_publicado participantes items items_desiertos cerrado desierto numero_convocatoria registro_unico""".split(),
    "items": """mes fecha_publicacion tipo_compra procedimiento departamento provincia entidad grupo rubro estado
        monto_convocado_soles cerrado desierto""".split(),
    "adjudicaciones": """fecha_adjudicacion tipo_compra procedimiento departamento provincia entidad tipo_proveedor
        monto_adjudicado_soles vigente""".split()}
TODAS = {c for lista in COLUMNAS.values() for c in lista}
RESUMEN = {"count_star", "count", "sum", "avg", "min", "max", "median", "quantile_cont"}
FUNCIONES = RESUMEN | {"*", "/", "-", "round", "nullif", "coalesce", "month", "year", "date_part", "lower", "upper",
                       "~~", "~~*", "!~~"}
ORIGENES = {"BASE_TABLE", "SUBQUERY"}
ESCALAS = {"100", "100.0", "1", "1.0", "0"}  # para un porcentaje y para contar con CASE
CELDA, RESULTADO = 200, 8_000  # letras


def valor(nodo):
    return str((nodo.get("literal") or {}).get("text") or "")


def mostradas(expresion):
    """Las constantes que podrian verse en el resultado. No cuentan las de una condicion: esas solo eligen filas."""
    if isinstance(expresion, list):
        for x in expresion:
            yield from mostradas(x)
    elif isinstance(expresion, dict):
        if expresion.get("class") == "CONSTANT":
            yield valor(expresion)
        if expresion.get("class") in ("COMPARISON", "CONJUNCTION"):
            hijos = []
        elif expresion.get("function_name") in ("round", "quantile_cont", "date_part", "nullif"):
            # Sus numeros son una opcion (cuantos decimales, que percentil), no un resultado
            hijos = [a for a in expresion["arguments"] if a["expression"].get("class") != "CONSTANT"]
        else:
            hijos = [v for c, v in expresion.items() if c not in ("filter", "when_expr", "order_bys")]
        for x in hijos:
            yield from mostradas(x)


def funciones(nodo):
    return {n["function_name"].lower() for n in k._recorrer(nodo) if n.get("function_name")}


def revisar(con, sql):
    """Levanta ConsultaRechazada con una explicacion que el modelo pueda usar para corregir."""
    def no(razon):
        raise k.ConsultaRechazada(razon)
    sql = sql.strip().rstrip(";")
    sin_textos = re.sub(r"'(?:[^']|'')*'", "''", sql)
    if "--" in sin_textos or "/*" in sin_textos:
        no("Escribe la consulta sin comentarios.")
    arbol = json.loads(con.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0])
    if arbol.get("error") or len(arbol["statements"]) != 1:
        no("Solo se acepta un SELECT válido.")
    nodos = list(k._recorrer(arbol))
    selects = [n for n in nodos if n.get("type") == "SELECT_NODE"]
    for n in nodos:
        if "type" in n and n["type"] in ("SET_OPERATION_NODE", "RECURSIVE_CTE_NODE") or n.get("class") == "WINDOW":
            no("Haz una consulta sencilla: un SELECT con GROUP BY si hace falta.")
    for s in selects:
        if s["from_table"]["type"] not in ORIGENES:
            no("Consulta una de las tres tablas: procesos, items o adjudicaciones.")
        for e in s["select_list"]:
            _columna(e, no)
    extra = [n for s in selects[1:] for n in s["modifiers"] if n["type"] == "LIMIT_MODIFIER"]
    if extra:  # contar un LIMIT 7731 permitiria fabricar esa cifra
        no("No uses LIMIT dentro de una subconsulta.")
    if malas := funciones(nodos) - FUNCIONES:
        no(f"Función no permitida: {', '.join(sorted(malas))}. Usa {', '.join(sorted(RESUMEN - {'count_star'}))}.")
    alias = {str(n.get("alias") or "").lower() for n in nodos}
    if raro := [a for a in alias if a and not re.fullmatch(r"\w{1,40}", a)]:
        no(f"Ponle a la columna un nombre sencillo, sin espacios ni signos: {raro[0][:40]}")
    usadas = {n["column_names"][-1].lower() for n in nodos if n.get("class") == "COLUMN_REF"}
    if ajenas := usadas - TODAS - alias:
        no(f"No existe la columna {', '.join(sorted(ajenas))}.")
    _personas(selects, sin_textos.lower(), sql.lower(), usadas, no)


def _columna(e, no):
    """Cada columna del resultado sale de los datos, no de un texto ni de una cifra escritos en la consulta."""
    if e.get("class") == "STAR":
        no("Elige las columnas que necesitas, no uses *.")
    escritas = list(mostradas(e))
    if not any(n.get("class") == "COLUMN_REF" or n.get("function_name") == "count_star" for n in k._recorrer(e)):
        no("Cada columna del resultado debe salir de las tablas. No escribas cifras ni textos como resultado.")
    if set(escritas) - ESCALAS:
        no("No escribas cifras ni textos como resultado: solo se permite 100 para un porcentaje.")
    usa = funciones(e)
    if any(x.startswith("100") for x in escritas) and not usa & {"/", "avg"}:
        no("Solo multiplica por 100 para calcular un porcentaje.")
    if "0" in escritas and not any(n.get("class") == "CASE" for n in k._recorrer(e)) and "coalesce" not in usa:
        no("No multipliques por cero.")


def _personas(selects, sin_textos, sql, usadas, no):
    """Una persona natural se puede reconocer por el lugar, la fecha y el monto: solo se muestran resumenes amplios."""
    resumida = any(funciones(s["select_list"]) & RESUMEN for s in selects)
    if "adjudicaciones" in sin_textos and not resumida:
        no("De las adjudicaciones solo se muestran resúmenes: usa count, sum, median, min o max.")
    if "persona_natural" not in sql and "tipo_proveedor" not in str([s["group_expressions"] for s in selects]):
        return
    if usadas & {"provincia", "entidad"}:
        no("De las personas naturales solo se muestran resúmenes por departamento, tipo de compra o procedimiento.")
    if "fecha_adjudicacion" in re.sub(r"(month\s*\(|year\s*\(|from)\s*fecha_adjudicacion", "", sin_textos):
        no("De las personas naturales no se muestran días exactos: usa month(fecha_adjudicacion).")


def tamano(resultado):
    """El texto que se le entrega al modelo. Una celda enorme es una tabla entera escondida."""
    celdas = [c for fila in resultado.split("\n") for c in fila.split(" | ")]
    return len(resultado) <= RESULTADO and max(map(len, celdas), default=0) <= CELDA + 200  # los avisos son mas largos
