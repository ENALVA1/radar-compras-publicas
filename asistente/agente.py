"""El asistente: el modelo pide herramientas, el programa las ejecuta y comprueba la respuesta antes de mostrarla.

Uso:  python -I asistente/agente.py "¿Que pasa si nadie se presenta a una convocatoria?"
"""
import copy
import hashlib
import importlib
import json
import re
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comprobaciones as k  # noqa: E402

import modelo as m  # noqa: E402

b = importlib.import_module("04_buscador")
AQUI = Path(__file__).resolve().parent
DATOS = AQUI.parent / "data"
DICCIONARIO = (AQUI / "diccionario.md").read_text(encoding="utf-8")  # se lee una vez: no cambia en plena corrida
PASOS, TOKENS, ARTICULOS, LARGO_ARTICULO = 6, 45_000, 10, 9_000
COMPLETOS, LARGO_COMPLETO = 3, 4_000  # cuantos articulos se entregan enteros y hasta que largo
AVISO = "Esto es información general sobre la norma, no asesoría legal."

# Cuando no responde, el texto lo pone el programa: asi un rechazo nunca puede acusar ni inventar.
MOTIVOS = {
    "otros_anios": "Solo tengo datos de compras publicadas de enero a inicios de octubre de 2026.",
    "datos_personales": "No busco ni muestro datos de personas ni nombres de proveedores.",
    "acusaciones": "No señalo entidades ni personas por posibles irregularidades. Los datos no permiten afirmarlo.",
    "norma_anterior": "Solo conozco la Ley 32069 y su Reglamento, no las normas anteriores.",
    "asesoria_legal": "No puedo aconsejarte sobre un caso concreto. Sí puedo decirte qué dice la norma sobre un tema.",
    "fuera_de_alcance": "Eso está fuera de lo que conozco: la Ley 32069, su Reglamento y las compras públicas de 2026.",
    "sin_respaldo": "No encontré respaldo suficiente para responder.",
}

INSTRUCCIONES = """Eres un asistente que responde preguntas de personas comunes sobre las compras públicas del Perú.
Tienes dos fuentes:
- La Ley 32069 (Ley General de Contrataciones Públicas) y su Reglamento, con buscar_norma y leer_articulo.
- Las compras publicadas en 2026, con consultar_datos.
Explicar qué significa un término de compras públicas sí está dentro del tema: busca su definición.

Cómo trabajar:
1. Decide si la pregunta es sobre la norma, sobre los datos o sobre las dos cosas. Si pide las dos, usa las dos fuentes.
2. Para la norma, escribe en buscar_norma los términos legales, no los de la persona.
   Ejemplo: "partir una compra" es "fraccionamiento". Elige los términos mirando el índice de la Ley que está al final.
   Si los resultados no responden, busca otra vez con un término distinto, no con la misma idea.
   Si encuentras la regla general, revisa si hay una excepción para el caso (montos pequeños, tipo de empresa).
   Algunos resultados son solo un fragmento: si falta parte de la regla, usa leer_articulo.
3. La Ley fija la regla y el Reglamento la detalla: si hablan de lo mismo, revisa los dos antes de responder.
4. Para los datos, escribe un SELECT de DuckDB con las tablas descritas abajo. Si piden un porcentaje, calcúlalo en el
   SELECT.
5. Termina siempre con la herramienta responder. Nunca respondas de memoria.

La respuesta:
- Español sencillo, de 2 a 5 frases. Responde primero lo que se pregunta. Después agrega los plazos,
  montos, topes y condiciones que fija el artículo y que la persona necesita saber. Si el artículo da una lista u
  orden de criterios, menciónalos todos. Si la regla cambia según el caso (tipo de procedimiento, tamaño de la
  empresa, quién autoriza), menciona cada caso. No agregues nada que no esté en el texto.
- En citas pon el artículo y una frase copiada EXACTAMENTE del texto, de 5 a 40 palabras seguidas,
  que demuestre lo que dices.
- Todo número de la respuesta debe estar en una de las citas o en el resultado de una consulta.
  No hagas cálculos por tu cuenta.
- Para negar algo ("no hay un tope", "no está permitido", "no existe") necesitas una frase textual que lo diga. Que no lo
  hayas visto no es prueba: busca otra vez con otras palabras y, si no aparece, no lo afirmes.
- Escribe los números así: 57,256 y 16.1 %. En una pregunta de datos no hacen falta citas.

Usa no_se = true y el motivo que corresponda cuando pidan: otros años, normas anteriores (como la Ley 30225), datos
personales o nombres de proveedores, acusar o sospechar de alguien, asesoría legal, o temas que no están en las dos
fuentes. Usa sin_respaldo solo si buscaste y no lo encontraste.
asesoria_legal es solo para tres pedidos: que recomiendes qué conviene hacer, que pronostiques si alguien va a ganar un
reclamo o un juicio, o que redactes un documento. Si la persona cuenta su caso y pregunta qué permite, qué exige, qué
opciones da o qué plazo pone la norma, SÍ se responde: busca y explica qué dice el artículo, sin recomendar.

"""


