"""Crea la base que consulta el asistente: tres tablas sin nombres, RUC, codigos ni descripciones.

Uso:  python -I asistente/02_vistas.py
"""
import importlib
import re
import sys
from pathlib import Path

import duckdb

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "src"))
RADAR = AQUI.parent / "data" / "processed" / "radar.duckdb"
BASE = AQUI.parent / "data" / "asistente" / "asistente.duckdb"
COMUNES = {"tipo_compra", "procedimiento", "departamento", "provincia", "entidad"}
# Si alguien agrega una columna a vistas.sql, debe agregarla tambien aqui: asi no se cuela un dato personal.
PERMITIDAS = {
    "procesos": COMUNES | {"mes", "fecha_publicacion", "monto_convocado_soles", "monto_publicado", "participantes", "items",
                           "items_desiertos", "cerrado", "desierto", "numero_convocatoria", "registro_unico"},
    "items": COMUNES | {"mes", "fecha_publicacion", "grupo", "rubro", "estado", "monto_convocado_soles", "cerrado",
                        "desierto"},
    "adjudicaciones": COMUNES | {"fecha_adjudicacion", "tipo_proveedor", "monto_adjudicado_soles", "vigente"},
}
# Un DNI tiene 8 digitos y un RUC 11. Otros largos no lo son: un medicamento del catalogo trae 10.
DOCUMENTO = re.compile(r"(?<!\d)(?:\d{8}|(?:10|15|16|17|20)\d{9})(?!\d)|@")
IGUALES = {  # (en la base de la fase 1, en la del asistente)
    "procesos": ("SELECT count(*), count(*) FILTER (esta_cerrado AND tiene_desierto) FROM radar.oro.fct_proceso",
                 "SELECT count(*), count(*) FILTER (cerrado AND desierto) FROM procesos"),
    "items": ("SELECT count(*), count(*) FILTER (es_desierto) FROM radar.oro.fct_item",
              "SELECT count(*), count(*) FILTER (desierto) FROM items"),
    "adjudicaciones": ("SELECT count(*), sum(monto_adjudicado_pen::DECIMAL(18, 2)) FILTER (es_vigente) "
                       "FROM radar.oro.fct_adjudicacion",
                       "SELECT count(*), sum(monto_adjudicado_soles::DECIMAL(18, 2)) FILTER (vigente) FROM adjudicaciones"),
}

TASA = "round(100.0 * avg(desierto::INT), 1)"
CONSORCIOS = """round(100.0 * sum(monto_adjudicado_soles) FILTER (tipo_proveedor = 'consorcio')
                / sum(monto_adjudicado_soles), 1) FROM adjudicaciones WHERE vigente"""
# Lo que ya dicen el README, el tablero y sus documentos: el asistente no puede contradecirlos.
PUBLICADAS = [
    ("procesos", 57256, "count(*) FROM procesos"),
    ("items", 65455, "count(*) FROM items"),
    ("procesos cerrados", 47332, "count(*) FROM procesos WHERE cerrado"),
    ("procesos de marzo", 8265, "count(*) FROM procesos WHERE mes = '2026-03'"),
    ("procesos sin monto", 6618, "count(*) FROM procesos WHERE NOT monto_publicado"),
    ("adjudicaciones vigentes", 39317, "count(*) FROM adjudicaciones WHERE vigente"),
    ("% a consorcios", 56.0, CONSORCIOS),
    ("% a consorcios, obras", 87.1, CONSORCIOS + " AND tipo_compra = 'obras'"),
    ("% a consorcios, sin obras", 23.7, CONSORCIOS + " AND tipo_compra <> 'obras'"),
    ("% de desiertos", 16.1, f"{TASA} FROM procesos WHERE cerrado"),
    ("% de desiertos en Lambayeque", 24.4, f"{TASA} FROM procesos WHERE cerrado AND departamento = 'LAMBAYEQUE'"),
    ("% de desiertos en la primera convocatoria", 15.0,
     f"{TASA} FROM procesos WHERE cerrado AND registro_unico AND numero_convocatoria = 1"),
    ("% de desiertos en combustibles", 33.2, f"{TASA} FROM items WHERE cerrado AND grupo = 'Combustibles y lubricantes'"),
]


def crear(radar, base, publicadas=PUBLICADAS):
    base.parent.mkdir(parents=True, exist_ok=True)
    nueva = base.with_suffix(".nueva")
    nueva.unlink(missing_ok=True)
    with duckdb.connect(str(nueva)) as con:
        con.execute(f"ATTACH '{radar.as_posix()}' AS radar (READ_ONLY)")
        con.execute("CREATE TEMP TABLE grupos (codigo VARCHAR, grupo VARCHAR)")
        grupos = importlib.import_module("07_exportar_tablero").GRUPOS  # las mismas etiquetas del tablero
        con.executemany("INSERT INTO grupos VALUES (?, ?)", list(grupos.items()))
        con.execute((AQUI / "vistas.sql").read_text(encoding="utf-8"))
        malos = controles(con)
        for nombre, dicho, sql in publicadas if not malos else ():
            if (ahora := con.execute(f"SELECT {sql}").fetchone()[0]) != dicho:
                malos.append(f"{nombre}: publicado {dicho}, aqui {ahora}")
        con.execute("DETACH radar")
    if malos:
        nueva.unlink()
        raise SystemExit("No se creo la base:\n" + "\n".join(malos))
    nueva.replace(base)


def controles(con):
    malos, hay = [], {}
    for tabla, columna in con.execute("SELECT table_name, column_name FROM duckdb_columns() "
                                      "WHERE database_name = current_database() AND NOT internal").fetchall():
        hay.setdefault(tabla, set()).add(columna)
    if hay != PERMITIDAS:
        malos.append(f"Las tablas o columnas no son las permitidas: {hay}")
        return malos
    for tabla, (antes, ahora) in IGUALES.items():
        a, b = con.execute(antes).fetchone(), con.execute(ahora).fetchone()
        if a != b:
            malos.append(f"{tabla}: {a} en la fase 1 y {b} aqui")
    for tabla, columna in con.execute("SELECT table_name, column_name FROM duckdb_columns() WHERE data_type = 'VARCHAR' "
                                      "AND database_name = current_database() AND NOT internal").fetchall():
        valores = con.execute(f"SELECT DISTINCT {columna} FROM {tabla} WHERE {columna} IS NOT NULL").fetchall()
        if any(DOCUMENTO.search(v) for (v,) in valores):
            malos.append(f"{tabla}.{columna}: hay algo parecido a un DNI, un RUC o un correo")
    return malos


def main():
    crear(RADAR, BASE)
    print(f"Coinciden {len(PUBLICADAS)} cifras ya publicadas")
    with duckdb.connect(str(BASE), read_only=True) as con:
        for tabla in PERMITIDAS:
            print(tabla, con.execute(f"SELECT count(*) FROM {tabla}").fetchone()[0])


if __name__ == "__main__":
    sys.exit(main())
