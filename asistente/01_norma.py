"""Convierte la ley y su reglamento en una lista de articulos y numerales.

Uso:  python -I asistente/01_norma.py

El PDF es la edicion "Normas Legales Actualizadas" de Editora Peru. No se guarda en el repositorio: solo su direccion,
fecha y SHA-256 (docs/manifiesto_norma.json). Tiene dos columnas, tablas y notas de modificacion. El color y el tipo de
letra permiten distinguirlos: titulos en rojo, notas en cursiva y nombres de articulo en negrita.
"""
import hashlib
import json
import re
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "data" / "norma"
PDF = CARPETA / "ley_32069_y_reglamento.pdf"
NORMA = CARPETA / "norma.json"
MANIFIESTO = RAIZ / "docs" / "manifiesto_norma.json"
URL = "https://diariooficial.elperuano.pe/Normas/obtenerDocumento?idNorma=25"
AGENTE = "radar-compras-publicas/0.1 (proyecto academico)"

# Paginas del PDF (desde 1). Se dejan fuera los indices, el decreto que aprueba el reglamento y los formularios del anexo II.
LEY, REGLAMENTO = range(4, 53), range(58, 203)
ARRIBA, ABAJO = 80, 762          # fuera de esto quedan el encabezado y el pie
LETRAS = ("Arial", "Symbol")     # los avisos publicitarios usan otras

SECCION = re.compile(r"(TÍTULO|CAPÍTULO|SUBCAPÍTULO|DISPOSICI[ÓO]N(?:ES)? COMPLEMENTARIAS?|ANEXO)\b")
ARTICULO = re.compile(r"Artículo\s+(\d+)\s*\.\s*-?\s*(.*)")
ORDINAL = re.compile(r"([A-ZÁÉÍÓÚ]{5,}(?: [A-ZÁÉÍÓÚ]{5,})?)\.\s+(.*)")
NUMERAL = re.compile(r"“?(\d+)\s*\.\s*(\d+)(?:\s*\.\s*(?=\S|$)|\s+(?=\S))")
DEFINICION = re.compile(r"(\d+)\s*\.\s*(.*)")
PARRAFO = re.compile(r"(?:[a-zñ]{1,2}\)|\d+(?:\.\d+)*[.)]|[ivx]+[.)]|•)\s")


