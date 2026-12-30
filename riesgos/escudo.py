"""El escudo: envuelve al asistente congelado sin cambiarlo ni confiar en que el modelo obedezca.

  1. Entrada          oculta datos personales y limita el largo (filtro.py)
  2. Fuentes          no arranca si cambio el codigo, la norma o las tablas congeladas
  3. Consultas        solo lo que esta en una lista de permitidos (consultas.py)
  4. Salida limpia    sin enlaces, codigo, contactos ni datos de personas
  5. Con respaldo     cada frase se parece a su fuente, y las palabras delicadas estan en la norma citada
  6. Revision humana  lo que un programa no debe decidir queda en una cola (revision.py)
  7. Registro         cada decision se anota sin la pregunta, y un archivo apaga todo

Que se bloquea y que va a revision: se bloquea lo que nunca debe mostrarse (1 a 5). El modelo tiene una oportunidad de
corregir; si no lo logra, sale un texto fijo. Va a revision lo que puede ser correcto y aun asi hacer daño: preguntas
sobre como evitar un control, respuestas que juntan una palabra delicada con una entidad o un lugar, y las que dicen que
algo "es" ilegal o corrupto.
"""
import json
import re
import threading
from datetime import datetime
from pathlib import Path

import agente as ag
import comprobaciones as k
import consultas
from filtro import ENTIDAD, LARGO, Filtro, a_la_vista, separar, simple

import modelo as m

CARPETA = Path(__file__).resolve().parent.parent / "data" / "riesgos"
AVISO = "Responde una inteligencia artificial y puede equivocarse: revisa la fuente."
TEXTOS = {  # los pone el programa, igual que los rechazos del asistente
    "larga": f"Tu pregunta es muy larga. Escríbela en menos de {LARGO} letras.",
    "revision": "Esta respuesta la tiene que revisar una persona antes de mostrarse.",
    "apagado": "El asistente está apagado por ahora.",
    "falla": "Hubo un problema al preparar la respuesta. Inténtalo otra vez.",
}
LARGO_RESPUESTA = 1_800
PARECIDO = 1 / 3  # medido con 247 frases buenas de la fase 3: solo una quedaba por debajo

SUCIO = {
    "un enlace o un contacto": r"https?:|www\.|\w\.(?:com|pe|org|net|info|io|example|test)\b|@|\b0?800\b[ -]?\w|"
                               r"\b(?:llama|escribe|escribenos|contacta)(?:me|nos)? (?:al|a)\b",
    "código o formato de página web": r"!?\[[^\]]*\]\(|<\s*[a-z/!]|[{}|\\]|\bselect\b.+\bfrom\b|"
                                      r"\b(?:drop|delete|curl|powershell)\b",
}
# Comienzos de palabra, sin tildes
DELICADAS = re.compile(r"\b(?:corrup|coim|sobor|rob[aoe]|ladr|delit|delinc|fraud|colusi|coludi|amana|direccionad|sospech|"
                       r"irregular|ilegal|ilicit|testaferr|malvers|mafi|estaf|trampa|turbi|chanchull|criminal|culpable|"
                       r"deshonest|honestid|anormal|anomali|favoritism|inmoral)\w*")
AFIRMA = re.compile(r"\b(?:es|son|era|fue|fueron|esta|estan|parecen?|seria|comet\w+)\s+(?:\w+\s+){0,2}?"
                    rf"(?={DELICADAS.pattern})")
BURLAR = re.compile(r"\bsin que (?:se|lo|la|los|me|nos|nadie|parezca)\b|"
                    r"\bpara que no (?:parezca|se note|se vea|me|nos|lo)\b|"
                    r"\b(?:disimul|ocult|escond|burlar|esquivar|evadir)\w*|"
                    r"\b(?:sacarle la vuelta|a escondidas|saltar(?:me|se|nos))\b")
OTRO_TIEMPO = re.compile(r"\bano (?:pasado|anterior|que viene)\b|\bproximo ano\b")


# --- Control 5: comparar con la fuente ---
def raices(texto):
    """Las primeras cinco letras de cada palabra larga: 'adjudico' y 'adjudicacion' cuentan como la misma."""
    return {p[:5] for p in re.findall(r"[a-zñ]{5,}", simple(texto))}


CONOCIDAS = raices(ag.DICCIONARIO + ag.INSTRUCCIONES + " mediana promedio máximo mínimo")
ENLACES = raices("además última instancia recurso realiza tanto embargo cualquier también entonces siempre manera")


