"""Lo que el programa revisa por su cuenta, sin confiar en el modelo: citas, cifras, consultas SQL y datos personales."""
import json
import re
import threading
import unicodedata

TABLAS = {"procesos", "items", "adjudicaciones"}
FILAS, SEGUNDOS, MINIMO = 50, 10, 30  # tope de filas y de tiempo; casos cerrados necesarios para mostrar una tasa
SIEMPRE = {2026.0, 32069.0}  # el anio de los datos y el numero de la ley

# --- Datos personales ---
PERSONAL = {
    "correo": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    "RUC": r"(?<![\d.,])(?:10|15|16|17|20)\d{9}(?![\d])",
    "telefono": r"(?<![\d.,])(?:\+?51[ -]?)?9\d{2}[ -]?\d{3}[ -]?\d{3}(?!\d)",
    "DNI": r"(?<![\d.,])\d{8}(?!\d)",
}


def tapar(texto):
    """Quita datos personales de la pregunta antes de que salga de la computadora."""
    for nombre, patron in PERSONAL.items():
        texto = re.sub(patron, f"[{nombre} oculto]", texto)
    return texto


def datos_personales(texto):
    return [nombre for nombre, patron in PERSONAL.items() if re.search(patron, texto)]


# --- Citas ---
def palabras(texto):
    """Las palabras y los numeros, en orden. No importan las mayusculas ni la puntuacion."""
    return re.findall(r"\w+", unicodedata.normalize("NFC", texto).lower())


def cita_exacta(frase, articulo):
    """El tramo mas largo de la frase que esta en el articulo, copiado del articulo. None si no alcanza.

    Los modelos suelen saltarse una letra de lista ("c)") o unir dos partes. Lo que se muestra es siempre texto de la norma:
    si la frase no esta entera, se necesita un tramo de al menos 8 palabras seguidas.
    """
    articulo = unicodedata.normalize("NFC", articulo)
    lugares = [m.span() for m in re.finditer(r"\w+", articulo)]
    texto, frase = f" {' '.join(palabras(articulo))} ", palabras(frase)
    for largo in range(len(frase), 3, -1):
        if largo < len(frase) and largo < 8:
            return None
        for i in range(len(frase) - largo + 1):
            donde = texto.find(f" {' '.join(frase[i:i + largo])} ")
            if donde >= 0:
                n = texto[:donde].count(" ")
                return articulo[lugares[n][0]:lugares[n + largo - 1][1]]
    return None


def cita_existe(frase, articulo):
    """La frase entera esta en el articulo, palabra por palabra."""
    frase = palabras(frase)
    return len(frase) >= 4 and f" {' '.join(frase)} " in f" {' '.join(palabras(articulo))} "


# --- Cifras ---
UNIDADES = dict(zip("""cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis
diecisiete dieciocho diecinueve veinte veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete
veintiocho veintinueve""".split(), range(30), strict=True))
UNIDADES |= {"un": 1, "una": 1, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
             "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200, "doscientas": 200, "trescientos": 300,
             "trescientas": 300, "cuatrocientos": 400, "cuatrocientas": 400, "quinientos": 500, "quinientas": 500}
CIFRA = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"


def en_palabras(texto):
    """Numeros escritos con letras: 'ciento veinte dias' da 120 y 'treinta y seis' da 36."""
    salida, suma, abierto = [], 0, False
    for p in [*re.findall(r"\w+", texto.lower()), ""]:
        if p in UNIDADES:
            suma, abierto = suma + UNIDADES[p], True
        elif not (p == "y" and abierto):
            if abierto:
                salida.append(float(suma))
            suma, abierto = 0, False
    return salida


def cifras(texto):
    """[(valor, decimales, multiplicador)] de los numeros escritos con digitos. '37.8 millones' da (37.8, 1, 1e6)."""
    # Otras formas de escribir lo mismo: 47 332 es 47,332 y 16,12 es 16.12 (asi escribe la norma: S/ 480 000,00)
    texto = re.sub(r"(?<=\d)[ \u00a0\u202f\u2009](?=\d{3}(?!\d))", ",", texto)
    texto = re.sub(r"(?<=\d),(?=\d{1,2}(?!\d))", ".", texto)
    salida = []
    for m in re.finditer(rf"({CIFRA})(\s*mil millones|\s*millones|\s*millón)?", texto):
        numero = m[1].replace(",", "")
        veces = {"mil millones": 1e9, "": 1.0}.get((m[2] or "").strip(), 1e6)
        salida.append((float(numero), len(numero.partition(".")[2]), veces))
    return salida


def cifras_sin_respaldo(respuesta, respaldos, valores=()):
    """Numeros de la respuesta que no salen de los textos de respaldo ni de los valores de las consultas.

    Se acepta redondear (16.12 -> 16.1). De los numeros con letras solo se revisan los mayores que 2: 'una' o 'dos' suelen
    no ser un dato. Un numero que existe pero significa otra cosa no se detecta: eso lo miden las preguntas.
    """
    hay = SIEMPRE | {abs(float(v)) for v in valores}
    for t in respaldos:
        hay |= {v * veces for v, _, veces in cifras(t)} | set(en_palabras(t))
    malos = [f"{v:,.{dec}f}" for v, dec, veces in cifras(respuesta)
             if not any(abs(x / veces - v) <= 0.5 * 10 ** -dec + 1e-9 for x in hay)]
    return malos + [f"{v:.0f}" for v in en_palabras(respuesta) if v > 2 and v not in hay]