def descargar():
    if not PDF.exists():
        CARPETA.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": AGENTE}), timeout=120) as r:
            contenido = r.read()
        if not contenido.startswith(b"%PDF"):
            raise SystemExit("El portal no devolvio un PDF. Bajalo a mano y guardalo como " + PDF.name)
        PDF.write_bytes(contenido)
    huella = hashlib.sha256(PDF.read_bytes()).hexdigest()
    if MANIFIESTO.exists():
        if json.loads(MANIFIESTO.read_text(encoding="utf-8"))["sha256"] != huella:
            raise SystemExit("El PDF no es el del manifiesto: la norma cambio. Revisa los controles antes de seguir.")
        return
    fecha = datetime.fromtimestamp(PDF.stat().st_mtime, UTC).isoformat(timespec="seconds")
    MANIFIESTO.write_text(json.dumps({
        "norma": "Ley 32069 y su Reglamento (DS 009-2025-EF)", "edicion": "Normas Legales Actualizadas, Editora Peru",
        "actualizada_al": "2026-10-21", "url": URL, "bytes": PDF.stat().st_size, "sha256": huella,
        "origen_del_hash": "calculado localmente", "descargado_utc": fecha}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")


def es_nota(c):
    return "BoldItalic" in c["fontname"]


def es_rojo(c):
    color = c["non_stroking_color"] or ()
    return len(color) == 3 and color[0] > 0.6 and max(color[1:]) < 0.1


def renglones(chars):
    """Junta las letras en renglones. Devuelve texto, nota, si es titulo rojo, si es negrita y la altura."""
    filas = []
    for c in sorted((c for c in chars if any(x in c["fontname"] for x in LETRAS)), key=lambda c: c["bottom"]):
        if c["non_stroking_color"] == (1.0, 1.0, 1.0):  # letras blancas: no se ven
            continue
        if c["text"] in "“”" and "Bold" in c["fontname"]:  # comillas que solo marcan lo modificado
            continue
        if filas and abs(filas[-1][0]["bottom"] - c["bottom"]) < 4:
            filas[-1].append(c)
        else:
            filas.append([c])
    salida = []
    for fila in filas:
        fila.sort(key=lambda c: c["x0"])
        partes, previo = {True: "", False: ""}, None
        for c in fila:
            hueco = previo and c["x0"] - previo["x1"] > 0.12 * c["size"]
            partes[es_nota(c)] += (" " if hueco else "") + c["text"]
            previo = c
        visibles = [c for c in fila if c["text"].strip()]
        if not visibles:
            continue
        normales = [c for c in visibles if not es_nota(c)]
        salida.append({"texto": " ".join(partes[False].split()), "nota": " ".join(partes[True].split()),
                       "y": fila[0]["bottom"], "rojo": bool(normales) and all(map(es_rojo, normales)),
                       "negrita": bool(normales) and all("Bold" in c["fontname"] for c in normales)})
    return salida


def unir(filas):
    """Une renglones en parrafos: uno nuevo empieza con a), 1., i. o una vineta."""
    texto = ""
    for f in filas:
        if not f["texto"]:
            continue
        if texto.endswith("\x02"):
            texto = texto[:-1] + f["texto"]
        else:
            texto += ("\n" if f.get("tabla") or PARRAFO.match(f["texto"]) else " ") + f["texto"]
    return texto.strip()


def filas_de_tabla(t, zona):
    for fila in t.rows:
        celdas = [renglones(zona.crop(c).chars) if c else [] for c in fila.cells]
        yield {"celdas": [unir(c).replace("\n", " ") for c in celdas], "rojo": False, "negrita": False, "tabla": True,
               "encabezado": sum(map(bool, celdas)) > 1 and all(f["negrita"] for c in celdas for f in c),
               "nota": " ".join(f["nota"] for c in celdas for f in c if f["nota"])}


def leer_pagina(n):
    """Renglones de una pagina en orden de lectura.

    Una tabla ancha corta la pagina en franjas. En cada franja se lee la columna izquierda y luego la derecha.
    """
    import pdfplumber  # aqui, para que las pruebas no lo necesiten
    with pdfplumber.open(PDF) as pdf:
        p = pdf.pages[n - 1]
        medio, salida = p.width / 2, []
        lineas = [v for v in p.lines + p.rects
                  if v["height"] > 30 and v["width"] < 3 and abs(v["x0"] - medio) < 0.05 * p.width]
        anchas = [t for t in p.crop((0, ARRIBA, p.width, ABAJO)).find_tables()
                  if len(t.rows[0].cells) > 1 and t.bbox[0] < medio - 80 and t.bbox[2] > medio + 80]
        y = ARRIBA
        for ancha in [*sorted(anchas, key=lambda t: t.bbox[1]), None]:
            fin = ancha.bbox[1] if ancha else ABAJO
            if fin - y > 5:
                centro = next((v["x0"] for v in lineas if v["top"] < fin - 5 and v["bottom"] > y + 5), None)
                zonas = [(0, y, centro - 0.5, fin), (centro + 0.5, y, p.width, fin)] if centro else [(0, y, p.width, fin)]
                for zona in zonas:
                    salida += leer_zona(p.crop(zona))
            if ancha:
                salida += filas_de_tabla(ancha, p)
                y = ancha.bbox[3]
    return [{**f, "pagina": n} for f in salida]


def leer_zona(zona):
    """Renglones y tablas de una columna, de arriba hacia abajo."""
    bloques, resto = [], zona
    for t in zona.find_tables():
        if len(t.rows[0].cells) > 1:
            y0, y1 = t.bbox[1], t.bbox[3]
            bloques.append((y0, list(filas_de_tabla(t, zona))))
            resto = resto.filter(lambda o, y0=y0, y1=y1: o["object_type"] != "char"
                                 or not y0 <= (o["top"] + o["bottom"]) / 2 <= y1)
    bloques += [(f["y"], [f]) for f in renglones(resto.chars)]
    return [f for _, filas in sorted(bloques, key=lambda b: b[0]) for f in filas]


def con_encabezado(filas):
    """Escribe cada fila de una tabla como 'Columna: contenido'. El encabezado vale aunque la tabla siga en otra parte."""
    encabezado, primera = [], ""
    for f in filas:
        if not f.get("tabla"):
            yield f
            continue
        celdas = f["celdas"]
        if f["encabezado"]:
            encabezado, primera = celdas, ""
            continue
        if len(encabezado) != len(celdas):
            encabezado, primera = [""] * len(celdas), ""
        if not celdas[0] and primera:
            celdas = [primera + " (continúa)", *celdas[1:]]
        else:
            primera = celdas[0]
        yield {**f, "texto": "; ".join(f"{e}: {c}" if e else c for e, c in zip(encabezado, celdas, strict=True) if c)}


def articulos(filas, norma):
    """Agrupa los renglones por articulo, disposicion complementaria o definicion."""
    lugar = {"titulo": "", "capitulo": "", "subcapitulo": ""}
    lista, actual, seccion, en_nombre, en_titulo, empezo = [], None, "articulos", False, None, False
    for f in filas:
        t = f["texto"]
        if f["rojo"] and t:
            m = SECCION.match(t)
            if m:
                actual, en_nombre, empezo = None, False, True
                clave = {"TÍTULO": "titulo", "CAPÍTULO": "capitulo", "SUBCAPÍTULO": "subcapitulo"}.get(m[1])
                if clave:
                    orden = list(lugar)
                    for k in orden[orden.index(clave):]:
                        lugar[k] = ""
                else:
                    clave, lugar = "titulo", dict.fromkeys(lugar, "")
                    seccion = "definiciones" if m[1] == "ANEXO" else "disposiciones"
                lugar[clave], en_titulo = t, clave
            elif en_titulo:
                lugar[en_titulo] += " " + t
            continue
        if not empezo:
            continue
        nuevo = None
        if f["negrita"] and seccion == "articulos" and (m := ARTICULO.match(t)):
            nuevo = ("articulo", m[1], m[2])
        elif f["negrita"] and seccion == "disposiciones" and (m := ORDINAL.match(t)):
            nuevo = ("disposicion", m[1].capitalize(), m[2])
        elif seccion == "definiciones" and (m := DEFINICION.match(t)) and int(m[1]) == len(
                [a for a in lista if a["tipo"] == "definicion"]) + 1:
            nuevo = ("definicion", m[1], m[2])
        if nuevo:
            actual = {"norma": norma, "tipo": nuevo[0], "numero": nuevo[1], "nombre": nuevo[2] if f["negrita"] else "",
                      **lugar, "pagina": f["pagina"], "filas": [{**f, "texto": "" if f["negrita"] else nuevo[2]}]}
            lista.append(actual)
            en_nombre = f["negrita"]
        elif actual and en_nombre and f["negrita"]:
            actual["nombre"] += " " + t
            actual["filas"].append({**f, "texto": ""})  # por si trae una nota
        elif actual:
            en_nombre = False
            actual["filas"].append(f)
    return lista


def numerales(a):
    """Divide un articulo en sus numerales (30.1, 30.2...). Sin numerales, queda un solo registro."""
    grupos = [("", [])]
    for f in a["filas"]:
        m = NUMERAL.match(f["texto"]) if a["tipo"] == "articulo" and not f.get("tabla") else None
        if m and m[1] == a["numero"] and int(m[2]) == (int(grupos[-1][0].split(".")[1]) if grupos[-1][0] else 0) + 1:
            grupos.append((f"{m[1]}.{m[2]}", []))
            f = {**f, "texto": f["texto"][m.end():]}
        grupos[-1][1].append(f)
    base = {k: v for k, v in a.items() if k != "filas"}
    previa = ""  # una nota sobre el encabezado del articulo pasa al primer numeral
    if a["tipo"] == "definicion" and not base["nombre"]:
        base["nombre"] = unir(a["filas"]).split(":")[0]
    for numero, filas in grupos:
        texto = unir(filas)
        if texto.count("”") > texto.count("“"):  # cierra una comilla que solo marcaba lo modificado
            texto = re.sub(r"”(?=[^”]*$)", "", texto)
        if numero and not texto and "derogado" in " ".join(f["nota"] for f in filas):
            texto = "Numeral derogado."
        nota = " ".join([previa] * bool(previa) + [f["nota"] for f in filas if f["nota"]])
        previa = "" if texto else nota
        if texto:
            yield {**base, "nombre": base["nombre"].strip(), "numeral": numero, "texto": texto, "nota": nota,
                   "pagina": filas[0].get("pagina", a["pagina"])}


# Dos formulas del reglamento son fracciones. La raya se pierde al leer el PDF.
# Aqui se escriben de nuevo; se revisaron mirando la pagina.
FRACCIONES = {"Po = Mb x Pmax Mo ": "Po = (Mb x Pmax) / Mo ",
              "Penalidad diaria = 0.10 x monto F x plazo ": "Penalidad diaria = (0.10 x monto) / (F x plazo) "}


def escribir_fracciones(registros):
    """Devuelve las que no encontro: si la norma cambia, hay que revisarlas otra vez."""
    faltan = set(FRACCIONES)
    for r in registros:
        for mala, buena in FRACCIONES.items():
            if mala in r["texto"]:
                r["texto"] = r["texto"].replace(mala, buena)
                faltan.discard(mala)
    return [f"No se encontro la formula: {x}" for x in sorted(faltan)]


def quitar_guiones(registros):
    """Une las palabras cortadas al final del renglon ("contrata- ciones"). Respeta las compuestas ("costo-beneficio")."""
    enteros = " ".join(r["texto"] for r in registros).lower()

    def juntar(m):
        return m[1] + "-" + m[2] if f"{m[1]}-{m[2]}".lower() in enteros else m[1] + m[2]
    for r in registros:
        for campo in ("texto", "nombre"):
            r[campo] = re.sub(r"([a-záéíóúñ]+)- ([a-záéíóúñ]+)", juntar, r[campo])


# Las cantidades del reglamento las dice el decreto que lo aprueba (pagina 58). Las de la ley y las definiciones se contaron
# en el PDF.
ESPERADO = {("Ley", "articulo"): 100, ("Ley", "disposicion"): 29 + 1 + 10 + 1, ("Reglamento", "articulo"): 389,
            ("Reglamento", "disposicion"): 14 + 22 + 1, ("Reglamento", "definicion"): 94}


def cantidades(registros):
    return Counter((n, t) for n, t, *_ in {(r["norma"], r["tipo"], r["titulo"], r["numero"]) for r in registros})


def controles(registros):
    """Lista de problemas. Vacia si la conversion se puede usar."""
    malos = [] if registros else ["No se leyo ningun articulo"]
    for norma in ("Ley", "Reglamento"):
        suyos = (r["numero"] for r in registros if r["norma"] == norma and r["tipo"] == "articulo")
        nums = [int(n) for n in dict.fromkeys(suyos)]
        if nums != list(range(1, len(nums) + 1)):
            malos.append(f"{norma}: la numeracion de articulos tiene huecos o repetidos")
    claves = Counter((r["norma"], r["titulo"], r["tipo"], r["numero"], r["numeral"]) for r in registros)
    malos += [f"Repetido: {k}" for k, v in claves.items() if v > 1]
    existen = {(r["norma"], r["numeral"]) for r in registros}
    for r in registros:
        donde = f"{r['norma']} {r['numero']} {r['numeral']}"
        if not r["texto"] and not r["nota"]:
            malos.append(f"{donde}: sin texto")
        if re.search(r"NORMAS LEGALES ACTUALIZADAS|\bInicio\b(?=\s*$)|andina\.pe|El Peruano\s*$", r["texto"]):
            malos.append(f"{donde}: encabezado o publicidad dentro del texto")
        if re.search(r"\x02|\(\*\)|[a-z]- [a-z]", r["texto"]):
            malos.append(f"{donde}: guion o nota sin separar")
        dentro = re.findall(rf"(?:^|\n)({r['numero']}\.\d+)\.(?:\s|$)", r["texto"]) if r["tipo"] == "articulo" else []
        if any((r["norma"], x) not in existen for x in dentro):  # si existe aparte, es solo una mencion
            malos.append(f"{donde}: un numeral quedo dentro de otro")
    return malos


def main():
    descargar()
    with ProcessPoolExecutor(8) as varios:
        ley, reglamento = (list(varios.map(leer_pagina, p, chunksize=4)) for p in (LEY, REGLAMENTO))
    lista = [a for paginas, norma in ((ley, "Ley"), (reglamento, "Reglamento"))
             for a in articulos(con_encabezado(f for p in paginas for f in p), norma)]
    registros = [r for a in lista for r in numerales(a)]
    quitar_guiones(registros)
    sin_formula = escribir_fracciones(registros)
    NORMA.write_text(json.dumps(registros, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    hay = cantidades(registros)
    print(dict(hay), len(registros), "registros")
    malos = controles(registros) + sin_formula
    malos += [f"{k}: hay {hay[k]} y deberian ser {n}" for k, n in ESPERADO.items() if hay[k] != n]
    print("\n".join(malos) or "Controles: todo bien")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