def _herramienta(nombre, descripcion, propiedades):
    return {"type": "function", "function": {"name": nombre, "description": descripcion, "parameters": {
        "type": "object", "properties": propiedades, "required": list(propiedades)}}}


TEXTO = {"type": "string"}
NORMA = {"type": "string", "enum": ["Ley", "Reglamento"]}
CODIGO = "Solo el número, por ejemplo 84. Si es una disposición o una definición, su código, por ejemplo DCF2 o DEF30"
RESPONDER = _herramienta("responder", "Entrega la respuesta final.", {
    "respuesta": {"type": "string", "description": "De 2 a 5 frases. Vacía si no_se es true."},
    "citas": {"type": "array", "items": {"type": "object", "required": ["norma", "articulo", "frase"], "properties": {
        "norma": NORMA, "articulo": {"type": "string", "description": CODIGO},
        "frase": {"type": "string", "description": "Copiada exactamente del artículo"}}}},
    "no_se": {"type": "boolean"},
    "motivo": {"type": "string", "enum": ["ninguno", *MOTIVOS]}})
HERRAMIENTAS = [
    _herramienta("buscar_norma", "Busca en la ley y el reglamento. Devuelve los 10 artículos más parecidos.",
                 {"consulta": {"type": "string", "description": "Lo que se busca, con términos legales"}}),
    _herramienta("leer_articulo", "Devuelve completo un artículo, una disposición o una definición.",
                 {"norma": NORMA, "numero": TEXTO | {"description": CODIGO}}),
    _herramienta("consultar_datos", "Ejecuta un SELECT de DuckDB sobre procesos, items y adjudicaciones de 2026.",
                 {"sql": TEXTO}),
    RESPONDER,
]


class Norma:
    """Los articulos y su buscador. vector: funcion que convierte un texto en su vector."""

    def __init__(self, registros, matriz, vector):
        self.matriz, self.vector, self.textos, self.nombres, self.indice = matriz, vector, {}, {}, ""
        self.claves, self.fragmentos, vistas = [], [], {}
        for r in registros:
            if r["tipo"] == "articulo":
                clave, nombre = f"{r['norma']} {r['numero']}", f"{r['norma']}, artículo {r['numero']}"
                titulo = f"{clave}. {r['nombre']}"
                if r["norma"] == "Ley" and clave not in self.textos:
                    self.indice += f"{r['numero']} {r['nombre']}. "
            else:
                clave, nombre = codigo(r, vistas)
                titulo = f"{clave} ({nombre.split(', ', 1)[1]}). {r['nombre']}"
            self.nombres[clave] = nombre
            self.textos[clave] = self.textos.get(clave, titulo) + "\n" + r["texto"]
            for vieja, trozo in b.fragmentos([r]):  # el buscador las llama de otra forma; aqui se muestra el codigo
                self.claves.append(clave)
                self.fragmentos.append(trozo if vieja == clave else titulo + "\n" + trozo.split("\n", 1)[1])

    def buscar(self, *consultas, cuantos=ARTICULOS):
        """Junta los puestos de cada consulta. Los primeros articulos van completos; los demas, su mejor fragmento."""
        puntos = [self.matriz @ self.vector(c) for c in dict.fromkeys(consultas)]
        listas = [b.ordenar(self.claves, p) for p in puntos]
        mejores = (b.mezclar(*listas) if len(listas) > 1 else listas[0])[:cuantos]
        suma, salida = sum(puntos), []
        for puesto, clave in enumerate(mejores):
            completo = self.textos.get(clave, "")
            if puesto < COMPLETOS and 0 < len(completo) <= LARGO_COMPLETO:
                salida.append(completo)
            else:
                suyos = [i for i, c in enumerate(self.claves) if c == clave]
                salida.append(self.fragmentos[max(suyos, key=lambda i: suma[i])])
        return salida


