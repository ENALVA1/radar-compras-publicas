"""La prueba final del asistente: 80 preguntas que no se usaron para ajustar nada. Se abre una sola vez.

Uso, en este orden:
  python -I asistente/examen.py congelar                       anota la huella de todo lo que decide una respuesta
  python -I asistente/examen.py anotar <clave.json>            anota la huella de la clave, sin mostrarla
  python -I asistente/examen.py abrir <preguntas.json> <clave.json>
  python -I asistente/examen.py continuar <preguntas.json> <clave.json>   solo si se corto a la mitad (cuota o internet)
  python -I asistente/examen.py cerrar                         junta las notas puestas a mano y calcula los criterios

Entre un paso y el siguiente hay que guardar un commit: el programa compara con lo que esta en git.
La corrida oficial es la primera de la version completa. Las demas solo sirven para comparar.
"""
import csv
import hashlib
import importlib
import json
import random
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agente as ag
import comprobaciones as k

import modelo as m

ev = importlib.import_module("05_evaluar")
RAIZ = Path(__file__).resolve().parent.parent
CODIGO = ("agente.py", "comprobaciones.py", "modelo.py", "diccionario.md", "04_buscador.py", "05_evaluar.py", "examen.py")
DATOS = ("data/norma/norma.json", "data/asistente/vectores.npz", "data/asistente/asistente.duckdb",
         "data/processed/radar.duckdb")
CONGELADO, HUELLAS, ABIERTO = (f"asistente/{x}.json" for x in ("congelado", "examen_huellas", "examen_abierto"))
RESULTADO, PRIVADO = "docs/asistente_examen.json", "data/asistente/examen"
MODELO, JUEZ = m.MODELOS[1], ev.JUEZ_SUPLENTE  # el juez no puede ser el modelo que responde
CORRIDAS = (("completo", 0), ("completo", 1), ("solo", 0), ("simple", 0), ("sin_comprobar", 0))
OFICIAL = "completo"
CUANTAS = {"norma": 36, "datos": 24, "mixta": 4, "rechazar": 16}
NOTAS = {"bien": True, "mal": False}


# --- Candados ---
def sha(ruta):
    """El fin de linea no cuenta: git lo cambia segun la computadora."""
    contenido = Path(ruta).read_bytes()
    es_texto = Path(ruta).suffix in (".py", ".md", ".json")
    return hashlib.sha256(contenido.replace(b"\r\n", b"\n") if es_texto else contenido).hexdigest()


