"""Archivos SIN datos personales, listos para subir a Databricks.

Uso:  python -I src/06_preparar_nube.py   (despues de src/ejecutar.py)

Escribe data/nube/procesos_AAAA-MM.jsonl.gz: una linea por proceso, con la forma
anidada de OCDS (items, adjudicaciones y contratos dentro del proceso).

  1. Lista de campos PERMITIDOS: lo que no esta en PERMITIDO no sale. Si la fuente
     agrega manana un campo con datos personales, queda fuera sin tocar nada.
  2. Seudonimos y textos limpios: los mismos de plata, con las mismas funciones.
  3. Barrera final: relee lo YA ESCRITO como texto. Si encuentra algo, se detiene y
     no se reemplaza data/nube.

Los ceros y las incoherencias de la fuente se conservan. Es seudonimizacion: la clave
que permite rehacer el vinculo (.secretos) no debe subirse nunca.
"""
import gzip
import importlib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb

import config as c

plata = importlib.import_module("03_plata_oro")

VALOR = {"amount": 1, "currency": 1, "exchangeRates": [{"rate": 1, "currency": 1}]}
PERIODO = {"startDate": 1, "endDate": 1}
# Los identificadores de adjudicacion, los proveedores, la entidad y los textos libres
# NO estan aqui: se agregan despues, ya protegidos.
PERMITIDO = {
    "ocid": 1, "date": 1,
    "tender": {
        "datePublished": 1, "tenderPeriod": PERIODO, "procurementMethod": 1, "procurementMethodDetails": 1,
        "mainProcurementCategory": 1, "numberOfTenderers": 1, "value": {"amount": 1, "currency": 1, "amount_PEN": 1},
        "items": [{"id": 1, "position": 1, "quantity": 1, "status": 1, "statusDetails": 1, "unit": {"name": 1},
                   "classification": {"id": 1, "description": 1}, "totalValue": {"amount": 1, "currency": 1}}],
    },
    "awards": [{"date": 1, "value": VALOR, "items": [{"id": 1, "totalValue": {"amount": 1, "currency": 1}}]}],
    "contracts": [{"id": 1, "dateSigned": 1, "statusDetails": 1, "period": PERIODO, "value": VALOR}],
}


def filtrar(dato, permitido):
    """Copia solo lo permitido. Un campo ausente sigue ausente; un cero sigue siendo cero."""
    if isinstance(permitido, dict):
        return {k: filtrar(dato[k], v) for k, v in permitido.items() if k in dato} if isinstance(dato, dict) else None
    if isinstance(permitido, list):
        return [filtrar(x, permitido[0]) for x in dato] if isinstance(dato, list) else None
    return None if isinstance(dato, dict | list) else dato


def proteger(p, ref):
    """Proceso crudo -> proceso que puede salir de la laptop."""
    ocid = p["ocid"]
    s = filtrar(p, PERMITIDO)
    s["buyer"] = ref["entidades"][p["buyer"]["id"]]
    s["tender"]["title"], s["tender"]["description"] = ref["textos"][ocid]
    for i in s["tender"]["items"]:
        i["description"] = ref["items"][ocid, i["id"]]
    for crudo, a in zip(p.get("awards", []), s.get("awards", []), strict=True):
        a["id"] = ref["adjudicaciones"][crudo["id"]]
        a["suppliers"] = [ref["proveedores"][x["id"]] for x in crudo.get("suppliers", [])]
    for crudo, k in zip(p.get("contracts", []), s.get("contracts", []), strict=True):
        k["awardID"] = ref["adjudicaciones"][crudo["awardID"]]
    return s


def referencias(con):
    """Diccionarios con lo ya protegido en plata y con los identificadores seguros."""
    def filas(sql):
        return con.execute(sql).fetchall()

    con.execute("""CREATE TEMP TABLE id_adj AS SELECT DISTINCT x FROM (
        SELECT unnest(json_extract_string(d, '$.awards[*].id')) AS x FROM crudo UNION ALL
        SELECT unnest(json_extract_string(d, '$.contracts[*].awardID')) FROM crudo)""")
    return {
        "entidades": {i: dict(id=i, ruc=r, name=n, department=a, province=b, district=d) for i, r, n, a, b, d in filas(
            "SELECT id_entidad, ruc, nombre, departamento, provincia, distrito FROM radar.plata.entidades")},
        "textos": {o: (n, d) for o, n, d in filas("SELECT ocid, nomenclatura, descripcion FROM radar.plata.procesos")},
        "items": {(o, i): d for o, i, d in filas("SELECT ocid, id_item, descripcion FROM radar.plata.items")},
        "adjudicaciones": dict(filas("SELECT x, id_seguro(x) FROM id_adj")),
        "proveedores": {o: dict(id=i, type=t, ruc=r, name=n) for o, i, t, r, n in filas("""
            SELECT m.id_original, id_proveedor, p.tipo_proveedor, p.ruc, p.nombre
            FROM mapa_id m JOIN radar.plata.proveedores p USING (id_proveedor)""")},
    }


