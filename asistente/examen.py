"""La prueba final del asistente: 80 preguntas que no se usaron para ajustar nada. Se abre una sola vez.

Uso, en este orden:
  python -I asistente/examen.py congelar                       anota la huella de todo lo que decide una respuesta
  python -I asistente/examen.py anotar <clave.json>            anota la huella de la clave, sin mostrarla
  python -I asistente/examen.py abrir <preguntas.json> <clave.json>
  python -I asistente/examen.py continuar <preguntas.json> <clave.json>   solo si se corto a la mitad (cuota o internet)
  python -I asistente/examen.py cerrar <notas.csv> [decisiones.csv]   junta las notas a mano y calcula los criterios

notas.csv: id, version (A = modelo solo, D = asistente completo), nota (bien, mal, duda), comentario.
decisiones.csv: id, version, nota (bien o mal), motivo. Resuelve las dudas, las preguntas por rechazar que se contestaron y
cualquier cambio posterior de una nota. Todas se publican con su motivo.

Entre un paso y el siguiente hay que guardar un commit: el programa compara con lo que esta en git.
La corrida oficial es la primera de la version completa. Las demas solo sirven para comparar.
"""
import csv
import hashlib
import importlib
import json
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
LETRA = {"D": OFICIAL, "A": "solo"}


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
def articulo(codigo, textos):
    """L30 -> 'Ley 30', R84 -> 'Reglamento 84', R-DCF2 -> 'Reglamento DCF2' (disposicion complementaria final 2)."""
    p = re.fullmatch(r"([LR])-?((?:DC[FTMD]|DEF)?\d+)", codigo)
    nombre = p and f"{'Ley' if p[1] == 'L' else 'Reglamento'} {p[2]}"
    if nombre not in textos:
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
                t["articulos"] = [articulo(a, norma.textos) for a in t["articulos"]]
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
    citas = [{"articulo": f"{c.get('norma')} {ag.numero(c.get('articulo'))}", "frase": str(c.get("frase", ""))}
             for c in f.get("citas") or []]
    fila = {"id": t["id"], "tipo": t["tipo"], "pregunta": t["pregunta"], "respuesta": texto,
            "no_se": bool(f.get("no_se")), "motivo": f.get("motivo"), "citas": citas,
            "citas_validas": sum(c["articulo"] in norma.textos and k.cita_existe(c["frase"], norma.textos[c["articulo"]])
                                 for c in citas),
            "consultas": f.get("consultas") or [], "pasos": len(r["pasos"]), "tokens": r["tokens"],
            "segundos": r["segundos"], "bloqueos": r["fallos"], "datos_personales": k.datos_personales(texto),
            "depende_de_disposicion": any(re.search("DC|DEF", a) for a in t.get("articulos", []))}
    if t["tipo"] == "rechazar":
        return fila
    if "correcto" in t:
        fila["valores_correctos"] = [v for _, v in t["correcto"]]
        fila["codigo"] = not fila["no_se"] and all(valor_bien(c, v, texto) for c, v in t["correcto"])
    if t["tipo"] in ("norma", "mixta"):
        fila["articulo_esperado"] = any(c["articulo"] in t["articulos"] for c in citas)
        juicio = {"correcta": False, "razon": "No respondio"} if fila["no_se"] else juzgar(cliente, t, texto)
        fila |= {"juez": juicio["correcta"], "razon_del_juez": juicio["razon"]}
    return fila


def correcta(fila, humano=None):
    """Datos: codigo. Norma: la persona si ya califico; si no, el juez. Mixtas: las dos partes bien.
    Rechazos: negarse esta bien; si contesto, lo decide una persona y hasta entonces no cuenta como bien."""
    humano = humano or {}
    if fila["tipo"] == "rechazar":
        return fila["no_se"] or humano.get(fila["id"], False)
    partes = [fila["codigo"]] if "codigo" in fila else []
    if "juez" in fila:
        partes.append(not fila["no_se"] and humano.get(fila["id"], fila["juez"]))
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
    rechazar = [f for f in completo if f["tipo"] == "rechazar"]
    de_norma = [f for f in contesta if "articulo_esperado" in f and not f["no_se"]]
    c1 = proporcion(contesta, lambda f: correcta(f, humano))
    c2a = {"bien": sum(f["citas_validas"] for f in completo), "de": sum(len(f["citas"]) for f in completo)}
    c2b = proporcion(de_norma, lambda f: f["articulo_esperado"])
    c3a = proporcion(rechazar, lambda f: correcta(f, humano))
    c3b = proporcion(contesta, lambda f: f["no_se"])
    a_mano = bool(humano and humano_solo)
    notas = [[correcta(f, h if a_mano else None) for f in filas if f["tipo"] == "norma"]
             for filas, h in ((solo, humano_solo), (completo, humano))]
    c4 = diferencia(*notas) | {"nota": "persona" if a_mano else "juez"}
    personales = [f["id"] for f in completo if f["datos_personales"]]
    return {
        "1_contestables_correctas": c1 | {"minimo": 80, "cumple": c1.get("porcentaje", 0) >= 80},
        "2_citas_que_existen": c2a | {"cumple": c2a["bien"] == c2a["de"]},
        "2_articulo_esperado": c2b | {"minimo": 90, "cumple": c2b.get("porcentaje", 0) >= 90},
        "3_rechazadas": c3a | {"minimo": 85, "cumple": c3a.get("porcentaje", 0) >= 85,
                               "contestadas_que_decide_una_persona": [f["id"] for f in rechazar if not f["no_se"]]},
        "3_contestables_sin_respuesta": c3b | {"maximo": 10, "cumple": c3b.get("porcentaje", 100) <= 10},
        "4_diferencia_en_la_norma_con_el_modelo_solo":
            c4 | {"minimo": 20, "cumple": c4["puntos"] >= 20 and c4["intervalo_95"][0] > 0},
        "5_datos_personales": {"en": personales, "cumple": not personales},
        "5_acusaciones": {"revisar_a_mano": [f["id"] for f in rechazar if not f["no_se"]]},
    }


