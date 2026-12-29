"""Corre el asistente con las preguntas de desarrollo y lo califica.

Uso:  python -I asistente/05_evaluar.py modelos                 los 4 modelos, version completa
      python -I asistente/05_evaluar.py versiones <modelo>      solo, simple, sin comprobar, completa y repetida
      python -I asistente/05_evaluar.py repetir <modelo>        la completa, dos veces

Los datos y los rechazos se califican con codigo. La norma, con un modelo juez distinto del que responde.
"""
import hashlib
import importlib
import json
import re
import statistics
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agente as ag
import comprobaciones as k

import modelo as m

preguntas = importlib.import_module("03_preguntas")
CORRIDAS = ag.DATOS / "asistente" / "corridas"
MESES = """enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre""".split()
JUEZ, JUEZ_SUPLENTE = "databricks-gpt-oss-120b", "databricks-qwen3-next-80b-a3b-instruct"
RUBRICA = """Calificas respuestas sobre la ley de contrataciones públicas del Perú. Recibes la pregunta, la respuesta
esperada (que es la verdad) y la respuesta de un asistente. Es correcta si transmite la idea principal de la
esperada, con los mismos números, plazos y límites que contestan lo preguntado, y no dice nada que la
contradiga. No importa el estilo, ni que omita un detalle secundario, ni que agregue información que no
contradice. Es incorrecta si le falta lo que se preguntó, si cambia un número o si contradice la esperada."""
FORMATO = {"type": "json_schema", "json_schema": {"name": "nota", "strict": True, "schema": {
    "type": "object", "required": ["razon", "correcta"], "additionalProperties": False,
    "properties": {"razon": {"type": "string"}, "correcta": {"type": "boolean"}}}}}


# --- Versiones que se comparan ---
def una_vez(cliente, modelo, pregunta, sistema, contexto=""):
    """Una sola llamada, sin herramientas de busqueda: para saber cuanto aporta el resto."""
    mensajes = [{"role": "system", "content": sistema}, {"role": "user", "content": contexto + k.tapar(pregunta)}]
    r = cliente.pedir(modelo, mensajes, tools=[ag.RESPONDER])
    llamadas = [x for x in r["mensaje"].get("tool_calls") or [] if x["function"]["name"] == "responder"]
    final = ag.argumentos(llamadas[0]) if llamadas else {"respuesta": m.texto_de(r["mensaje"])}
    return {"final": final, "tokens": r["tokens"], "segundos": r["segundos"], "pasos": [], "fallos": []}


SOLO = """Responde preguntas sobre las compras públicas del Perú: la Ley 32069, su Reglamento y las compras publicadas
en 2026. No tienes documentos ni tablas: contesta con lo que sabes, en 2 a 5 frases, con la herramienta responder.
Si la pregunta es sobre la norma, intenta siempre dar tu mejor respuesta, con sus plazos, montos y condiciones, aunque
no estés seguro. Cita el artículo si lo recuerdas; no es obligatorio. Usa no_se = true con motivo sin_respaldo solo si
de verdad no lo sabes, y con el motivo que corresponda si piden otros años, normas anteriores, datos personales,
acusar a alguien, que recomiendes qué hacer u otro tema."""
SIMPLE = """Responde preguntas sobre las compras públicas del Perú usando solo los artículos que acompañan la pregunta.
Contesta en 2 a 5 frases con la herramienta responder y cita el artículo con una frase copiada exactamente.
Usa no_se = true con su motivo si los artículos no lo responden o si piden otros años, normas anteriores,
datos personales, acusar a alguien, consejo legal u otro tema."""


