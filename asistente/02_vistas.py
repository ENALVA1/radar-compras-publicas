"""Crea la base que consulta el asistente: tres tablas sin nombres, RUC, codigos ni descripciones.

Uso:  python -I asistente/02_vistas.py
"""
import re
import sys
from pathlib import Path

import duckdb

AQUI = Path(__file__).resolve().parent
RADAR = AQUI.parent / "data" / "processed" / "radar.duckdb"
BASE = AQUI.parent / "data" / "asistente" / "asistente.duckdb"
COMUNES = {"tipo_compra", "procedimiento", "departamento", "provincia", "entidad"}
# Si alguien agrega una columna a vistas.sql, debe agregarla tambien aqui: asi no se cuela un dato personal.
PERMITIDAS = {
    "procesos": COMUNES | {"fecha_publicacion", "monto_convocado_soles", "participantes", "items", "items_desiertos",
                           "cerrado", "desierto"},
    "items": COMUNES | {"fecha_publicacion", "rubro", "estado", "monto_convocado_soles", "cerrado", "desierto"},
    "adjudicaciones": COMUNES | {"fecha_adjudicacion", "tipo_proveedor", "monto_adjudicado_soles", "vigente"},
}
# Un DNI tiene 8 digitos y un RUC 11. Otros largos no lo son: un medicamento del catalogo trae 10 (cantidad de bacterias).
DOCUMENTO = re.compile(r"(?<!\d)(?:\d{8}|(?:10|15|16|17|20)\d{9})(?!\d)|@")
IGUALES = {  # (en la base de la fase 1, en la del asistente)
    "procesos": ("SELECT count(*), count(*) FILTER (esta_cerrado AND tiene_desierto) FROM radar.oro.fct_proceso",
                 "SELECT count(*), count(*) FILTER (cerrado AND desierto) FROM procesos"),
    "items": ("SELECT count(*), count(*) FILTER (es_desierto) FROM radar.oro.fct_item",
              "SELECT count(*), count(*) FILTER (desierto AND cerrado) FROM items"),
    "adjudicaciones": ("SELECT count(*), sum(monto_adjudicado_pen::DECIMAL(18, 2)) FILTER (es_vigente) "
                       "FROM radar.oro.fct_adjudicacion",
                       "SELECT count(*), sum(monto_adjudicado_soles::DECIMAL(18, 2)) FILTER (vigente) FROM adjudicaciones"),
}


def crear(radar, base):
    base.parent.mkdir(parents=True, exist_ok=True)
    nueva = base.with_suffix(".nueva")
    nueva.unlink(missing_ok=True)
    with duckdb.connect(str(nueva)) as con:
        con.execute(f"ATTACH '{radar.as_posix()}' AS radar (READ_ONLY)")
        con.execute((AQUI / "vistas.sql").read_text(encoding="utf-8"))
        malos = controles(con)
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
    with duckdb.connect(str(BASE), read_only=True) as con:
        for tabla in PERMITIDAS:
            print(tabla, con.execute(f"SELECT count(*) FROM {tabla}").fetchone()[0])


if __name__ == "__main__":
    sys.exit(main())