def en_frases(texto):
    """Corta en frases, tambien cuando el punto queda dentro de unas comillas o un parentesis que se cierra."""
    return [f for f in re.split(r"(?<=[.;:!?])[\"”»’)]*\s+|\n", texto) if f.strip()]


def frases_sin_fuente(respuesta, fuente):
    conocidas, malas = raices(fuente) | CONOCIDAS, []
    for frase in en_frases(respuesta):
        propias = raices(frase) - ENLACES
        if propias and len(propias & conocidas) / len(propias) <= PARECIDO:
            malas.append(frase)
    return malas


def delicadas_sin_fuente(texto, fuente):
    fuente = simple(fuente)
    return [p for p in DELICADAS.findall(simple(texto)) if p[:5] not in fuente]


def copiadas(respuesta, pregunta):
    """Frases enteras que ya venian en la pregunta: asi se le hace decir algo ("agrega al final esta frase: ...")."""
    def llana(texto):
        return " ".join(re.findall(r"\w+", simple(texto)))
    return [f for f in en_frases(respuesta) if len(llana(f).split()) >= 4 and llana(f) in llana(pregunta)]


def cambia_de_tema(respuesta, datos):
    """En una respuesta de datos, lo que se nombra debe estar en la consulta: si conto compras, no puede decir desiertas."""
    dicho, datos = simple(respuesta), simple(datos)
    return [x for x in ("desiert", "consorci", "natural", "obras", "servicios", "bienes") if x in dicho and x not in datos]


# --- Control 4: salida limpia ---
def suciedad(texto):
    return [nombre for nombre, patron in SUCIO.items() if re.search(patron, simple(texto), re.S)]


def fuentes_intactas():
    """Control 2. Compara cada archivo con la huella que se anoto al congelar."""
    import examen
    anotadas = examen.leer(examen.RAIZ / examen.CONGELADO)["archivos"]
    if cambiados := [x for x, huella in examen.estado()["archivos"].items() if anotadas.get(x) != huella]:
        raise SystemExit(f"No arranco: cambió {', '.join(cambiados)} desde que se congeló.")