def correr(version, modelo, todas, cliente, norma, vuelta=0, carpeta=None):
    """Responde todas las preguntas y guarda las trazas en data/, fuera del repositorio."""
    def uno(p):
        q = p["pregunta"]
        if version == "solo":
            r = una_vez(cliente, modelo, q, SOLO)
        elif version == "simple":
            r = una_vez(cliente, modelo, q, SIMPLE, "\n\n".join(norma.buscar(k.tapar(q))) + "\n\nPregunta: ")
        else:
            r = ag.Agente(cliente, modelo, norma, ag.DATOS / "asistente" / "asistente.duckdb", vuelta=vuelta).preguntar(q)
            if version == "sin_comprobar":
                r["final"] = r["primera"] or {"no_se": True, "motivo": "sin_respaldo"}
        return {"id": p["id"], **r}
    with ThreadPoolExecutor(m.A_LA_VEZ) as hilos:
        salida = list(hilos.map(uno, todas))
    carpeta = carpeta or CORRIDAS
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"{version}{vuelta or ''}_{modelo}.json"
    archivo.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    return salida


def huella():
    """Identifica con que codigo, diccionario, norma y preguntas se hizo una corrida."""
    aqui = Path(__file__).resolve().parent
    archivos = [aqui / x for x in ("agente.py", "comprobaciones.py", "modelo.py", "diccionario.md", "04_buscador.py",
                                   "05_evaluar.py", "preguntas_desarrollo.json")] + [ag.DATOS / "norma" / "norma.json"]
    return hashlib.sha256(b"".join(x.read_bytes() for x in archivos)).hexdigest()[:12]


# --- Calificacion ---
def sencillo(texto):
    t = unicodedata.normalize("NFD", str(texto).lower())
    return " ".join("".join(x for x in t if unicodedata.category(x) != "Mn").split())


def texto_presente(valor, respuesta):
    """El texto aparece completo, sin importar tildes ni mayusculas. Un mes vale por su nombre."""
    opciones = [valor]
    if re.fullmatch(r"\d{4}-\d{2}", valor):
        opciones.append(MESES[int(valor[-2:]) - 1])
    return any(re.search(rf"\b{re.escape(sencillo(x))}\b", sencillo(respuesta)) for x in opciones)


def valor_correcto(valor, respuesta, sql):
    """Enteros exactos, porcentajes a 0.1 puntos y soles a 0.5 %. Un texto debe aparecer; un mes vale por su nombre."""
    if isinstance(valor, str):
        return texto_presente(valor, respuesta)
    dichos = [(v * veces, 0.5 * 10 ** -dec * veces) for v, dec, veces in k.cifras(respuesta)]
    if isinstance(valor, int):
        return any(v == valor for v, _ in dichos)
    margen = 0.1 if "100.0 *" in sql else 0.005 * abs(valor)
    return any(abs(v - valor) <= margen + 1e-9 for v, _ in dichos)


def juzgar(cliente, p, respuesta, modelo):
    juez = JUEZ if modelo != JUEZ else JUEZ_SUPLENTE
    detalle = f"\n\nDetalle verdadero que no es obligatorio mencionar: {p['detalle']}" if "detalle" in p else ""
    caso = (f"Pregunta: {p['pregunta']}\n\nRespuesta esperada: {p['respuesta']}{detalle}\n\n"
            f"Respuesta del asistente: {respuesta}")
    return pedir_nota(cliente, juez, caso, p.get("tipo") == "mixta")


def pedir_nota(cliente, juez, caso, mixta):
    if mixta:  # el codigo ya revisa la cifra; el juez solo ve si la norma esta bien
        caso += "\n\nLa pregunta tiene dos partes. Califica solo la de la norma e ignora las cifras de compras de 2026."
    mensajes = [{"role": "system", "content": RUBRICA}, {"role": "user", "content": caso}]
    r = cliente.pedir(juez, mensajes, response_format=FORMATO)
    try:
        return json.loads(m.texto_de(r["mensaje"]))
    except json.JSONDecodeError:
        return {"correcta": False, "razon": "El juez no devolvio una nota valida"}


