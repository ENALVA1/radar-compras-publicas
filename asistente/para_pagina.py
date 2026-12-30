"""Prepara la pagina donde Enalva califica a ciegas la prueba final, y convierte sus notas al formato que pide examen.py.

  python -I asistente/para_pagina.py preparar               despues de abrir la prueba
  python -I asistente/para_pagina.py notas <pagina.json>    antes de cerrarla; escribe notas.csv
  python -I asistente/para_pagina.py preparar-segunda       la misma pagina en otro orden: segunda.json
  python -I asistente/para_pagina.py notas-segunda <pagina.json>    lo mismo que notas, con la segunda lectura

pagina.json: [{"id": "...", "notas": ["bien", "duda"], "comentario": "..."}], con las notas en el orden en que se vieron.
Todo queda en data/asistente/examen, que git no guarda. orden_ciego.json dice de que version es cada respuesta: no se abre
hasta terminar de calificar.
"""
import csv
import hashlib
import json
import random
import re
import sys
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent / "data" / "asistente" / "examen"
SEMILLA = 20_261_229
SEMILLA_SEGUNDA = 20_261_230
AVISO_MIXTA = "Esta pregunta tiene dos partes. Califica solo la de la ley: la cifra ya la comprueba un programa."
NUMEROS = r"\d+(?:\.\d+)*(?:\s*(?:,|y|e|al)\s*\d+(?:\.\d+)*)*"
ARTICULO = re.compile(rf"(\bart(?:[íi]culos?|s?\.)|\bnumeral(?:es)?|\bdisposición complementaria \w+|"
                      rf"\((?:Ley(?!\s+32069)|Reglamento))(\s+){NUMEROS}", re.I)
NOTAS = ("bien", "mal", "duda")


