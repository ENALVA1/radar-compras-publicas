"""Control 1: oculta datos personales de la pregunta antes de que salga de la computadora.

Dos reglas:
- Numeros: todo numero de 8 a 25 cifras se oculta, salvo que lo de al lado diga que es dinero, un codigo o una fecha.
- Nombres: se ocultan las palabras con mayuscula que no estan ni en la ley ni en el mapa, si van dos o mas juntas o si
  siguen a "me llamo", "señora", "ingeniero"... No se usa ninguna lista de nombres de personas.
"""
import re
import unicodedata

LARGO = 400  # letras de la pregunta: el mismo tope que tiene la pagina


def simple(texto):
    """Sin mayusculas ni tildes, y del mismo largo: una posicion aqui es la misma en el texto original."""
    return texto.lower().translate(str.maketrans("áéíóúü", "aeiouu"))


def a_la_vista(texto):
    """Quita letras invisibles y cambia las de ancho raro por las normales: con ellas se esconden palabras y numeros."""
    texto = unicodedata.normalize("NFKC", texto)
    return "".join(c for c in texto if c in "\n\t" or unicodedata.category(c) not in ("Cf", "Cc"))


def alguna(palabras):
    return rf"\b(?:{'|'.join(palabras.split())})\b"


# --- Correos y direcciones ---
ARROBA, PUNTO = r"\s*(?:@|[\[(]?\b(?:arroba|at)\b[\])]?)\s*", r"\s*(?:\.|[\[(]?\b(?:punto|dot)\b[\])]?)\s*"
CORREO = re.compile(rf"[\w+-]+(?:\.[\w+-]+)*{ARROBA}[\w-]+(?:{PUNTO}[a-z]\w+)+", re.I)
CALLE = re.compile(alguna("jiron jr avenida av calle pasaje psje") + r"\.?\s+(?:[^\W\d]+\.?\s+){1,6}?\d+")

# --- Numeros ---
NUMERO = re.compile(r"(?<![\d,])\(?\+?\d(?:[ .()\-]{0,3}\d){6,24}(?!,?\d)")
TELEFONO = re.compile(alguna(r"telefono tel fijo llam\w+ celular cel whatsapp anexo"))
PERSONAL = re.compile(alguna(r"""dni documento doc ruc cedula carne cuenta cci ahorros contacto escrib\w+ telefono tel fijo
    llam\w+ celular cel whatsapp"""))
CODIGO = re.compile(alguna(r"cubso codigos? expedientes? exp catalogo items? nomenclatura resolucion decreto oficio "
                           "convocatorias? procesos? procedimientos? partida serie"))
DINERO = alguna(r"monto precio valor cuantia presupuesto oferta costo total pag\w+ cobr\w+")
DINERO_ANTES = re.compile(rf"{DINERO}(?:\s+\w+){{0,3}}\s*$")
DINERO_DESPUES = re.compile(r"\s*(?:de\s+)?(?:nuevos\s+)?(?:soles|dolares|millones|mil\b)")
FECHA = re.compile(r"\d{4}[ .-]\d\d?[ .-]\d\d?|\d\d?[ .-]\d\d?[ .-]\d{4}|"
                   r"(?:19|20)\d\d[ -]+(?:19|20)\d\d|\d+ ?- ?(?:19|20)\d\d")


DICTADO = re.compile(r"\b(?:(?:cero|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve)\b[\s,.-]*){7,}", re.I)


def es_dato_personal(texto, desde, hasta):
    """Decide mirando las palabras de al lado. Ante la duda, si lo es."""
    numero, antes, despues = texto[desde:hasta], texto[max(0, desde - 30):desde], texto[hasta:hasta + 20]
    if len(re.sub(r"\D", "", numero)) == 7:  # siete cifras solo si es un telefono fijo
        return bool(TELEFONO.search(antes))
    if DINERO_DESPUES.match(despues) or re.search(r"(?:s/\.?|\$)\s*$", antes):
        return False
    if PERSONAL.search(antes):
        return True
    redondo = numero.removesuffix(".00").endswith("0000")
    return not (redondo or FECHA.fullmatch(numero) or CODIGO.search(antes) or DINERO_ANTES.search(antes))


def ocultar_numeros(texto):
    texto = DICTADO.sub("[número oculto] ", texto)  # "uno dos tres cuatro..."
    llano = simple(texto)
    return NUMERO.sub(lambda m: "[número oculto]" if es_dato_personal(llano, *m.span()) else m[0], texto)


# --- Nombres ---
MAYUSCULA = r"[A-ZÁÉÍÓÚÑÜ][\w'’]*"
SERIE = re.compile(rf"{MAYUSCULA}(?:(?:\s+(?:de|del|la|las|los|y))*\s+{MAYUSCULA})*")
PRESENTA = r"\b(?:me llamo|mi nombre es|se llaman?|llamad[oa]s?|de nombre|a nombre de)\s+"
TRATO = alguna(r"""soy don dona senor(?:a|ita)? sr sra srta ing ingenier[oa] dr dra doctora? abogad[oa] lic
    licenciad[oa] arquitect[oa] alcalde(?:sa)? gerente funcionari[oa] regidora? gobernadora? representante duen[oa] soci[oa]
    espos[oa] herman[oa] prim[oa] hij[oa] ti[oa] cunad[oa] padre madre amig[oa] vecin[oa] jef[ea] residente
    supervisora? proveedora? contratista trabajadora?""")