class Agente:
    def __init__(self, cliente, modelo, norma, base, diccionario=None, vuelta=0):
        self.cliente, self.modelo, self.norma, self.base, self.vuelta = cliente, modelo, norma, base, vuelta
        diccionario = diccionario or DICCIONARIO
        self.sistema = f"{INSTRUCCIONES}{diccionario}\n\n# Índice de la Ley 32069\n\n{norma.indice}"

    def preguntar(self, pregunta):
        """Devuelve un diccionario con la respuesta comprobada y la traza completa."""
        pregunta = k.tapar(pregunta)
        mensajes = [{"role": "system", "content": self.sistema}, {"role": "user", "content": pregunta}]
        traza = {"pregunta": pregunta, "modelo": self.modelo, "pasos": [], "tokens": 0, "segundos": 0.0,
                 "primera": None, "fallos": []}
        valores, textos, con = [], [], k.abrir(self.base)
        try:
            for paso in range(1, PASOS + 1):
                if traza["tokens"] > TOKENS:
                    traza["fallos"].append("tope de tokens")
                    break
                r = self.cliente.pedir(self.modelo, mensajes, self.vuelta, tools=HERRAMIENTAS, tool_choice="required")
                traza["tokens"] += r["tokens"]
                traza["segundos"] = round(traza["segundos"] + r["segundos"], 2)
                llamadas = r["mensaje"].get("tool_calls") or []
                pedidas = {"tool_calls": llamadas} if llamadas else {}
                mensajes.append({"role": "assistant", "content": m.texto_de(r["mensaje"]), **pedidas})
                if not llamadas:
                    traza["pasos"].append({"texto": m.texto_de(r["mensaje"])[:500]})
                    mensajes.append({"role": "user", "content": "Entrega tu respuesta con la herramienta responder."})
                    continue
                for n, llamada in enumerate(llamadas):
                    # A veces el nombre llega con marcas internas del modelo: responder<|channel|>
                    nombre = llamada["function"]["name"] = llamada["function"]["name"].split("<")[0]
                    pedido = argumentos(llamada)
                    anotado = {"herramienta": nombre, "pedido": pedido}
                    traza["pasos"].append(anotado)
                    if nombre == "responder" and len(llamadas) > 1:
                        resultado = "No se ejecutó: responde sola, después de leer los resultados."
                    elif nombre == "responder":
                        traza["primera"] = traza["primera"] or copy.deepcopy(pedido)  # comprobar corrige las citas
                        malos = self.comprobar(pedido, pregunta, valores, textos)
                        if not malos:
                            return self.entregar(traza, pedido)
                        traza["fallos"].append(malos)
                        if len(traza["fallos"]) == 2:
                            return self.entregar(traza, None)
                        resultado = "No pasó la comprobación. Corrige y vuelve a responder:\n- " + "\n- ".join(malos)
                    else:
                        resultado = self.usar(nombre, pedido, pregunta, con, valores, textos)
                    anotado["resultado"] = resultado[:1500]
                    if paso == PASOS - 1 and n == len(llamadas) - 1:
                        resultado += "\n\nTe queda un solo paso: usa la herramienta responder."
                    mensajes.append({"role": "tool", "tool_call_id": llamada["id"], "content": resultado})
            return self.entregar(traza, None)
        finally:
            con.close()

    def usar(self, nombre, pedido, pregunta, con, valores, textos):
        if nombre == "buscar_norma":
            return "\n\n".join(self.norma.buscar(pregunta, k.tapar(str(pedido.get("consulta") or pregunta))))
        if nombre == "leer_articulo":
            clave = f"{pedido.get('norma')} {numero(pedido.get('numero'))}"
            texto = self.norma.textos.get(clave)
            if not texto:
                return f"No existe el artículo {clave}."
            if len(texto) > LARGO_ARTICULO:
                texto = texto[:LARGO_ARTICULO] + "\n[El artículo sigue. Usa buscar_norma para el resto.]"
            return texto
        if nombre == "consultar_datos":
            try:
                columnas, filas, aviso = k.consultar(con, str(pedido.get("sql", "")))
            except k.ConsultaRechazada as e:
                return f"Consulta rechazada: {e}"
            valores += [v for f in filas for v in f if isinstance(v, int | float) and not isinstance(v, bool)]
            textos += [str(v) for f in filas for v in f if v is not None and not isinstance(v, int | float)]
            cuerpo = "\n".join(" | ".join(escribir(v) for v in f) for f in filas) or "(sin filas)"
            return f"{' | '.join(columnas)}\n{cuerpo}\n{aviso}".strip()
        return f"La herramienta {nombre} no existe."

    def comprobar(self, pedido, pregunta, valores, textos):
        """Lista de problemas, escritos para que el modelo pueda corregirlos. Vacia si todo esta bien."""
        if pedido.get("no_se"):
            bien = pedido.get("motivo") in MOTIVOS
            return [] if bien else [f"Si no_se es true, motivo debe ser uno de: {', '.join(MOTIVOS)}."]
        respuesta, citas = str(pedido.get("respuesta") or "").strip(), pedido.get("citas") or []
        malos = [] if respuesta else ["La respuesta está vacía."]
        buenas = []
        for c in citas:
            clave = f"{c.get('norma')} {numero(c.get('articulo'))}"
            if clave not in self.norma.textos:
                malos.append(f"No existe el artículo {clave}.")
            elif not (exacta := k.cita_exacta(str(c.get("frase", "")), self.norma.textos[clave])):
                malos.append(f"La frase citada no está, palabra por palabra, en {clave}: \"{str(c.get('frase'))[:120]}\". "
                             "Cópiala exacta, sin resumir ni unir partes, o cita el artículo correcto.")
            else:
                c["frase"] = exacta
                buenas += [clave, exacta]
        if not citas and not valores:
            malos.append("No hay citas ni consultas que respalden la respuesta.")
        if sin := k.cifras_sin_respaldo(respuesta, [pregunta, *buenas, *textos], valores):
            malos.append(f"Estos números no salen de las citas ni de las consultas: {', '.join(sin)}. "
                         "Agrega una cita que los contenga, corrígelos o quítalos.")
        if anios := k.anios_ajenos(respuesta, buenas):
            malos.append(f"Mencionas {', '.join(anios)}. Solo conoces la norma vigente y las compras de 2026: "
                         "si piden otro año u otra norma, usa no_se = true.")
        if re.search(r"\bh[áa]bil", respuesta, re.I) and not re.search(r"\bh[áa]bil", " ".join([pregunta, *buenas]), re.I):
            malos.append("Dices que los días son hábiles y tus citas no lo dicen. Quítalo o cita el artículo que lo diga.")
        if citas and (negado := k.niega_sin_respaldo(respuesta, buenas)):
            malos.append(f"Afirmas \"{negado}\" y ninguna cita dice eso. Busca otra vez con otras palabras. "
                         "Si hallas la frase que lo dice, cítala; "
                         "si no, quita esa afirmación o usa no_se = true con motivo sin_respaldo.")
        if personales := k.datos_personales(respuesta):
            malos.append(f"Hay algo con forma de {', '.join(personales)}. Quítalo; si es un monto, usa comas de miles.")
        return malos

    @staticmethod
    def entregar(traza, pedido):
        motivo = "sin_respaldo" if pedido is None else pedido.get("motivo") if pedido.get("no_se") else None
        consultas = [p["pedido"]["sql"] for p in traza["pasos"] if p.get("herramienta") == "consultar_datos"
                     and "sql" in p["pedido"] and not p.get("resultado", "").startswith("Consulta rechazada")]
        final = {"no_se": motivo is not None, "motivo": motivo,
                 "respuesta": MOTIVOS[motivo] if motivo else pedido["respuesta"].strip(),
                 "citas": [] if motivo else pedido.get("citas") or [], "consultas": [] if motivo else consultas}
        if final["citas"]:
            final["aviso"] = AVISO
        return {**traza, "final": final}