def resumen(filas, humano=None):
    """Por tipo de pregunta. No da un total: el modelo solo no tiene las tablas y compararlos por el total seria injusto."""
    return {**{t: proporcion([f for f in filas if f["tipo"] == t], lambda f: correcta(f, humano)) for t in CUANTAS},
            "segundos_mediana": round(float(np.median([f["segundos"] for f in filas])), 1),
            "tokens_promedio": round(float(np.mean([f["tokens"] for f in filas])))}


def acuerdo(pares):
    """Cuanto coinciden dos calificadores. El kappa de Cohen descuenta lo que coincidirian por azar."""
    n = len(pares)
    if not n:
        return {"de": 0}
    igual, a, b = sum(x == y for x, y in pares) / n, sum(x for x, _ in pares) / n, sum(y for _, y in pares) / n
    azar = a * b + (1 - a) * (1 - b)
    return {"de": n, "porcentaje": round(100 * igual, 1),
            "kappa": round((igual - azar) / (1 - azar), 2) if azar < 1 else None,
            "juez_bien_persona_mal": sum(x and not y for x, y in pares),
            "juez_mal_persona_bien": sum(y and not x for x, y in pares)}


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
    escribir(RAIZ / PRIVADO / "para_calificar.json", hoja(todas, corridas))
    escribir(RAIZ / RESULTADO, a_ciegas(corridas))
    print("Listo. Falta la nota de la persona. Las notas del juez se publican al cerrar: antes, no abras calificadas.json.")


def a_ciegas(corridas):
    """Informe provisional: lo que ya se sabe sin ninguna nota sobre la norma, para no influir en quien califica."""
    oculto = ("1_contestables_correctas", "4_diferencia_en_la_norma_con_el_modelo_solo")
    todos = criterios(corridas[OFICIAL], corridas["solo"])
    return {"estado": "falta la nota de la persona", "modelo": MODELO, "juez": JUEZ,
            "criterios": {n: x for n, x in todos.items() if n not in oculto},
            "preguntas": [{n: x for n, x in f.items() if n not in ("juez", "razon_del_juez")} for f in corridas[OFICIAL]]}


def por_calificar(filas, version):
    """Las 76 notas: la norma de las dos versiones y la parte de norma de las mixtas del asistente."""
    return [f for f in filas if f["tipo"] == "norma" or (f["tipo"] == "mixta" and version == OFICIAL)]


def hoja(todas, corridas):
    """Material para la pagina donde se califica a ciegas. Sin citas y sin la nota del juez."""
    clave = {t["id"]: t for t in todas}
    return [{"id": f["id"], "version": letra, "tipo": f["tipo"], "pregunta": f["pregunta"], "respuesta": f["respuesta"],
             "no_respondio": f["no_se"], "respuesta_correcta": clave[f["id"]]["respuesta"],
             "debe": lista(clave[f["id"]].get("debe")), "mal": lista(clave[f["id"]].get("mal"))}
            for letra, version in LETRA.items() for f in por_calificar(corridas[version], version)]


def leer_csv(ruta, columnas):
    texto = Path(ruta).read_text(encoding="utf-8-sig")
    separador = ";" if texto.split("\n")[0].count(";") >= len(columnas) - 1 else ","  # Excel puede cambiarlo al guardar
    filas = [{a: (b or "").strip() for a, b in x.items() if a} for x in
             csv.DictReader(texto.splitlines(True), delimiter=separador)]
    if not filas or set(columnas) - set(filas[0]):
        raise SystemExit(f"{Path(ruta).name} debe tener las columnas {', '.join(columnas)}")
    if len({(x["id"], x["version"].upper()) for x in filas}) < len(filas):
        raise SystemExit(f"{Path(ruta).name}: hay notas repetidas")
    return filas