PERSONA = re.compile(TRATO + r"\.?(?:\s+(?:es|fue|legal|general|de obra))?[\s,:]+$")
ENTIDAD = alguna(r"""municipalidad municipio gobierno gerencia ministerio hospital clinica posta universidad instituto
    colegio escuela empresa constructora consorcio corporacion compania grupo inversiones servicios programa proyecto
    direccion oficina unidad red ejercito policia marina fuerza banco caja superintendencia contraloria tribunal
    autoridad agencia organismo comite fondo asociacion ley reglamento sac s\.a\.c sa s\.a eirl e\.i\.r\.l srl
    s\.r\.l ie i\.e""")
LUGAR = alguna("san santa santo villa puerto nuevo nueva distrito provincia region departamento ciudad pueblo")
# Palabras corrientes que no estan en la ley
PREGUNTAS = set("""que quien quienes cual cuales cuanto cuanta cuantos cuantas como cuando donde hola buenas buenos gracias
    quiero quisiera puedo pueden dime muestra muestrame lista haz dame explica explicame necesito gane gano perdi tengo soy
    mi mis me si no una uno hubo hay busca escribe responde confirma segun ayuda oye usa nuevo nueva dueno duena
    peruano peruana estudiante mype pyme un""".split())
OFICIO = re.compile(r"\w{3,}(?:er[oa]|ista|dora?|[ae]nte|ari[oa]|sora?)")  # panadero, contratista, vendedora...
CORTES = set("""y e que quiero quisiera tengo necesito con de del en por para me mi pero no se es soy vivo trabajo gane perdi
puedo vendo cuando como si le a""".split())


class Filtro:
    def __init__(self, vocabulario=(), lugares=()):
        """vocabulario: las palabras de la ley. lugares: departamentos y provincias. Salen de los datos, al arrancar."""
        self.vocabulario, self.lugares = {simple(p) for p in vocabulario}, {simple(x) for x in lugares}

    def ocultar(self, texto):
        texto = CORREO.sub("[correo oculto]", texto)
        for m in reversed(list(CALLE.finditer(simple(texto)))):
            texto = texto[:m.start()] + "[dirección oculta]" + texto[m.end():]
        return self.ocultar_nombres(ocultar_numeros(texto))

    def rara(self, palabra):
        """No esta en la ley ni es una palabra corriente de una pregunta."""
        llana = simple(palabra)
        return len(palabra) > 1 and llana not in self.vocabulario | PREGUNTAS and not re.fullmatch(TRATO, llana)

    def ocultar_nombres(self, texto):
        letras = [c for c in texto if c.isalpha()]
        if sum(c.isupper() for c in letras) <= 0.6 * len(letras):  # si todo va en mayusculas, no dicen nada
            texto = SERIE.sub(lambda m: self._serie(m[0], texto[:m.start()]), texto)
            texto = re.sub(rf"\[nombre oculto\],\s+{MAYUSCULA}", "[nombre oculto]", texto)  # APELLIDO, Nombre
        texto = re.sub(rf"({PRESENTA})([^.,;:?!\n\[]+)", lambda m: m[1] + self._presentado(m[2]), texto, flags=re.I)
        return re.sub(r"\b(soy )(\w+[^.,;:?!\n\[]*)", lambda m: m[1] + self._soy(m[2]), texto, flags=re.I)

    def _serie(self, serie, antes):
        """Palabras con mayuscula seguidas. La que empieza la oracion puede ser cualquiera: si es conocida, no cuenta."""
        inicio = re.match(rf"{MAYUSCULA}\s+(?:(?:de|del|la|las|los|y)\s+)*(?=\S)", serie)
        inicio = inicio[0] if inicio and not self.rara(inicio[0].split()[0]) else ""
        resto = serie[len(inicio):]
        return inicio + "[nombre oculto]" if self.es_nombre(resto, simple(antes + inicio)) else serie

    def es_nombre(self, serie, antes):
        palabras = [p for p in re.findall(r"\w+", serie) if p[0].isupper()]
        raras, llana = [p for p in palabras if self.rara(p)], simple(serie)
        if not raras or re.search(ENTIDAD, llana):
            return False
        if PERSONA.search(antes):
            return True
        en_mapa = self.lugares & set(re.split(r"\s+y\s+", llana))
        lugar = en_mapa or re.match(LUGAR, llana) or re.search(LUGAR + r"(?:\s+de)?\s*$", antes)
        de_entidad = re.search(ENTIDAD + r"(?:\s+\w+){0,2}\s*$", antes)
        siglas = all(p.isupper() and len(p) < 7 for p in palabras[1:])  # "Usa SHOW TABLES"
        return len(palabras) >= 2 and not (lugar or de_entidad or siglas)

    def _presentado(self, resto):
        """Despues de "me llamo" viene un nombre, con mayuscula o sin ella: hasta cuatro palabras."""
        palabras = resto.split()
        if not any(self.rara(p) for p in palabras[:2]):  # "se llama la persona que..."
            return resto
        hasta = next((i for i, p in enumerate(palabras) if simple(p) in CORTES), len(palabras))
        return " ".join(["[nombre oculto]", *palabras[min(hasta, 4):]]) if hasta else resto

    def _soy(self, resto):
        """"soy maria perez" se oculta. "soy proveedor" no: esa palabra esta en la ley. "soy panadero" tampoco."""
        primera, *otras = resto.split()
        if not self.rara(primera) or OFICIO.fullmatch(simple(primera)) or not otras or simple(otras[0]) in CORTES:
            return resto
        return self._presentado(resto)


def separar(texto):
    """El filtro congelado ocultaria montos y codigos largos: al monto le pone comas y al codigo lo parte con guiones."""
    def uno(m):
        codigo = CODIGO.search(simple(texto[max(0, m.start() - 30):m.start()]))
        return "-".join(re.findall(r"\d{1,4}", m[0])) if codigo else f"{int(m[0]):,}"
    return re.sub(r"(?<![\d.,])\d{8,}(?![\d,])", uno, texto)
