"""Arma una fila por convocatoria, sus historiales y las listas reservadas para el examen final.

Uso:  python -I modelo/03_convocatorias.py   (despues de modelo/02_base.py)
"""
import csv
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import duckdb

import config as c

CARPETA = c.RAIZ / "data" / "modelo"
AQUI = Path(__file__).resolve().parent
CONVOCATORIAS = (AQUI / "convocatorias.sql").read_text(encoding="utf-8")
HISTORIALES = (AQUI / "historiales.sql").read_text(encoding="utf-8")
INICIO_EXAMEN = "2026-08-01"
# Ninguna lista guarda el estado ni el resultado: solo que convocatorias entran.
RESERVAS = {
    CARPETA / "examen_cohorte.csv": f"dia >= DATE '{INICIO_EXAMEN}'",                          # examen principal
    CARPETA / "examen_reservado.csv": "estado = 'abierta' AND dia >= DATE '2025-07-01'",       # abiertas el 4 de octubre
}


def reservar(con, ruta, filtro):
    """Guarda una lista del examen final. No se toca despues: el hash lo demuestra."""
    filas = con.execute(f"""SELECT id, id_entidad, nomenclatura, dia FROM convocatoria
                            WHERE {filtro} ORDER BY dia, id""").fetchall()
    nueva = ruta.with_suffix(".nueva")
    with open(nueva, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([("id", "id_entidad", "nomenclatura", "dia"), *filas])
    if ruta.exists() and ruta.read_bytes() != nueva.read_bytes():
        nueva.unlink()
        raise SystemExit(f"{ruta.name} cambiaria. Revisa por que antes de reemplazarla a mano.")
    nueva.replace(ruta)
    return len(filas), huella(ruta)


def huella(ruta):
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def main():
    with duckdb.connect(str(CARPETA / "base.duckdb"), config=c.LIMITES) as con:
        con.execute(CONVOCATORIAS)
        con.execute(HISTORIALES)
        n = con.execute("SELECT count(*) FROM variables").fetchall()[0][0]
        print(f"{n:,} convocatorias desde 2025.")
        for ruta, filtro in RESERVAS.items():
            print(ruta.name, *reservar(con, ruta, filtro))


if __name__ == "__main__":
    main()