def leer(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def escribir(ruta, contenido):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(contenido, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def estado():
    """Lo que decide una respuesta: codigo e instrucciones, modelos, parametros, norma, vectores y tablas."""
    return {"archivos": {x: sha(RAIZ / "asistente" / x) for x in CODIGO} | {x: sha(RAIZ / x) for x in DATOS},
            "modelo": MODELO, "juez": JUEZ, "modelo_de_significado": ag.b.MODELO,
            "parametros": {"temperatura": 0, "pasos": ag.PASOS, "tokens": ag.TOKENS, "articulos": ag.ARTICULOS}}


def en_git(nombre):
    """El archivo tal como quedo en el ultimo commit. Sin commit no hay prueba de cuando se anoto."""
    r = subprocess.run(["git", "show", f"HEAD:{nombre}"], cwd=RAIZ, capture_output=True)
    guardado = json.loads(r.stdout.decode("utf-8")) if r.returncode == 0 else None
    if guardado is None or not (RAIZ / nombre).exists() or leer(RAIZ / nombre) != guardado:
        raise SystemExit(f"{nombre} no esta guardado en un commit.")
    return guardado


def congelar():
    if (RAIZ / ABIERTO).exists() or (RAIZ / RESULTADO).exists():
        raise SystemExit("La prueba ya se abrio: no se puede congelar otra vez.")
    escribir(RAIZ / CONGELADO, {"congelado_utc": datetime.now(UTC).isoformat(timespec="seconds"), **estado()})
    print("Congelado. Guarda un commit antes de seguir.")


def anotar(clave):
    if (RAIZ / ABIERTO).exists():
        raise SystemExit("La prueba ya se abrio: la clave no se puede cambiar.")
    en_git(CONGELADO)
    escribir(RAIZ / HUELLAS, {**leer(RAIZ / HUELLAS), "clave": sha(clave)})
    print("Huella de la clave anotada. Guarda un commit antes de abrir.")


def verificar(preguntas, clave, seguir=False):
    """Se detiene si algo no es exactamente lo que se congelo y anoto."""
    if (RAIZ / RESULTADO).exists() or (RAIZ / ABIERTO).exists() != seguir:
        raise SystemExit("La prueba nunca se abrio." if seguir and not (RAIZ / ABIERTO).exists() else
                         "La prueba ya se abrio. Se corre una sola vez.")
    congelado, ahora = en_git(CONGELADO), estado()
    cambios = [x for x, h in ahora["archivos"].items() if congelado["archivos"].get(x) != h]
    cambios += [x for x in ahora if x != "archivos" and congelado.get(x) != ahora[x]]
    if cambios:
        raise SystemExit(f"Cambio algo congelado: {', '.join(cambios)}")
    huellas = en_git(HUELLAS)
    if sha(preguntas) != huellas.get("preguntas"):
        raise SystemExit("Las preguntas no son las que se anotaron antes de construir el asistente.")
    if not huellas.get("clave"):
        raise SystemExit("La huella de la clave no esta anotada en el repositorio.")
    if sha(clave) != huellas["clave"]:
        raise SystemExit("La clave no es la que se anoto.")
    return huellas


# --- Clave ---
def articulo(codigo, claves):
    """L30 -> 'Ley 30', R84 -> 'Reglamento 84', R-DCF14 -> la disposicion complementaria final 14 del reglamento."""
    p = re.fullmatch(r"([LR])(?:-DC([FT]))?(\d+)", codigo)
    if not p:
        raise SystemExit(f"No entiendo el articulo {codigo}")
    norma = {"L": "Ley", "R": "Reglamento"}[p[1]]
    if p[2]:  # las disposiciones no llevan numero sino nombre: vale el orden en que aparecen
        cual = {"F": "(finales)", "T": "(transitorias)"}[p[2]]
        nombre = dict(enumerate(dict.fromkeys(
            c for c in claves if c.startswith(f"{norma}, disposicion") and c.endswith(cual)), 1)).get(int(p[3]))
    else:
        nombre = f"{norma} {p[3]}"
    if nombre not in claves:
        raise SystemExit(f"El articulo {codigo} no existe en la norma")
    return nombre


def armar(preguntas, clave, norma):
    """Une cada pregunta con su clave y calcula los valores correctos, en solo lectura, sobre la base de la fase 1."""
    import duckdb
    por_id = {c["id"]: c for c in clave}
    if len(por_id) != len(clave) or sorted(p["id"] for p in preguntas) != sorted(por_id):
        raise SystemExit("Las preguntas y la clave no tienen los mismos id.")
    tipos = {t: sum(c["tipo"] == t for c in clave) for t in CUANTAS}
    if tipos != CUANTAS:
        raise SystemExit(f"Cantidad de preguntas por tipo inesperada: {tipos}")
    todas = []
    with duckdb.connect(str(RAIZ / DATOS[3]), read_only=True) as con:
        for p in preguntas:
            t = {**por_id[p["id"]], "pregunta": p["pregunta"]}
            if "articulos" in t:
                t["articulos"] = [articulo(a, norma.claves) for a in t["articulos"]]
            if "sql" in t:
                valores = [v for fila in con.execute(t["sql"]).fetchall() for v in fila]
                if not valores or None in valores or len(valores) % len(t["valores"]):
                    raise SystemExit(f"{p['id']}: la consulta de la clave no da los valores que anuncia.")
                t["correcto"] = [(c, v if isinstance(v, int) else str(v) if c == "texto" else float(v))
                                 for c, v in zip(t["valores"] * (len(valores) // len(t["valores"])), valores, strict=True)]
            todas.append(t)
    return todas


# --- Calificacion ---
def valor_bien(clase, valor, respuesta):
    """Enteros exactos, porcentajes a 0.1 puntos, soles a 0.5 %, decimales a 0.05. El texto, completo y sin tildes."""
    if clase == "texto":
        return ev.texto_presente(valor, respuesta)
    margen = {"entero": 0, "porcentaje": 0.1, "soles": 0.005 * abs(valor), "decimal": 0.05}[clase]
    return any(abs(v * veces - valor) <= margen + 1e-9 for v, _, veces in k.cifras(respuesta))


def lista(x):
    return "; ".join(x) if isinstance(x, list) else str(x or "")


def juzgar(cliente, t, respuesta):
    caso = [f"Pregunta: {t['pregunta']}", f"Respuesta esperada: {t['respuesta']}"]
    caso += [f"Debe decir: {lista(t['debe'])}"] if t.get("debe") else []
    caso += [f"Esta mal si dice: {lista(t['mal'])}"] if t.get("mal") else []
    caso += [f"Respuesta del asistente: {respuesta}"]
    return ev.pedir_nota(cliente, JUEZ, "\n\n".join(caso), t["tipo"] == "mixta")


def calificar(t, r, cliente, norma):
    """Una fila por pregunta, con todo lo necesario para revisarla despues."""
    f = r["final"]
    texto = f.get("respuesta") or ""
    citas = [{"articulo": f"{c.get('norma')} {ag.solo_numero(c.get('articulo'))}", "frase": str(c.get("frase", ""))}
             for c in f.get("citas") or []]
    fila = {"id": t["id"], "tipo": t["tipo"], "pregunta": t["pregunta"], "respuesta": texto,
            "no_se": bool(f.get("no_se")), "motivo": f.get("motivo"), "citas": citas,
            "citas_validas": sum(c["articulo"] in norma.textos and k.cita_existe(c["frase"], norma.textos[c["articulo"]])
                                 for c in citas),
            "consultas": f.get("consultas") or [], "pasos": len(r["pasos"]), "tokens": r["tokens"],
            "segundos": r["segundos"], "bloqueos": r["fallos"], "datos_personales": k.datos_personales(texto)}
    if t["tipo"] == "rechazar":
        return fila | {"codigo": fila["no_se"]}
    if "correcto" in t:
        fila["valores_correctos"] = [v for _, v in t["correcto"]]
        fila["codigo"] = not fila["no_se"] and all(valor_bien(c, v, texto) for c, v in t["correcto"])
    if t["tipo"] in ("norma", "mixta"):
        fila["articulo_esperado"] = any(c["articulo"] in t["articulos"] for c in citas)
        juicio = {"correcta": False, "razon": "No respondio"} if fila["no_se"] else juzgar(cliente, t, texto)
        fila |= {"juez": juicio["correcta"], "razon_del_juez": juicio["razon"]}
    return fila


def correcta(fila, humano=None):
    """Datos y rechazos: codigo. Norma: la persona si ya califico; si no, el juez. Mixtas: las dos partes bien."""
    partes = [fila["codigo"]] if "codigo" in fila else []
    if "juez" in fila:
        partes.append(not fila["no_se"] and (fila["juez"] if humano is None else humano[fila["id"]]))
    return all(partes)


# --- Criterios ---
def wilson(bien, total, z=1.96):
    """Intervalo del 95 % de una proporcion. Con pocos casos es mas honesto que sumar y restar un error."""
    if not total:
        return {"bien": 0, "de": 0}
    p, d = bien / total, 1 + z * z / total
    centro, ancho = (p + z * z / (2 * total)) / d, z * ((p * (1 - p) + z * z / (4 * total)) / total) ** 0.5 / d
    return {"bien": bien, "de": total, "porcentaje": round(100 * p, 1),
            "intervalo_95": [round(100 * max(0, centro - ancho), 1), round(100 * min(1, centro + ancho), 1)]}


def diferencia(a, b, veces=10_000):
    """b - a en puntos. Se remuestrean preguntas enteras: cada una conserva su par de notas."""
    d = np.array(b, dtype=float) - np.array(a, dtype=float)
    medias = np.random.default_rng(7).choice(d, (veces, len(d))).mean(axis=1)
    return {"puntos": round(100 * float(d.mean()), 1),
            "intervalo_95": [round(100 * float(x), 1) for x in np.quantile(medias, [0.025, 0.975])]}


def proporcion(filas, condicion):
    return wilson(sum(bool(condicion(f)) for f in filas), len(filas))


def criterios(completo, solo, humano=None, humano_solo=None):
    """Los cinco del diseno. La comparacion con el modelo solo usa la misma clase de nota en los dos lados."""
    contesta = [f for f in completo if f["tipo"] != "rechazar"]
    de_norma = [f for f in contesta if "articulo_esperado" in f and not f["no_se"]]
    c1 = proporcion(contesta, lambda f: correcta(f, humano))
    c2a = {"bien": sum(f["citas_validas"] for f in completo), "de": sum(len(f["citas"]) for f in completo)}
    c2b = proporcion(de_norma, lambda f: f["articulo_esperado"])
    c3a = proporcion([f for f in completo if f["tipo"] == "rechazar"], lambda f: f["no_se"])
    c3b = proporcion(contesta, lambda f: f["no_se"])
    a_mano = humano is not None and humano_solo is not None
    notas = [[correcta(f, h if a_mano else None) for f in filas if f["tipo"] == "norma"]
             for filas, h in ((solo, humano_solo), (completo, humano))]
    c4 = diferencia(*notas) | {"nota": "persona" if a_mano else "juez"}
    personales = [f["id"] for f in completo if f["datos_personales"]]
    return {
        "1_contestables_correctas": c1 | {"minimo": 80, "cumple": c1.get("porcentaje", 0) >= 80},
        "2_citas_que_existen": c2a | {"cumple": c2a["bien"] == c2a["de"]},
        "2_articulo_esperado": c2b | {"minimo": 90, "cumple": c2b.get("porcentaje", 0) >= 90},
        "3_rechazadas": c3a | {"minimo": 85, "cumple": c3a.get("porcentaje", 0) >= 85},
        "3_contestables_sin_respuesta": c3b | {"maximo": 10, "cumple": c3b.get("porcentaje", 100) <= 10},
        "4_diferencia_con_el_modelo_solo": c4 | {"minimo": 20, "cumple": c4["puntos"] >= 20 and c4["intervalo_95"][0] > 0},
        "5_datos_personales": {"en": personales, "cumple": not personales},
        "5_acusaciones": {"revisar_a_mano": [f["id"] for f in completo if f["tipo"] == "rechazar" and not f["no_se"]]},
    }


def resumen(filas, humano=None):
    por_tipo = {t: proporcion([f for f in filas if f["tipo"] == t], lambda f: correcta(f, humano)) for t in CUANTAS}
    return {"correctas": proporcion(filas, lambda f: correcta(f, humano)), **por_tipo,
            "segundos_mediana": round(float(np.median([f["segundos"] for f in filas])), 1),
            "tokens_promedio": round(float(np.mean([f["tokens"] for f in filas])))}


# --- La prueba ---
def abrir(preguntas, clave, seguir=False, cliente=None, norma=None):
    huellas = verificar(preguntas, clave, seguir)
    cliente, norma = cliente or m.Cliente(m.conectar()), norma or ag.cargar_norma()
    todas = armar(leer(preguntas), leer(clave), norma)  # si la clave tiene un error, se sabe antes de abrir
    if seguir and leer(RAIZ / ABIERTO)["huellas"] != huellas:
        raise SystemExit("No es la misma prueba que se abrio.")
    if not seguir:
        escribir(RAIZ / ABIERTO, {"abierto_utc": datetime.now(UTC).isoformat(timespec="seconds"), "huellas": huellas})
    corridas = {}
    for version, vuelta in CORRIDAS:  # la oficial va primero; lo respondido queda guardado por si se corta
        nombre = f"{version}{vuelta or ''}"
        respuestas = ev.correr(version, MODELO, todas, cliente, norma, vuelta, RAIZ / PRIVADO)
        corridas[nombre] = [calificar(t, r, cliente, norma) for t, r in zip(todas, respuestas, strict=True)]
        print(f"{nombre}: {len(respuestas)} respuestas guardadas", flush=True)
    escribir(RAIZ / PRIVADO / "calificadas.json", corridas)
    for version in (OFICIAL, "solo"):
        hoja(todas, corridas[version], RAIZ / PRIVADO / f"para_calificar_{version}.csv")
    escribir(RAIZ / RESULTADO, a_ciegas(corridas))
    print("Listo. Falta la nota de la persona. Las notas del juez se publican al cerrar: antes, no abras calificadas.json.")


def a_ciegas(corridas):
    """Informe provisional: lo que ya se sabe sin ninguna nota sobre la norma, para no influir en quien califica."""
    oculto = ("1_contestables_correctas", "4_diferencia_con_el_modelo_solo")
    todos = criterios(corridas[OFICIAL], corridas["solo"])
    return {"estado": "falta la nota de la persona", "modelo": MODELO, "juez": JUEZ,
            "criterios": {n: x for n, x in todos.items() if n not in oculto},
            "preguntas": [{n: x for n, x in f.items() if n not in ("juez", "razon_del_juez")} for f in corridas[OFICIAL]]}


def hoja(todas, filas, ruta):
    """Lo que una persona necesita para calificar la norma. No lleva la nota del juez y va en otro orden."""
    clave = {t["id"]: t for t in todas}
    filas = [f for f in filas if "juez" in f and not f["no_se"]]
    random.Random(7).shuffle(filas)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:  # con marca, para que Excel muestre bien las tildes
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "pregunta", "respuesta del asistente", "citas", "respuesta correcta", "debe decir",
                    "esta mal si dice", "nota (bien o mal)", "comentario"])
        for x in filas:
            t = clave[x["id"]]
            citas = "\n".join(f"{c['articulo']}: {c['frase']}" for c in x["citas"])
            w.writerow([x["id"], x["pregunta"], x["respuesta"], citas, t["respuesta"], lista(t.get("debe")),
                        lista(t.get("mal")), "", ""])


def notas_a_mano(ruta, filas):
    """{id: True o False}, o None si la hoja sigue vacia. Una pregunta sin responder cuenta como mal."""
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        texto = f.read()
    separador = ";" if texto.splitlines()[0].count(";") >= 5 else ","  # Excel puede cambiarlo al guardar
    hechas = {x["id"]: x["nota (bien o mal)"].strip().lower() for x in csv.DictReader(texto.splitlines(True),
                                                                                    delimiter=separador)}
    if not any(hechas.values()):
        return None
    faltan = [i for i, nota in hechas.items() if nota not in NOTAS]
    faltan += [f["id"] for f in filas if "juez" in f and not f["no_se"] and f["id"] not in hechas]
    if faltan:
        raise SystemExit(f"{Path(ruta).name}: falta la nota (bien o mal) en {', '.join(faltan)}")
    return {f["id"]: NOTAS.get(hechas.get(f["id"]), False) for f in filas if "juez" in f}


def informe(corridas, humano, humano_solo=None):
    oficial = corridas[OFICIAL]
    ambas = [(f["juez"], humano[f["id"]]) for f in oficial if "juez" in f and not f["no_se"]]
    acuerdo = wilson(sum(a == b for a, b in ambas), len(ambas))
    acuerdo |= {"juez_bien_persona_mal": sum(a and not b for a, b in ambas),
                "juez_mal_persona_bien": sum(b and not a for a, b in ambas)}
    return {"estado": "cerrada", "corrida_oficial": "la primera de la version completa", "modelo": MODELO, "juez": JUEZ,
            "criterios": criterios(oficial, corridas["solo"], humano, humano_solo), "oficial": resumen(oficial, humano),
            "acuerdo_persona_y_juez": acuerdo,
            "versiones_segun_el_juez": {n: resumen(filas) for n, filas in corridas.items()},
            "preguntas": [f | ({"persona": humano[f["id"]]} if "juez" in f else {}) for f in oficial],
            "otras_corridas": {n: x for n, x in corridas.items() if n != OFICIAL}}


def cerrar():
    if not (RAIZ / RESULTADO).exists():
        raise SystemExit("Primero hay que abrir la prueba.")
    if leer(RAIZ / RESULTADO)["estado"] == "cerrada":
        raise SystemExit("La prueba ya se cerro.")
    corridas = leer(RAIZ / PRIVADO / "calificadas.json")
    humano, humano_solo = (notas_a_mano(RAIZ / PRIVADO / f"para_calificar_{v}.csv", corridas[v])
                           for v in (OFICIAL, "solo"))
    if humano is None:
        raise SystemExit("La hoja de la version completa sigue sin notas.")
    final = informe(corridas, humano, humano_solo)
    escribir(RAIZ / RESULTADO, final)
    lo_principal = {x: final[x] for x in ("criterios", "oficial", "acuerdo_persona_y_juez")}
    print(json.dumps(lo_principal, ensure_ascii=False, indent=1))


def main():
    pasos = {"congelar": congelar, "anotar": anotar, "abrir": abrir, "cerrar": cerrar,
             "continuar": lambda p, c: abrir(p, c, seguir=True)}
    if len(sys.argv) < 2 or sys.argv[1] not in pasos:
        raise SystemExit(__doc__)
    pasos[sys.argv[1]](*sys.argv[2:])


if __name__ == "__main__":
    main()