# ------------------------------------------------------------------ barrera final
TELEFONO = re.compile(r"(?<![\d.,])9\d{8}(?!\d)|\b(?:TEL[EÉ]?F?(?:ONO)?S?|CEL(?:ULAR)?(?:ES)?|FONO|WHATSAPP)\b"
                      r"[^\w]{0,5}(?:N[°ºRO.]*)?[^\w]{0,3}\d[\d\s-]{5,}", re.I)
CORREO = re.compile(r"[\w.+-]+@[\w-]+\.\w+")
RUC_PERSONA = re.compile(r"(?<!\d)1[057]\d{9}(?!\d)")
SEUDONIMO = re.compile(r"(?:PN|OT)-[0-9a-f]{16}(?![0-9a-zA-Z])")
NUMERO_JSON = re.compile(r'(?<=[^\\]": )-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?=[,}])')
CADENA = re.compile(r'"((?:[^"\\]|\\.)*)"')
ID_JSON = re.compile(r'(?<=[^\\]"id": )"((?:[^"\\]|\\.)*)"')


def barrera(texto, frases, dnis, ids_conocidos):
    """Cuenta datos personales en el texto ya escrito. Cero en todo = puede salir.

    Los id de item tienen 8 digitos, igual que un DNI. Por eso los campos "id" se
    revisan aparte: solo se aceptan si son un identificador conocido de la fuente.
    """
    n = Counter(ruc_persona=0, dni=0, nombre=0, correo=0, telefono=0, id_desconocido=0)
    ids = set(ID_JSON.findall(texto))
    n["id_desconocido"] = sum(i.isdigit() and i not in ids_conocidos for i in ids)
    texto = NUMERO_JSON.sub("0", SEUDONIMO.sub("", ID_JSON.sub(
        lambda m: '""' if m[1] in ids_conocidos else m[0], texto)))
    n["ruc_persona"] = len(RUC_PERSONA.findall(texto))
    n["correo"] = len(CORREO.findall(texto))
    for cadena in set(CADENA.findall(texto)):
        n["telefono"] += bool(TELEFONO.search(cadena))
        n["dni"] += any(x in dnis for x in re.findall(r"(?<!\d)\d{8}(?!\d)", cadena))
        n["nombre"] += plata.contiene_nombre(cadena, frases)
    return n


def referencias_barrera(con):
    dnis = {f[0] for f in con.execute(
        "SELECT DISTINCT substr(id, 10, 8) FROM participante WHERE regexp_matches(id, '^PE-RUC-10[0-9]{9}$')").fetchall()}
    # Identificadores que publica la fuente, leidos de los datos crudos
    ids = {f[0] for f in con.execute("""SELECT DISTINCT unnest(
        json_extract_string(d, '$.tender.items[*].id') || json_extract_string(d, '$.contracts[*].id')
        || json_extract_string(d, '$.tender.items[*].classification.id')) FROM crudo""").fetchall()}
    return plata.frases_de_personas(con), dnis, ids


# ------------------------------------------------------------------ totales
TOTALES = """
    WITH p AS (SELECT mes_origen m, count(*) procesos, count(*) FILTER (NOT monto_informado) procesos_sin_monto,
                      sum(monto_pen) monto_procesos_pen FROM radar.plata.procesos GROUP BY 1),
         o AS (SELECT mes_origen m, count(*) FILTER (tiene_desierto) procesos_con_desierto,
                      count(*) FILTER (esta_cerrado) procesos_cerrados,
                      count(*) FILTER (esta_cerrado AND tiene_desierto) cerrados_con_desierto
               FROM radar.oro.fct_proceso GROUP BY 1),
         i AS (SELECT mes_origen m, count(*) items, sum(t.monto_pen) monto_items_pen
               FROM radar.plata.items t JOIN radar.plata.procesos USING (ocid) GROUP BY 1),
         a AS (SELECT mes_origen m, count(*) adjudicaciones, sum(monto_adjudicado_pen) monto_adjudicado_pen,
                      count(*) FILTER (es_vigente) adjudicaciones_vigentes,
                      sum(monto_adjudicado_pen) FILTER (es_vigente) monto_adjudicado_vigente_pen
               FROM radar.oro.fct_adjudicacion JOIN radar.plata.procesos USING (ocid) GROUP BY 1),
         ai AS (SELECT mes_origen m, count(*) adjudicacion_items
                FROM radar.plata.adjudicacion_items JOIN radar.plata.procesos USING (ocid) GROUP BY 1),
         k AS (SELECT mes_origen m, count(*) contratos, sum(t.monto_pen) monto_contratado_pen
               FROM radar.plata.contratos t JOIN radar.plata.procesos USING (ocid) GROUP BY 1)
    SELECT p.m AS mes, * EXCLUDE (m) FROM p LEFT JOIN o USING (m) LEFT JOIN i USING (m) LEFT JOIN a USING (m)
    LEFT JOIN ai USING (m) LEFT JOIN k USING (m) ORDER BY 1"""