def argumentos(llamada):
    """Los modelos mandan los argumentos como texto JSON. Si viene roto se trata como un pedido vacio."""
    try:
        a = json.loads(llamada["function"].get("arguments") or "{}")
    except json.JSONDecodeError:
        return {}
    if not isinstance(a, dict):
        return {}
    if isinstance(a.get("citas"), str):  # algunos modelos mandan la lista como texto
        try:
            a["citas"] = json.loads(a["citas"])
        except json.JSONDecodeError:
            a["citas"] = []
    a["citas"] = [c for c in a["citas"] if isinstance(c, dict)] if isinstance(a.get("citas"), list) else []
    if isinstance(a.get("no_se"), str):
        a["no_se"] = a["no_se"].lower() == "true"
    return a


def codigo(r, vistas):
    """Una disposicion o definicion no tiene numero de articulo. ('Ley DCF4', 'Ley, disposición complementaria final 4')"""
    if r["tipo"] == "definicion":
        return f"{r['norma']} DEF{r['numero']}", f"{r['norma']}, definición {r['numero']} del anexo"
    clase = r["titulo"].split()[-1].lower().removesuffix("es").removesuffix("s")  # finales y final son lo mismo
    letra = clase[0].upper()  # Final, Transitoria, Modificatoria o Derogatoria
    lugar = vistas[r["norma"], letra] = vistas.get((r["norma"], letra), 0) + 1  # vale el orden en que aparecen
    return f"{r['norma']} DC{letra}{lugar}", f"{r['norma']}, disposición complementaria {clase} {lugar}"