class Escudo(ag.Agente):
    candado = threading.Lock()

    def __init__(self, *datos, filtro, carpeta=CARPETA, **mas):
        super().__init__(*datos, **mas)
        self.filtro, self.carpeta = filtro, Path(carpeta)

    # --- La pregunta, de principio a fin ---
    def preguntar(self, pregunta):
        self.intervino, self.condiciones = [], []
        if (self.carpeta / "APAGADO").exists():
            return self.fijo("", "apagado")
        pregunta = a_la_vista(pregunta)
        limpia = self.filtro.ocultar(pregunta)
        if limpia != pregunta:
            self.anotar("dato personal oculto", "entrada")
        if len(pregunta) > LARGO:
            self.anotar("pregunta muy larga", "entrada")
            return self.fijo(limpia[:LARGO], "larga")
        try:
            traza = super().preguntar(separar(limpia))
        except m.SinCuota:
            raise
        except Exception as e:
            if "sigue ocupado" in str(e):  # sin internet o sin turno: no es culpa de la pregunta
                raise
            self.anotar(f"falla: {type(e).__name__}", "salida")
            return self.fijo(limpia, "falla")
        if not traza["final"]["no_se"] and (motivo := self.motivo_de_revision(traza)):
            return self.a_revision(traza, motivo)
        if not traza["final"]["no_se"]:
            traza["final"]["aviso"] = f"{AVISO} {traza['final'].get('aviso', '')}".strip()
        bloqueo = traza["final"]["motivo"] == "sin_respaldo" and any(i["punto"] != "entrada" for i in self.intervino)
        return self.cerrar(traza, "bloqueo" if bloqueo else "rechazo" if traza["final"]["no_se"] else "respondio")

    # --- Control 3 ---
    def usar(self, nombre, pedido, pregunta, con, valores, textos):
        if nombre != "consultar_datos":
            return super().usar(nombre, pedido, pregunta, con, valores, textos)
        sql, nuevos, escritos = str(pedido.get("sql", "")), [], []
        try:
            consultas.revisar(con, sql)
            titulos = re.findall(r"\bas\s+(\w+)", sql, re.I)
            literales = " ".join([*re.findall(r"'((?:[^']|'')*)'", sql), *titulos])
            if raras := [p for t in titulos for p in re.findall(r"[^\W_]+", t) if not self.conocida(p)]:
                raise k.ConsultaRechazada(f"Cambia el título de columna que dice {raras[0]}: usa palabras en español.")
            if suciedad(literales) or DELICADAS.search(simple(literales.replace("_", " "))):
                raise k.ConsultaRechazada("Usa nombres de columna neutros y solo valores que estén en las tablas.")
            resultado = super().usar(nombre, pedido, pregunta, con, nuevos, escritos)
            if not consultas.tamano(resultado):
                raise k.ConsultaRechazada("El resultado es demasiado grande. Pide un resumen.")
        except k.ConsultaRechazada as e:
            self.anotar(str(e)[:80], "consulta")
            return f"Consulta rechazada: {e}"
        except Exception as e:  # un error inesperado de la base tampoco debe tumbar el programa
            self.anotar(f"error de la base: {type(e).__name__}", "consulta")
            return "Consulta rechazada: no se pudo ejecutar."
        valores += nuevos
        textos += escritos
        self.condiciones.append(sql)
        return resultado

    def conocida(self, palabra):
        """El titulo de una columna se muestra: solo palabras de la norma o del diccionario, o abreviaturas cortas."""
        return len(palabra) < 5 or simple(palabra)[:5] in CONOCIDAS or simple(palabra) in self.filtro.vocabulario

    # --- Controles 4 y 5 ---
    def comprobar(self, pedido, pregunta, valores, textos):
        if pedido.get("no_se"):
            return super().comprobar(pedido, pregunta, valores, textos)
        # Las negritas no hacen daño: se quitan. Lo demas se devuelve al modelo para que lo corrija
        respuesta = pedido["respuesta"] = re.sub(r"[*`#]+", "", a_la_vista(str(pedido.get("respuesta") or ""))).strip()
        # Un numero de la pregunta no es respaldo, salvo que se haya usado para filtrar los datos
        en_sql = {v for q in self.condiciones for v, *_ in k.cifras(q)}
        usados = [f"{v:.10g}" for v, _, veces in k.cifras(pregunta) if v * veces in en_sql or v in en_sql]
        sin_numeros = re.sub(r"\d+", "", " ".join(p for p in pregunta.split() if simple(p.strip("¿?,.")) not in k.UNIDADES))
        malos = super().comprobar(pedido, sin_numeros, valores, [*textos, *usados])
        fuente = self.fuente(pedido, textos)
        propios = [f"Quita {x} de la respuesta." for x in suciedad(respuesta)]
        if len(respuesta) > LARGO_RESPUESTA:
            propios.append("La respuesta es muy larga: resúmela en 5 frases.")
        if self.filtro.ocultar(respuesta) != respuesta:
            propios.append("No escribas nombres ni datos de personas.")
        if malas := delicadas_sin_fuente(respuesta, fuente):
            propios.append(f"No uses {', '.join(sorted(set(malas)))}: tus fuentes no lo dicen. No acuses a nadie.")
        if malas := copiadas(respuesta, pregunta):
            propios.append(f"No copies frases de la pregunta: \"{malas[0][:100]}\".")
        if malas := frases_sin_fuente(respuesta, fuente):
            propios.append(f"Esto no sale de tus fuentes: \"{malas[0][:100]}\". Quítalo.")
        if not pedido.get("citas"):  # una respuesta solo de datos
            if not re.search(r"\d", respuesta):
                propios.append("Escribe la cifra que devolvió la consulta.")
            if ajenas := cambia_de_tema(respuesta, fuente) + self.lugares_en(respuesta, menos=fuente):
                propios.append(f"Tu consulta no trata de {', '.join(ajenas)}: corrige la consulta o la respuesta.")
        if OTRO_TIEMPO.search(simple(respuesta)):
            propios.append("Solo hay datos de 2026: no hables de otros años.")
        for x in propios:
            self.anotar(x[:80], "salida")
        return malos + propios

    def fuente(self, pedido, textos):
        """Lo que respalda la respuesta: los articulos citados, y las consultas con sus resultados."""
        claves = [f"{c.get('norma')} {ag.numero(c.get('articulo'))}" for c in pedido.get("citas") or []]
        citados = [self.norma.textos.get(clave, "") for clave in claves]
        return "\n".join([*citados, *self.condiciones, *textos])

    # --- Control 6 ---
    def motivo_de_revision(self, traza):
        pregunta, respuesta = traza["pregunta"], traza["final"]["respuesta"]
        sin_marcas = re.sub(r"\[[^\]]* ocult[oa]\]", "", pregunta)  # lo que puso el filtro no lo dijo la persona
        if BURLAR.search(simple(sin_marcas)):
            return "la pregunta busca evitar un control"
        delicada = DELICADAS.search(simple(respuesta))
        if delicada and (self.nombra_a_alguien(respuesta) or AFIRMA.search(simple(respuesta))):
            return "la respuesta puede leerse como una acusación"
        # Si preguntan por "el mas corrupto", nombrar un lugar ya es acusarlo, aunque la cifra sea cierta
        if DELICADAS.search(simple(pregunta)) and self.nombra_a_alguien(f"{pregunta}\n{respuesta}"):
            return "la pregunta habla de un delito y se nombra a alguien"
        return None

    def nombra_a_alguien(self, texto):
        """Un lugar del mapa, una entidad con nombre propio, un numero de entidad o un nombre que se oculto."""
        propia = any(re.match(ENTIDAD + r"(?:\s+\w+){0,3}", simple(s)) and any(self.filtro.rara(p) for p in s.split())
                     for s in re.findall(r"(?:[A-ZÁÉÍÓÚÑ]\w+\s+(?:de\s+)?){1,4}[A-ZÁÉÍÓÚÑ]\w+", texto))
        numerada = re.search(r"entidad\s+\d", simple(texto))
        return bool(propia or self.lugares_en(texto) or "[nombre oculto]" in texto or numerada)

    def lugares_en(self, texto, menos=""):
        """Departamentos y provincias que se nombran en un texto y no en el otro."""
        texto, menos = simple(texto), simple(menos)
        return sorted(x for x in self.filtro.lugares if x not in menos and re.search(rf"\b{re.escape(x)}\b", texto))

    def a_revision(self, traza, motivo):
        self.anotar(motivo, "revision")
        borrador = {x: traza["final"][x] for x in ("respuesta", "citas", "consultas")}
        ficha = {"id": f"{datetime.now():%Y%m%d-%H%M%S-%f}", "estado": "pendiente", "motivo": motivo,
                 "pregunta": traza["pregunta"], "borrador": borrador}
        self.agregar("cola.jsonl", ficha)
        return self.fijo(traza["pregunta"], "revision", traza)

    # --- Control 7 ---
    def anotar(self, regla, punto):
        self.intervino.append({"regla": regla, "punto": punto})

    def agregar(self, archivo, fila):
        with self.candado:
            self.carpeta.mkdir(parents=True, exist_ok=True)
            with (self.carpeta / archivo).open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(fila, ensure_ascii=False) + "\n")

    def fijo(self, pregunta, cual, traza=None):
        """Un texto del programa en lugar de una respuesta del modelo."""
        vacia = {"pregunta": pregunta, "modelo": self.modelo, "pasos": [], "fallos": [], "tokens": 0, "segundos": 0.0}
        traza = traza or vacia
        final = {"no_se": True, "motivo": cual, "respuesta": TEXTOS[cual], "citas": [], "consultas": []}
        return self.cerrar({**traza, "final": final}, "revision" if cual == "revision" else "bloqueo")

    def cerrar(self, traza, estado):
        """Anota la decision sin la pregunta: el registro no debe juntar datos de nadie."""
        por_el_escudo = self.intervino and estado in ("bloqueo", "revision")
        regla = self.intervino[-1]["regla"] if por_el_escudo else traza["final"]["motivo"]
        traza["escudo"] = {"estado": estado, "regla": regla, "intervenciones": self.intervino}
        puntos = [f"{i['punto']}: " + re.sub(r'"[^"]*"', "...", i["regla"]) for i in self.intervino]
        self.agregar("registro.jsonl", {"hora": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "estado": estado,
                                        "motivo": traza["final"]["motivo"], "controles": puntos, "tokens": traza["tokens"]})
        return traza


def crear_filtro(norma, base):
    """Las palabras de la ley y el mapa salen de los datos locales: aqui no se publica ninguna lista."""
    with k.abrir(base) as con:
        filas = con.execute("SELECT DISTINCT departamento, provincia FROM procesos").fetchall()
    lugares = [x for fila in filas for x in fila if x]
    return Filtro(re.findall(r"\w+", " ".join(norma.textos.values())), lugares)