def totales(con):
    r = con.execute(TOTALES)
    nombres = [x[0] for x in r.description]
    meses = {f[0]: {k: v or 0 for k, v in zip(nombres[1:], f[1:], strict=True)} for f in r.fetchall()}
    for f in meses.values():
        for k, v in f.items():
            f[k] = round(v, 2) if isinstance(v, float) else v
    return meses, {k: round(sum(f[k] for f in meses.values()), 2) for k in nombres[1:]}


def contar_archivo(texto):
    """Conteos leidos del archivo ya escrito, para conciliarlos con DuckDB."""
    n = Counter()
    for linea in texto.splitlines():
        p = json.loads(linea)
        v = p["tender"]["value"]
        n["procesos"] += 1
        n["items"] += len(p["tender"]["items"])
        n["adjudicaciones"] += len(p.get("awards", []))
        n["adjudicacion_items"] += sum(len(a.get("items", [])) for a in p.get("awards", []))
        n["contratos"] += len(p.get("contracts", []))
        n["procesos_sin_monto"] += not v.get("amount")
        n["monto_procesos_pen"] += v["amount"] if v.get("currency") == "PEN" else v.get("amount_PEN") or 0
    return n


def main():
    con = duckdb.connect(config=c.LIMITES)
    plata.preparar(con)
    con.execute(f"ATTACH '{c.BASE.as_posix()}' AS radar (READ_ONLY)")
    ref, (frases, dnis, ids) = referencias(con), referencias_barrera(con)
    meses, total = totales(con)
    nueva = c.NUBE.with_name("nube_candidata")
    shutil.rmtree(nueva, ignore_errors=True)
    nueva.mkdir(parents=True)
    archivos, hallado, problemas = {}, defaultdict(int), []
    for mes, esperado in meses.items():
        ruta = nueva / f"procesos_{mes}.jsonl.gz"
        with open(ruta, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0, filename="") as g:
            for (doc,) in con.execute("SELECT d::VARCHAR FROM crudo WHERE mes_origen = ? ORDER BY ocid", [mes]).fetchall():
                g.write((json.dumps(proteger(json.loads(doc), ref), ensure_ascii=False) + "\n").encode())
        texto = gzip.decompress(ruta.read_bytes()).decode()   # se relee del disco
        for tipo, n in barrera(texto, frases, dnis, ids).items():
            hallado[tipo] += n
        problemas += [f"{mes} {k}: {v} en el archivo, {esperado[k]} en DuckDB"
                      for k, v in contar_archivo(texto).items() if abs(v - esperado[k]) > 0.05]
        archivos[ruta.name] = {"bytes": ruta.stat().st_size, "bytes_descomprimido": len(texto.encode())}
        print(f"{ruta.name}: {esperado['procesos']:,} procesos, {ruta.stat().st_size / 1e6:.2f} MB")
    print("Barrera de datos personales:", dict(hallado))
    if any(hallado.values()):
        raise SystemExit(f"DETENIDO: hay datos personales. No uses {nueva.name}; data/nube no cambio.")
    if problemas:
        raise SystemExit("DETENIDO: no concilia.\n" + "\n".join(problemas))
    manifiesto = json.loads(c.MANIFIESTO.read_text(encoding="utf-8"))
    controles = json.loads(c.CONTROLES.read_text(encoding="utf-8"))
    (nueva / "totales_esperados.json").write_text(json.dumps({
        "origen": {k: v.get("sha256") for k, v in manifiesto.items()},
        "nota": "Montos en soles. En plata, monto 0 es nulo; en los archivos sigue siendo 0.",
        "archivos": archivos, "total": total, "por_mes": meses,
        "incoherencias_esperadas": {r["regla"]: r["malas"] for r in controles if r["clase"] == "fuente"},
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(c.NUBE, ignore_errors=True)
    nueva.replace(c.NUBE)
    print(f"Listo en data/nube: {sum(a['bytes'] for a in archivos.values()) / 1e6:.1f} MB.", total)


if __name__ == "__main__":
    main()
