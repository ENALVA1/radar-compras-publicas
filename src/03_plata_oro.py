"""Construye plata y oro en DuckDB a partir de bronce.

El resultado es una base CANDIDATA: solo pasa a ser la oficial si aprueba los
controles de src/04_controles.py (patron "escribir, auditar, publicar").

Uso:  python -I src/03_plata_oro.py

Privacidad: el RUC de una persona natural contiene su DNI. Se reemplaza por
HMAC-SHA256 con una clave local. Un hash simple no bastaria: solo hay ~10^8 DNI
y se podrian probar todos; sin la clave, ese ataque no funciona. Es
SEUDONIMIZACION, no anonimizacion: quien tenga la clave puede rehacer el vinculo.
"""
import hashlib
import hmac
import re
import secrets
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb
import pyarrow as pa

import config as c


def clave():
    """Lee la clave o la crea la primera vez. Si se pierde, cambian los seudonimos."""
    if not c.CLAVE.exists():
        c.CLAVE.parent.mkdir(exist_ok=True)
        c.CLAVE.write_text(secrets.token_hex(32))
    return bytes.fromhex(c.CLAVE.read_text().strip())


def clasificar(id_original):
    """Devuelve (tipo, ruc_publicable). Solo RUC 20 se considera publicable."""
    codigo = id_original.removeprefix("PE-RUC-")
    if re.fullmatch(r"20\d{9}", codigo):
        return "empresa", codigo
    if re.fullmatch(r"\d{6,7}", codigo):
        return "consorcio", None         # codigo interno del SEACE, no es un RUC
    if re.fullmatch(r"1[057]\d{9}", codigo):
        return "persona_natural", None
    return "otro", None                  # codigos L..., 99... y mal formados: se protegen


def seudonimo(k, id_original):
    tipo, ruc = clasificar(id_original)
    if tipo == "empresa":
        return id_original, f"RUC-{ruc}", tipo, ruc
    if tipo == "consorcio":
        return id_original, "CON-" + id_original.removeprefix("PE-RUC-"), tipo, None
    h = hmac.new(k, id_original.encode(), hashlib.sha256).hexdigest()[:16]
    return id_original, ("PN-" if tipo == "persona_natural" else "OT-") + h, tipo, None


FUNCIONES = r"""
-- Todas las fechas vienen con -05:00 (Lima): se conserva la hora local.
CREATE TEMP MACRO hora_lima(t) AS left(t, 19)::TIMESTAMP;

CREATE TEMP MACRO palabras(t) AS list_distinct(list_filter(
    string_split_regex(upper(strip_accents(t)), '[^A-Z0-9]+'), lambda x: length(x) >= 3));

-- Textos que suelen nombrar a alguien que NO es proveedor (p. ej. el defendido en
-- un servicio de defensa legal). Se excluye "Senor de ..." (festividades, lugares).
CREATE TEMP MACRO contexto_personal(t) AS regexp_matches(
    regexp_replace(upper(strip_accents(t)), 'SENORA? +DE +', ' ', 'g'),
    '\b(DEFENSA +(LEGAL|JUDICIAL|PENAL|TECNICA)|PATROCINIO|SR|SRA|SRTA|SENOR|SENORA|CIUDADAN[OA])\b');

-- Retira un texto si contiene un RUC/DNI de persona o el nombre completo (en
-- cualquier orden) de una persona natural que participa en ese mismo proceso.
CREATE TEMP MACRO limpiar(o, t, nombres) AS CASE
    WHEN regexp_matches(t, '(^|[^0-9])1[057][0-9]{9}([^0-9]|$)')
      OR regexp_matches(t, '(?i)\bDNI\b[^0-9]{0,12}[0-9]{8}')
      OR contexto_personal(t)
      OR (nombres IS NOT NULL AND len(list_filter(nombres, lambda n: list_has_all(palabras(t), n))) > 0)
    THEN '[TEXTO RETIRADO: posible dato personal]' ELSE t END;

-- "<numero>-<codigo>" -> "<numero>-<seudonimo>"
CREATE TEMP MACRO id_seguro(x) AS split_part(x, '-', 1) || '-' ||
    coalesce((SELECT m.id_proveedor FROM mapa_id m
              WHERE m.id_original = 'PE-RUC-' || split_part(x, '-', 2)), 'DESCONOCIDO');

CREATE TEMP MACRO a_soles(monto, moneda, tasas) AS CASE
    WHEN moneda = 'PEN' THEN nullif(monto, 0)
    WHEN tasas->>'$[0].currency' = 'PEN' THEN nullif(monto, 0) * (tasas->>'$[0].rate')::DOUBLE END;
"""


RETIRADO = "[TEXTO RETIRADO: posible dato personal]"


def tokens(texto):
    sin_tildes = unicodedata.normalize("NFD", texto.upper()).encode("ascii", "ignore").decode()
    return [w for w in re.split(r"[^A-Z0-9]+", sin_tildes) if w]