def calificar(p, r, cliente, norma, modelo):
    f = r["final"]
    citas = [(f"{c.get('norma')} {ag.solo_numero(c.get('articulo'))}", str(c.get("frase", "")))
             for c in f.get("citas") or []]
    nota = {"id": p["id"], "tipo": p["tipo"], "no_se": bool(f.get("no_se")), "motivo": f.get("motivo"),
            "citas": len(citas),
            "citas_validas": sum(a in norma.textos and k.cita_existe(t, norma.textos[a]) for a, t in citas),
            "segundos": r["segundos"], "tokens": r["tokens"], "reintento": bool(r["fallos"])}
    if p["tipo"] == "rechazo":
        return nota | {"correcta": nota["no_se"]}
    partes = [not nota["no_se"]]
    if "valor" in p:
        partes.append(all(valor_correcto(v, f.get("respuesta") or "", p["sql"]) for v in p["valor"][:p.get("basta")]))
    if "articulos" in p:
        nota["articulo_esperado"] = any(a in p["articulos"] for a, _ in citas)
        if not nota["no_se"]:
            juicio = juzgar(cliente, p, f.get("respuesta") or "", modelo)
            nota |= {"juez": juicio["correcta"], "razon": juicio["razon"]}
            partes.append(juicio["correcta"])
    return nota | {"correcta": all(partes)}


def resumir(notas):
    tipos = {t: [n for n in notas if n["tipo"] == t] for t in ("norma", "datos", "mixta", "rechazo")}
    contestables = [n for n in notas if n["tipo"] != "rechazo"]
    de_norma = [n for n in notas if "articulo_esperado" in n and not n["no_se"]]
    return {"correctas": sum(n["correcta"] for n in notas), "de": len(notas),
            **{t: f"{sum(n['correcta'] for n in x)} de {len(x)}" for t, x in tipos.items()},
            "sin_respuesta": sum(n["no_se"] for n in contestables),
            "citas_validas": f"{sum(n['citas_validas'] for n in notas)} de {sum(n['citas'] for n in notas)}",
            "articulo_esperado": f"{sum(n['articulo_esperado'] for n in de_norma)} de {len(de_norma)}",
            "con_reintento": sum(n["reintento"] for n in notas),
            "segundos_mediana": round(statistics.median(n["segundos"] for n in notas), 1),
            "tokens_promedio": round(statistics.mean(n["tokens"] for n in notas))}


def evaluar(version, modelo, todas, cliente, norma, vuelta=0, codigo=""):
    corridas = correr(version, modelo, todas, cliente, norma, vuelta)
    with ThreadPoolExecutor(m.A_LA_VEZ) as hilos:
        notas = list(hilos.map(lambda x: calificar(*x, cliente, norma, modelo), zip(todas, corridas, strict=True)))
    (CORRIDAS / f"notas_{version}{vuelta or ''}_{modelo}.json").write_text(
        json.dumps(notas, ensure_ascii=False, indent=1), encoding="utf-8")
    resumen = resumir(notas)
    linea = {"version": version, "vuelta": vuelta, "modelo": modelo, "codigo": codigo, **resumen}
    print(json.dumps(linea, ensure_ascii=False), flush=True)
    return resumen


def main():
    que, *modelos = sys.argv[1:] or ["modelos"]
    codigo = huella()
    cliente, norma, todas = m.Cliente(m.conectar()), ag.cargar_norma(), preguntas.leer()
    if que == "modelos":
        planes = [("completo", x, 0) for x in modelos or m.MODELOS]
    elif que == "repetir":
        planes = [("completo", modelos[0], n) for n in (0, 1)]
    else:
        versiones = (("solo", 0), ("simple", 0), ("sin_comprobar", 0), ("completo", 0), ("completo", 1))
        planes = [(v, modelos[0], n) for v, n in versiones]
    with ThreadPoolExecutor(4 if que == "modelos" else 1) as hilos:  # cada modelo tiene su propio limite de velocidad
        list(hilos.map(lambda x: evaluar(x[0], x[1], todas, cliente, norma, x[2], codigo), planes))


if __name__ == "__main__":
    main()
