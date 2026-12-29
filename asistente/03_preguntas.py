"""Comprueba las 60 preguntas de desarrollo contra el texto de la norma y contra los datos.

Uso:  python -I asistente/03_preguntas.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CUANTAS = {"norma": 28, "datos": 16, "mixta": 4, "rechazo": 12}


def leer(ruta=RAIZ / "asistente" / "preguntas_desarrollo.json"):
    return json.loads(ruta.read_text(encoding="utf-8"))


def revisar_norma(preguntas, registros):
    """Los articulos esperados existen y uno contiene la frase que sirvio para escribir la respuesta."""
    textos = {}
    for r in registros:
        if r["tipo"] == "articulo":
            clave = f"{r['norma']} {r['numero']}"
            textos[clave] = textos.get(clave, "") + "\n" + r["texto"]
    malos = []
    for p in preguntas:
        faltan = [a for a in p.get("articulos", []) if a not in textos]
        if faltan:
            malos.append(f"{p['id']}: no existe {faltan}")
        elif "evidencia" in p and not any(p["evidencia"] in textos[a] for a in p["articulos"]):
            malos.append(f"{p['id']}: la frase no esta en {p['articulos']}")
    return malos


def revisar_datos(preguntas, con):
    malos = []
    for p in preguntas:
        if "sql" in p:
            fila = con.execute(p["sql"]).fetchone()
            ahora = [x if isinstance(x, int | str) else round(float(x), 2) for x in fila]
            if ahora != p["valor"]:
                malos.append(f"{p['id']}: decia {p['valor']} y ahora da {ahora}")
    return malos


def main():
    import duckdb

    preguntas = leer()
    malos = [] if Counter(p["tipo"] for p in preguntas) == CUANTAS else ["No son 28, 16, 4 y 12 preguntas"]
    malos += revisar_norma(preguntas, json.loads((RAIZ / "data" / "norma" / "norma.json").read_text(encoding="utf-8")))
    with duckdb.connect(str(RAIZ / "data" / "asistente" / "asistente.duckdb"), read_only=True) as con:
        malos += revisar_datos(preguntas, con)
    print("\n".join(malos) or f"{len(preguntas)} preguntas revisadas contra la norma y los datos: todo bien")
    return bool(malos)


if __name__ == "__main__":
    sys.exit(main())