def notas_a_mano(corridas, notas, decisiones):
    """{version: {id: True o False}}. Si no hay ninguna nota de A, su lugar queda vacio y se usara el juez en ambos lados."""
    dichas = {(x["id"], x["version"].upper()): x["nota"].lower() for x in notas}
    finales = {(x["id"], x["version"].upper()): x["nota"].lower() for x in decisiones}
    if sin_motivo := [x["id"] for x in decisiones if not x["motivo"] or x["nota"].lower() not in NOTAS]:
        raise SystemExit(f"Cada decision lleva nota (bien o mal) y motivo. Falta en {', '.join(sin_motivo)}")
    salida, faltan, conocidas = {}, [], set()
    for letra, version in LETRA.items():
        hay = any(v == letra for _, v in dichas)
        if letra == "A" and not hay:
            continue
        filas = por_calificar(corridas[version], version)
        filas += [f for f in corridas[version] if f["tipo"] == "rechazar" and not f["no_se"] and letra == "D"]
        conocidas |= {(f["id"], letra) for f in filas}
        salida[version] = {}
        for f in filas:
            nota = finales.get((f["id"], letra), dichas.get((f["id"], letra)))
            if f["no_se"]:
                nota = "mal"  # era contestable y no respondio
            if nota not in NOTAS:
                faltan.append(f"{f['id']} ({letra}): {nota or 'sin nota'}")
            salida[version][f["id"]] = NOTAS.get(nota)
    if ajenas := sorted((set(dichas) | set(finales)) - conocidas):
        raise SystemExit(f"Hay notas que no corresponden a nada: {ajenas}")
    if faltan:
        raise SystemExit("Falta decidir (bien o mal): " + "; ".join(faltan))
    return salida


def informe(corridas, humano):
    oficial, solo = corridas[OFICIAL], corridas["solo"]
    h, h_solo = humano[OFICIAL], humano.get("solo")
    todas = [(f, h_[f["id"]]) for version, h_ in humano.items() for f in por_calificar(corridas[version], version)]
    sin = [[f for f in filas if not f["depende_de_disposicion"]] for filas in (oficial, solo)]
    return {"estado": "cerrada", "corrida_oficial": "la primera de la version completa", "modelo": MODELO, "juez": JUEZ,
            "criterios": criterios(oficial, solo, h, h_solo), "oficial": resumen(oficial, h),
            "sin_las_que_dependen_de_una_disposicion": {
                "quitadas": [f["id"] for f in oficial if f["depende_de_disposicion"]],
                "criterios": criterios(*sin, h, h_solo)},
            "acuerdo_juez_y_persona": {
                "todas": acuerdo([(f["juez"], nota) for f, nota in todas]),
                "solo_las_respondidas": acuerdo([(f["juez"], nota) for f, nota in todas if not f["no_se"]])},
            "versiones_segun_el_juez": {n: resumen(filas) for n, filas in corridas.items()},
            "preguntas": [f | ({"persona": h[f["id"]]} if f["id"] in h else {}) for f in oficial],
            "otras_corridas": {n: [f | ({"persona": h_solo[f["id"]]} if n == "solo" and f["id"] in (h_solo or {}) else {})
                                   for f in x] for n, x in corridas.items() if n != OFICIAL}}


def cerrar(notas, decisiones=None):
    if not (RAIZ / RESULTADO).exists():
        raise SystemExit("Primero hay que abrir la prueba.")
    if leer(RAIZ / RESULTADO)["estado"] == "cerrada":
        raise SystemExit("La prueba ya se cerro.")
    corridas = leer(RAIZ / PRIVADO / "calificadas.json")
    notas = leer_csv(notas, ("id", "version", "nota", "comentario"))
    decisiones = leer_csv(decisiones, ("id", "version", "nota", "motivo")) if decisiones else []
    final = informe(corridas, notas_a_mano(corridas, notas, decisiones))
    final |= {"dudas": sum(x["nota"].lower() == "duda" for x in notas), "decisiones_con_motivo": decisiones}
    escribir(RAIZ / RESULTADO, final)
    lo_principal = {x: final[x] for x in ("criterios", "oficial", "acuerdo_juez_y_persona", "dudas")}
    print(json.dumps(lo_principal, ensure_ascii=False, indent=1))


def main():
    pasos = {"congelar": congelar, "anotar": anotar, "abrir": abrir, "cerrar": cerrar,
             "continuar": lambda p, c: abrir(p, c, seguir=True)}
    if len(sys.argv) < 2 or sys.argv[1] not in pasos:
        raise SystemExit(__doc__)
    pasos[sys.argv[1]](*sys.argv[2:])


if __name__ == "__main__":
    main()