def frases_de_personas(con):
    """Nombres completos (3 a 6 palabras) de las personas del anio, en orden
    'apellidos nombres' y 'nombres apellidos'."""
    frases = set()
    for (n,) in con.execute("""SELECT DISTINCT nombre FROM participante JOIN mapa_id ON id = id_original
                               WHERE tipo_proveedor = 'persona_natural'""").fetchall():
        w = tokens(n)
        if 3 <= len(w) <= 6:
            frases |= {" ".join(w), " ".join(w[2:] + w[:2])}
    return frases


def contiene_nombre(texto, frases):
    w = tokens(texto)
    return any(" ".join(w[i:i + k]) in frases for k in (3, 4, 5, 6) for i in range(len(w) - k + 1))


def retirar_nombres_globales(con):
    """Segunda barrera: retira el texto si nombra a CUALQUIER persona del anio,
    aunque participe en otro proceso."""
    frases = frases_de_personas(con)
    for tabla, col in (("procesos", "nomenclatura"), ("procesos", "descripcion"),
                       ("items", "descripcion"), ("proveedores", "nombre")):
        textos = con.execute(f"SELECT DISTINCT {col} FROM plata.{tabla} WHERE {col} IS NOT NULL").fetchall()
        malos = [t for (t,) in textos if contiene_nombre(t, frases)]
        if malos:
            con.execute(f"UPDATE plata.{tabla} SET {col} = ? WHERE list_contains(?, {col})", [RETIRADO, malos])
        n = con.execute(f"SELECT count(*) FROM plata.{tabla} WHERE {col} = ?", [RETIRADO]).fetchone()[0]
        print(f"textos retirados en {tabla}.{col}: {n} ({len(malos)} por busqueda global)")


def preparar(con):
    """Crea en la sesion lo comun a plata y a los archivos para la nube: procesos
    crudos sin repetir, mapa de seudonimos, macros de limpieza y nombres por proceso."""
    # Si un proceso llega por dos fuentes, queda la version actualizada mas reciente.
    con.execute(f"""
        CREATE TEMP TABLE crudo AS
        SELECT ocid, mes_origen, regla_mes, fuente, archivo_origen, documento::JSON AS d
        FROM read_parquet('{(c.BRONCE / "*.parquet").as_posix()}')
        WHERE left(mes_origen, 4) = '{c.ANIO}'
        QUALIFY row_number() OVER (PARTITION BY ocid ORDER BY d->>'date' DESC, fuente) = 1""")

    con.execute("""
        CREATE TEMP TABLE participante AS
        SELECT ocid, p->>'id' AS id, p->>'name' AS nombre
        FROM (SELECT ocid, unnest(json_extract(d, '$.parties[*]')) AS p FROM crudo)
        WHERE p->>'id' LIKE 'PE-RUC-%'""")
    ids = {f[0] for f in con.execute("SELECT DISTINCT id FROM participante").fetchall()}
    # Codigos que solo aparecen dentro de un id de adjudicacion o contrato
    ids |= {f[0] for f in con.execute("""
        SELECT DISTINCT 'PE-RUC-' || split_part(x, '-', 2) FROM (
            SELECT unnest(json_extract_string(d, '$.awards[*].id')) AS x FROM crudo UNION ALL
            SELECT unnest(json_extract_string(d, '$.contracts[*].awardID')) FROM crudo)
        WHERE split_part(x, '-', 2) <> ''""").fetchall()}
    k = clave()
    filas = [seudonimo(k, i) for i in sorted(ids)]
    # Esquema explicito: tambien funciona si ningun proceso tiene proveedores.
    campos = ("id_original", "id_proveedor", "tipo_proveedor", "ruc")
    tabla = pa.Table.from_pylist([dict(zip(campos, f, strict=True)) for f in filas],
                                 schema=pa.schema([(x, pa.string()) for x in campos]))
    con.register("mapa_arrow", tabla)
    con.execute("CREATE TEMP TABLE mapa_id AS SELECT * FROM mapa_arrow")
    if con.execute("SELECT count(*) - count(DISTINCT id_proveedor) FROM mapa_id").fetchone()[0]:
        raise SystemExit("Colision de seudonimos")
    con.execute(FUNCIONES)
    con.execute("""
        CREATE TEMP TABLE nombres_proceso AS
        SELECT ocid, list(palabras(nombre)) FILTER (len(palabras(nombre)) >= 2) AS nombres
        FROM participante JOIN mapa_id ON id = id_original
        WHERE tipo_proveedor IN ('persona_natural', 'otro') GROUP BY ocid""")


def main():
    nueva = c.CANDIDATA
    nueva.unlink(missing_ok=True)
    con = duckdb.connect(str(nueva), config=c.LIMITES)
    preparar(con)
    con.execute((c.SQL / "01_plata.sql").read_text(encoding="utf-8"))
    retirar_nombres_globales(con)
    con.execute((c.SQL / "02_oro.sql").read_text(encoding="utf-8"))
    for esq, tab in con.execute("""SELECT schema_name, table_name FROM duckdb_tables()
            WHERE schema_name IN ('plata', 'oro') ORDER BY 1 DESC, 2""").fetchall():
        print(f"{esq}.{tab:<24}{con.execute(f'SELECT count(*) FROM {esq}.{tab}').fetchone()[0]:>9,}")
    con.close()
    print("Base candidata lista. Falta aprobarla con src/04_controles.py")


if __name__ == "__main__":
    main()