def leer(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def escribir(ruta, contenido):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(contenido, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def leer_norma(ruta):
    """{id: textos oficiales}. Cada linea termina en |xxxx, el inicio de su huella, para notar una copia mala."""
    norma = {}
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        texto, control = linea.rsplit("|", 1)
        if hashlib.sha256(texto.encode()).hexdigest()[:4] != control:
            raise SystemExit(f"Un texto oficial no coincide con su control: {texto[:12]}")
        fila = json.loads(texto)
        norma[fila["id"]] = fila["norma"]
    return norma


def solo_la_ley(respuesta):
    """Quita las frases con {0}: ahi va la cifra, que comprueba el programa."""
    return " ".join(f for f in re.split(r"(?<=[.!?])\s+", respuesta) if "{" not in f)


def tapar_articulos(texto):
    """El modelo solo cita casi siempre el mismo articulo: verlo diria cual es. Se tapa igual en las dos versiones."""
    return ARTICULO.sub(r"\1\2[…]", texto).replace("**", "")


def armar(hoja, clave, norma):
    """La lista para la pagina y, aparte, el orden de las versiones."""
    dadas = {(x["id"], x["version"]): "" if x["no_respondio"] else tapar_articulos(x["respuesta"]) for x in hoja}
    azar, pagina, orden = random.Random(SEMILLA), [], {}
    for t in sorted((t for t in clave if t["tipo"] in ("norma", "mixta")), key=lambda t: t["id"]):
        versiones, mixta = ["D"], t["tipo"] == "mixta"
        if not mixta:
            versiones = ["D", "A"]
            azar.shuffle(versiones)
        orden[t["id"]] = versiones
        pagina.append({"id": t["id"], "pregunta": t["pregunta"],
                       "esperada": solo_la_ley(t["respuesta"]) if mixta else t["respuesta"],
                       "debe": t["debe"], "norma": norma[t["id"]], "nota": AVISO_MIXTA if mixta else "",
                       "respuestas": [dadas[t["id"], v] for v in versiones]})
    return pagina, orden


def a_filas(devueltas, pagina, orden):
    """Las filas de notas.csv. Se detiene si falta o sobra algo. Una respuesta vacia cuenta como mala: era contestable."""
    por_id = {x["id"]: x for x in devueltas}
    if len(por_id) != len(devueltas) or set(por_id) != set(orden):
        raise SystemExit(f"Faltan, sobran o se repiten preguntas: {sorted(set(por_id) ^ set(orden))}")
    filas = []
    for p in pagina:
        x = por_id[p["id"]]
        if len(x["notas"]) != len(orden[p["id"]]):
            raise SystemExit(f"{p['id']}: se esperaban {len(orden[p['id']])} notas")
        for version, texto, nota in zip(orden[p["id"]], p["respuestas"], x["notas"], strict=True):
            nota = str(nota or "").strip().lower() if texto else "mal"
            if nota not in NOTAS:
                raise SystemExit(f"{p['id']}: falta una nota, o no es bien, mal ni duda")
            filas.append({"id": p["id"], "version": version, "nota": nota, "comentario": x.get("comentario") or ""})
    return filas


def segunda(pagina):
    """La misma pagina en otro orden, para la segunda lectura. Sin las preguntas cuya unica respuesta esta vacia."""
    azar = random.Random(SEMILLA_SEGUNDA)
    salida, invertidas = [], []
    for p in azar.sample(pagina, len(pagina)):
        cambia = len(p["respuestas"]) == 2 and azar.random() < 0.5
        if cambia:
            invertidas.append(p["id"])
        if any(p["respuestas"]):
            salida.append({**p, "respuestas": p["respuestas"][::-1] if cambia else p["respuestas"]})
    return salida, sorted(invertidas)


def al_orden_primero(devueltas, pagina):
    """Las notas de la segunda lectura, en el orden de la primera. Lo que no se mostro estaba vacio y cuenta como malo."""
    mostradas, invertidas = segunda(pagina)
    ids = [x["id"] for x in devueltas]
    if sorted(ids) != sorted(p["id"] for p in mostradas):
        raise SystemExit(f"Faltan, sobran o se repiten preguntas: {sorted(set(ids) ^ {p['id'] for p in mostradas})}")
    salida = [{**x, "notas": x["notas"][::-1] if x["id"] in invertidas else x["notas"]} for x in devueltas]
    return salida + [{"id": p["id"], "notas": ["mal"] * len(p["respuestas"])} for p in pagina if p["id"] not in ids]


def preparar():
    pagina, orden = armar(leer(CARPETA / "para_calificar.json"), leer(CARPETA / "clave.json"),
                          leer_norma(CARPETA / "texto_oficial.txt"))
    escribir(CARPETA / "pagina" / "respuestas.json", pagina)
    escribir(CARPETA / "orden_ciego.json", orden)
    print(f"{len(pagina)} preguntas y {sum(map(len, orden.values()))} respuestas por calificar")


def preparar_segunda():
    salida, _ = segunda(leer(CARPETA / "pagina" / "respuestas.json"))
    escribir(CARPETA / "segunda.json", salida)
    print(f"{len(salida)} preguntas en segunda.json")


def notas(ruta, es_segunda=False):
    devueltas, pagina = leer(ruta), leer(CARPETA / "pagina" / "respuestas.json")
    if es_segunda:
        devueltas = al_orden_primero(devueltas, pagina)
    filas = a_filas(devueltas, pagina, leer(CARPETA / "orden_ciego.json"))
    with open(CARPETA / "notas.csv", "w", encoding="utf-8", newline="") as archivo:
        salida = csv.DictWriter(archivo, ("id", "version", "nota", "comentario"))
        salida.writeheader()
        salida.writerows(filas)
    print(f"{len(filas)} notas en notas.csv")


def main():
    if sys.argv[1:] == ["preparar"]:
        preparar()
    elif sys.argv[1:] == ["preparar-segunda"]:
        preparar_segunda()
    elif len(sys.argv) == 3 and sys.argv[1] in ("notas", "notas-segunda"):
        notas(sys.argv[2], sys.argv[1] == "notas-segunda")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
