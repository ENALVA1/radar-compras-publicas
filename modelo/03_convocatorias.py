"""Arma una fila por convocatoria, sus historiales y la lista reservada para el examen final.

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
RESERVA = CARPETA / "examen_reservado.csv"


def reservar(con):
    """Guarda las convocatorias abiertas en la foto del 4 de octubre. No se toca despues: el hash lo demuestra."""
    filas = con.execute("""SELECT id, id_entidad, nomenclatura, dia FROM convocatoria
                           WHERE estado = 'abierta' AND dia >= DATE '2025-07-01' ORDER BY dia, id""").fetchall()
    nueva = RESERVA.with_suffix(".nueva")
    with open(nueva, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([("id", "id_entidad", "nomenclatura", "dia"), *filas])
    if RESERVA.exists() and RESERVA.read_bytes() != nueva.read_bytes():
        nueva.unlink()
        raise SystemExit("La lista reservada cambiaria. Revisa por que antes de reemplazarla a mano.")
    nueva.replace(RESERVA)
    return len(filas), hashlib.sha256(RESERVA.read_bytes()).hexdigest()


def main():
    with duckdb.connect(str(CARPETA / "base.duckdb"), config=c.LIMITES) as con:
        con.execute(CONVOCATORIAS)
        con.execute(HISTORIALES)
        n = con.execute("SELECT count(*) FROM variables").fetchall()[0][0]
        print(f"{n:,} convocatorias desde 2025. Examen reservado: {reservar(con)}")


if __name__ == "__main__":
    main()
