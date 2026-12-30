"""Encuentra los articulos de la norma que responden una pregunta. Compara tres formas de buscar.

palabras     BM25: puntua mas las palabras raras que comparten la pregunta y el texto.
significado  embeddings: cada texto es una lista de 1024 numeros (un vector); textos parecidos apuntan a lugares parecidos.
mezcla       RRF: suma 1 / (60 + puesto) de las dos listas anteriores.

Uso:  python -I asistente/04_buscador.py
A Databricks solo se envian la norma, que es publica, y nuestras preguntas de prueba. Las respuestas se guardan en data/.
"""
import hashlib
import importlib
import json
import math
import os
import re
import sys
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
RAIZ = Path(__file__).resolve().parent.parent
MODELO = "databricks-qwen3-embedding-0-6b"
CACHE = RAIZ / "data" / "asistente" / "vectores.npz"
RESULTADO = RAIZ / "docs" / "asistente_buscador.json"
LOTE = 8  # textos por pedido, de uno en uno: con 32 la version gratuita rechaza por ir muy rapido
LARGO = 1500  # letras por fragmento: un numeral largo se parte por parrafos
# Este modelo admite una instruccion antes de la pregunta. Se probaron tres; se usa la primera (docs/asistente_buscador.md).
INSTRUCCIONES = {
    "ninguna": "",
    "neutra": "Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery: ",
    "del_tema": "Instruct: Given a question, retrieve the articles of the Peruvian public procurement law "
                "that answer it\nQuery: ",
}
REFORMULAR = (
    "Eres experto en la Ley General de Contrataciones Públicas del Perú (Ley 32069) y su Reglamento. Reescribe la pregunta "
    "con los términos que usaría esa norma, en una sola frase de hasta 25 palabras. No la respondas. "
    "Devuelve solo la frase.")
VACIAS = set("""a al ante con como cual cuales cuando cuanta cuantas cuanto cuantos de del desde donde el ella en entre es
esta este ha hay la las le les lo los me mi mis no nos o para pero por porque que quien se si sin sobre son su sus te tu un
una uno y ya yo""".split())


def raices(texto):
    """Palabras en minuscula, sin tildes ni palabras vacias, cortadas a 6 letras: contrato y contratos quedan iguales."""
    plano = unicodedata.normalize("NFD", texto.lower())
    plano = "".join(x for x in plano if unicodedata.category(x) != "Mn")
    return [p.rstrip("s")[:6] for p in re.findall(r"[a-z0-9]+", plano) if p not in VACIAS]


def fragmentos(registros):
    """[(articulo, texto)]. Cada texto lleva el nombre de su articulo, para que se entienda solo."""
    salida = []
    for r in registros:
        clave = f"{r['norma']} {r['numero']}" if r["tipo"] == "articulo" else f"{r['norma']}, {r['tipo']} {r['numero']}"
        if r["tipo"] == "disposicion":
            clave += f" ({r['titulo'].split()[-1].lower()})"
        partes = [""]
        for parrafo in r["texto"].split("\n"):
            for i in range(0, len(parrafo), LARGO):
                trozo = parrafo[i:i + LARGO]
                if partes[-1] and len(partes[-1]) + len(trozo) > LARGO:
                    partes.append("")
                partes[-1] += trozo + "\n"
        salida += [(clave, f"{clave}. {r['nombre']}\n{p.strip()}") for p in partes if p.strip()]
    return salida


def ordenar(claves, puntos):
    """Articulos de mejor a peor. Un articulo vale lo que su mejor fragmento."""
    mejor = {}
    for clave, punto in zip(claves, puntos, strict=True):
        mejor[clave] = max(punto, mejor.get(clave, -math.inf))
    return sorted(mejor, key=mejor.get, reverse=True)


class Palabras:
    def __init__(self, textos, k=1.2, b=0.75):  # valores habituales, sin ajustar
        self.k, self.docs = k, [Counter(raices(t)) for t in textos]
        largos = [sum(d.values()) for d in self.docs]
        medio = sum(largos) / len(largos)
        self.norma = [k * (1 - b + b * n / medio) for n in largos]
        en_cuantos = Counter(p for d in self.docs for p in d)
        self.rareza = {p: math.log(1 + (len(textos) - n + 0.5) / (n + 0.5)) for p, n in en_cuantos.items()}

    def puntos(self, pregunta):
        buscadas = [p for p in set(raices(pregunta)) if p in self.rareza]
        return [sum(self.rareza[p] * d[p] * (self.k + 1) / (d[p] + n) for p in buscadas if p in d)
                for d, n in zip(self.docs, self.norma, strict=True)]


def mezclar(*listas):
    puntos = Counter()
    for lista in listas:
        for puesto, clave in enumerate(lista, 1):
            puntos[clave] += 1 / (60 + puesto)
    return [clave for clave, _ in puntos.most_common()]


def pedir_a_databricks():
    from databricks.sdk import WorkspaceClient  # aqui, para que las pruebas no lo necesiten
    w = WorkspaceClient(profile=os.environ.get("DATABRICKS_CONFIG_PROFILE", "radar"))

    def pedir(textos):
        r = w.api_client.do("POST", f"/serving-endpoints/{MODELO}/invocations", body={"input": textos})
        return [d["embedding"] for d in sorted(r["data"], key=lambda d: d["index"])]
    return pedir