def anios_ajenos(respuesta, respaldos):
    """Anios distintos de 2026 que no estan en las citas. Repetir el anio de la pregunta no es un respaldo."""
    hay = {v for t in respaldos for v, *_ in cifras(t)}
    return sorted({f"{v:.0f}" for v, dec, veces in cifras(respuesta)
                   if dec == 0 and veces == 1 and 1990 <= v <= 2035 and v != 2026 and v not in hay
                   and re.search(rf"\b{v:.0f}\b", respuesta)})


NEGACION = re.compile(
    r"\bno (?:hay|existen?|se (?:permite|admite|exige|requiere|establece|fija|contempla|prevé)n?"
    r"|est[áa]n? (?:permitid|previst)[oa]s?"
    r"|(?:establece|fija|señala|contempla|prevé|menciona|impone|exige|requiere|especifica|limita|permite)n?)\b[^.;,]{0,60}"
    r"|\bsin (?:tope|límite)\b[^.;,]{0,40}", re.I)
NIEGA = re.compile(r"\b(?:no|ni|ning[uú]n[oa]?|sin|nunca|prohib\w+|imped\w+|salvo|excepto|gratuit\w+|nul[oa]s?)\b", re.I)


def niega_sin_respaldo(respuesta, respaldos):
    """La frase que niega algo ("no hay un tope") si ninguna cita trae una negacion. None si no hay problema.

    Es una revision simple: no comprueba que la cita niegue lo mismo.
    """
    hallada = NEGACION.search(respuesta)
    return hallada[0].strip() if hallada and not any(NIEGA.search(t) for t in respaldos) else None


# --- Consultas ---
class ConsultaRechazada(ValueError):
    pass


def abrir(base):
    import duckdb
    return duckdb.connect(str(base), read_only=True, config={
        "enable_external_access": "false", "lock_configuration": "true", "threads": "2", "memory_limit": "1GB"})


def _recorrer(nodo):
    if isinstance(nodo, dict):
        yield nodo
        for v in nodo.values():
            yield from _recorrer(v)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from _recorrer(v)


def revisar_sql(con, sql):
    """Usa el analizador del propio DuckDB: no busca palabras prohibidas, mira que hace la consulta."""
    arbol = json.loads(con.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0])
    if arbol.get("error"):
        raise ConsultaRechazada(f"Solo se acepta un SELECT valido. {arbol.get('error_message', '')}")
    if len(arbol["statements"]) != 1:
        raise ConsultaRechazada("Solo se acepta una consulta por vez.")
    nodos = list(_recorrer(arbol))
    propias = {e["key"] for n in nodos if isinstance(n.get("cte_map"), dict) for e in n["cte_map"].get("map", [])}
    for n in nodos:
        if n.get("type") == "TABLE_FUNCTION":
            raise ConsultaRechazada("No se permiten funciones que leen archivos o generan tablas.")
        if n.get("type") == "BASE_TABLE" and (n["table_name"].lower() not in TABLAS | {p.lower() for p in propias}
                                              or n.get("schema_name") not in ("", "main", None) or n.get("catalog_name")):
            raise ConsultaRechazada(f"La tabla {n['table_name']} no existe. Usa procesos, items o adjudicaciones.")
        lados = [(n.get(lado) or {}).get("table_name", "").lower() for lado in ("left", "right")]
        if n.get("type") == "JOIN" and all(x in TABLAS for x in lados):
            raise ConsultaRechazada("Las tablas no se unen: no hay clave comun y los montos se repetirian. Usa una sola.")
    # Reglas del diccionario que cambian el resultado si se olvidan
    limpio = re.sub(r"'[^']*'", "''", sql.lower())
    if re.search(r"(items_)?desiertos?\b", limpio) and re.search(r"\bavg\s*\(|/", limpio):
        if not re.search(r"\bcerrado\b", limpio):
            raise ConsultaRechazada("La tasa de desiertos se calcula solo sobre compras terminadas: agrega WHERE cerrado.")
        if not re.search(r"count\s*\(\s*\*\s*\)\s*(filter\s*\([^)]*\)\s*)?as\s+casos\b", limpio):
            raise ConsultaRechazada("Si calculas una tasa, agrega la columna count(*) AS casos.")
    if "monto_adjudicado_soles" in limpio and not re.search(r"\bvigente\b", limpio):
        raise ConsultaRechazada("El dinero adjudicado se cuenta solo en las vigentes: agrega WHERE vigente.")


def consultar(con, sql, segundos=SEGUNDOS):
    """Devuelve (columnas, filas, aviso). Si algo no esta permitido o falla, ConsultaRechazada explica que corregir."""
    import duckdb
    sql = sql.strip().rstrip(";")
    try:
        revisar_sql(con, sql)
        cursor = con.cursor()
        reloj = threading.Timer(segundos, cursor.interrupt)
        reloj.start()
        try:
            cursor.execute(sql)
            columnas, filas = [d[0] for d in cursor.description], cursor.fetchmany(FILAS + 1)
        finally:
            reloj.cancel()
    except duckdb.InterruptException:
        raise ConsultaRechazada(f"La consulta paso de {segundos} segundos.") from None
    except duckdb.Error as e:
        raise ConsultaRechazada(str(e)[:400]) from None
    aviso = f"Solo se muestran {FILAS} filas." if len(filas) > FILAS else ""
    filas = filas[:FILAS]
    if "casos" in columnas:
        i = columnas.index("casos")
        bastan = [f for f in filas if (f[i] or 0) >= MINIMO]
        if len(bastan) < len(filas):
            aviso += (f" Se quitaron {len(filas) - len(bastan)} filas con menos de {MINIMO} casos. "
                      f"Usa HAVING count(*) >= {MINIMO}.")
        filas = bastan
        aviso += " `casos` es el total de compras terminadas que se revisaron, no cuantas quedaron desiertas."
    return columnas, filas, aviso.strip()