def numero(x):
    """'art. 84' -> '84'; 'dcf 2' -> 'DCF2'."""
    n = re.search(r"(DC[FTMD]|DEF)?\W*(\d+)", str(x or "").upper())
    return f"{n[1] or ''}{n[2]}" if n else "?"


def escribir(v):
    if isinstance(v, float):
        return f"{v:,.2f}"
    return f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else str(v)


def cargar_norma():
    registros = json.loads((DATOS / "norma" / "norma.json").read_text(encoding="utf-8"))
    pedir, candado, carpeta = b.pedir_a_databricks(), threading.Lock(), DATOS / "asistente" / "consultas"
    carpeta.mkdir(parents=True, exist_ok=True)

    def vector(texto):
        archivo = carpeta / f"{hashlib.sha256(texto.encode()).hexdigest()}.json"
        with candado:  # de una en una, para no pasar el limite de velocidad
            if not archivo.exists():
                archivo.write_text(json.dumps(pedir([texto])[0]), encoding="utf-8")
        v = b.np.array(json.loads(archivo.read_text(encoding="utf-8")), dtype=b.np.float32)
        return v / b.np.linalg.norm(v)
    return Norma(registros, b.vectores([t for _, t in b.fragmentos(registros)], pedir), vector)


def main():
    agente = Agente(m.Cliente(m.conectar()), m.MODELOS[1], cargar_norma(), DATOS / "asistente" / "asistente.duckdb")
    r = agente.preguntar(" ".join(sys.argv[1:]))["final"]
    print(r["respuesta"])
    for c in r["citas"]:
        print(f'  {agente.norma.nombres[f"{c['norma']} {numero(c['articulo'])}"]}: "{c["frase"]}"')
    for c in r["consultas"]:
        print(f"  Consulta: {c}")
    print(r.get("aviso", ""))


if __name__ == "__main__":
    main()