def vectores(textos, pedir, cache=CACHE):
    """Un vector de largo 1 por texto. Solo pide los que no estan guardados."""
    claves = [hashlib.sha256(f"{MODELO}\n{t}".encode()).hexdigest() for t in textos]
    guardados = dict(np.load(cache)) if cache.exists() else {}
    faltan = list({c: t for c, t in zip(claves, textos, strict=True) if c not in guardados}.items())
    cache.parent.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(faltan), LOTE):
        lote = faltan[i:i + LOTE]
        for (clave, _), v in zip(lote, pedir([t for _, t in lote]), strict=True):
            guardados[clave] = np.array(v, dtype=np.float32) / np.linalg.norm(v)
        if i // LOTE % 20 == 19 or i + LOTE >= len(faltan):  # se guarda cada tanto: si se corta, no empieza de cero
            np.savez(cache, **guardados)
            print(f"  vectores: {min(i + LOTE, len(faltan))} de {len(faltan)}", file=sys.stderr)
    return np.stack([guardados[c] for c in claves])


def medir(puestos):
    """puestos: lugar del primer articulo correcto en cada pregunta (1 es el mejor). Cuenta articulos distintos."""
    return {**{f"entre_los_{n}_primeros": sum(p <= n for p in puestos) for n in (5, 10, 20)}, "preguntas": len(puestos),
            "mrr": round(sum(1 / p for p in puestos) / len(puestos), 3)}


def intervalo(a, b, veces=10_000):
    """Diferencia b - a en puntos porcentuales de acierto entre los 5 primeros, con su intervalo del 95 %."""
    d = np.array([(y <= 5) - (x <= 5) for x, y in zip(a, b, strict=True)], dtype=float)
    medias = np.random.default_rng(7).choice(d, (veces, len(d))).mean(axis=1)
    return [round(100 * float(x), 1) for x in (d.mean(), *np.quantile(medias, [0.025, 0.975]))]


def reformuladas(preguntas, buscar, lugares):
    """Cada modelo pasa las preguntas a terminos legales. Se mide buscar con esa version y con las dos juntas."""
    import modelo as m
    cliente, originales, salida = m.Cliente(m.conectar()), buscar([p["pregunta"] for p in preguntas]), {}

    def reescribir(modelo):
        pedidos = [[{"role": "system", "content": REFORMULAR}, {"role": "user", "content": p["pregunta"]}]
                   for p in preguntas]
        return [m.texto_de(cliente.pedir(modelo, x)["mensaje"]).strip() for x in pedidos]
    with ThreadPoolExecutor(len(m.MODELOS)) as hilos:
        frases = dict(zip(m.MODELOS, hilos.map(reescribir, m.MODELOS), strict=True))
    for modelo, textos in frases.items():
        listas = buscar(textos)
        ambas = [mezclar(a, b) for a, b in zip(originales, listas, strict=True)]
        salida[modelo] = {"reformulada": medir(lugares(listas)), "las_dos": medir(lugares(ambas))}
    return salida


def main():
    registros = json.loads((RAIZ / "data" / "norma" / "norma.json").read_text(encoding="utf-8"))
    preguntas = [p for p in importlib.import_module("03_preguntas").leer() if p["tipo"] == "norma"]
    claves, textos = zip(*fragmentos(registros), strict=True)
    pedir = pedir_a_databricks()
    matriz, palabras = vectores(textos, pedir), Palabras(textos)
    segundos = {"palabras": [], "significado": []}
    listas = {"palabras": []}
    for p in preguntas:
        t = time.perf_counter()
        listas["palabras"].append(ordenar(claves, palabras.puntos(p["pregunta"])))
        segundos["palabras"].append(time.perf_counter() - t)
    variantes = {n: [ordenar(claves, matriz @ v) for v in vectores([i + p["pregunta"] for p in preguntas], pedir)]
                 for n, i in INSTRUCCIONES.items()}
    listas["significado"] = variantes["ninguna"]
    listas["mezcla"] = [mezclar(a, b) for a, b in zip(listas["palabras"], listas["significado"], strict=True)]
    for p in preguntas[:10]:  # la demora real incluye el viaje a la nube, sin usar lo guardado
        t = time.perf_counter()
        v = np.array(pedir([p["pregunta"]])[0])
        ordenar(claves, matriz @ v)
        segundos["significado"].append(time.perf_counter() - t)

    def lugares(ls):
        return [min(lista.index(a) + 1 for a in p["articulos"]) for p, lista in zip(preguntas, ls, strict=True)]
    puestos = {n: lugares(ls) for n, ls in listas.items()}
    segundos = {n: round(float(np.median(s)), 3) for n, s in segundos.items()}
    segundos["mezcla"] = round(sum(segundos.values()), 3)
    informe = {
        "con_reformulacion": reformuladas(
            preguntas, lambda x: [ordenar(claves, matriz @ v) for v in vectores(x, pedir)], lugares),
        "modelo_de_significado": MODELO, "fragmentos": len(textos),
        "resultados": {n: medir(x) | {"segundos": segundos[n]} for n, x in puestos.items()},
        "diferencia_de_acierto_contra_palabras": {
            n: intervalo(puestos["palabras"], puestos[n]) for n in ("significado", "mezcla")},
        "significado_segun_la_instruccion": {n: medir(lugares(ls)) for n, ls in variantes.items()},
        "puesto_del_primer_articulo_correcto": {
            p["id"]: {n: x[i] for n, x in puestos.items()} for i, p in enumerate(preguntas)},
    }
    RESULTADO.write_text(json.dumps(informe, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    detalle = informe.pop("puesto_del_primer_articulo_correcto")
    print(json.dumps(informe, ensure_ascii=False, indent=1))
    for p in preguntas:
        print(p["id"], *detalle[p["id"]].values(), p["pregunta"], sep="\t")


if __name__ == "__main__":
    main()
