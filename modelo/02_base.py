"""Pasa los archivos 2025 y 2026 del registro a tablas pequenas para el modelo.

Uso:  python -I modelo/02_base.py

Crea data/modelo/base.duckdb con cinco tablas: registro, item, documento, adjudicacion y texto.
No guarda nombres de personas ni contactos. Los ganadores que son personas quedan con el mismo seudonimo
HMAC de la fase 1. La tabla texto tiene la descripcion de la compra tal como se publico: no sale de la laptop.
"""
import gzip
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import duckdb
import pyarrow as pa

import config as c

fase1 = importlib.import_module("03_plata_oro")
CARPETA = c.RAIZ / "data" / "modelo"
BASE = CARPETA / "base.duckdb"
FUENTES = {2025: CARPETA / "oece_registro_2025.jsonl.gz", 2026: c.RAW / "oece_registro_2026.jsonl.gz"}
T, N, B = pa.string(), pa.float64(), pa.bool_()
ESQUEMA = {
    "registro": [("ocid", T), ("archivo", N), ("fecha_version", T), ("id_entidad", T), ("entidad", T), ("departamento", T),
                 ("provincia", T), ("nomenclatura", T), ("procedimiento", T), ("metodo", T), ("categoria", T),
                 ("publicado", T), ("inicio", T), ("fin", T), ("consulta_inicio", T), ("consulta_fin", T), ("moneda", T),
                 ("monto", N), ("monto_pen", N), ("presupuesto", N), ("tiene_proyecto", B), ("reservado", B),
                 ("n_participantes", N)],
    "item": [("ocid", T), ("archivo", N), ("id_item", T), ("cubso", T), ("cantidad", N), ("monto", N), ("moneda", T),
             ("estado", T), ("estado_ocds", T)],
    "documento": [("ocid", T), ("archivo", N), ("tipo", T), ("publicado", T), ("modificado", T)],
    "adjudicacion": [("ocid", T), ("archivo", N), ("fecha", T), ("id_proveedor", T), ("tipo_proveedor", T),
                     ("id_items", pa.list_(T))],
    "texto": [("ocid", T), ("archivo", N), ("objeto", T)],
}


def hora(texto):
    """'2026-01-29T15:23:00-05:00' -> hora de Lima sin zona."""
    return texto[:19] if texto else None


def filas(d, archivo, clave):
    """Un proceso del registro -> filas de cada tabla."""
    t = d.get("tender") or {}
    ocid = d["ocid"]
    quien = next((p for p in d.get("parties", []) if "buyer" in p.get("roles", [])), {})
    lugar, valor = quien.get("address") or {}, t.get("value") or {}
    plazo, consulta = t.get("tenderPeriod") or {}, t.get("enquiryPeriod") or {}
    presupuesto = (d.get("planning") or {}).get("budget") or {}
    yield "registro", (
        ocid, archivo, d.get("date"), (d.get("buyer") or {}).get("id"), quien.get("name"), lugar.get("department"),
        lugar.get("region"), t.get("title"), t.get("procurementMethodDetails"), t.get("procurementMethod"),
        t.get("mainProcurementCategory"), hora(t.get("datePublished")), hora(plazo.get("startDate")),
        hora(plazo.get("endDate")), hora(consulta.get("startDate")), hora(consulta.get("endDate")), valor.get("currency"),
        valor.get("amount"), valor.get("amount_PEN"), (presupuesto.get("amount") or {}).get("amount"),
        bool(presupuesto.get("projectID")), t.get("hasTenderInformationProtectedByLaw"), t.get("numberOfTenderers"))
    yield "texto", (ocid, archivo, t.get("description"))
    for i in t.get("items", []):
        v = i.get("totalValue") or {}
        yield "item", (ocid, archivo, str(i.get("id")), (i.get("classification") or {}).get("id"), i.get("quantity"),
                       v.get("amount"), v.get("currency"), i.get("statusDetails"), i.get("status"))
    for x in t.get("documents", []):
        yield "documento", (ocid, archivo, x.get("documentType"), hora(x.get("datePublished")), hora(x.get("dateModified")))
    for a in d.get("awards", []):
        ids = [str(i.get("id")) for i in a.get("items", [])]
        for s in a.get("suppliers") or [{}]:
            _, codigo, tipo, _ = fase1.seudonimo(clave, s["id"]) if s.get("id") else (None, None, None, None)
            yield "adjudicacion", (ocid, archivo, hora(a.get("date")), codigo, tipo, ids)


def main():
    clave = fase1.clave()
    nueva = BASE.with_suffix(".nueva")
    nueva.unlink(missing_ok=True)
    con = duckdb.connect(str(nueva))
    esquemas = {k: pa.schema([(a, b) for a, b in v]) for k, v in ESQUEMA.items()}
    for k, e in esquemas.items():
        con.register("vacia", e.empty_table())
        con.execute(f"CREATE TABLE {k} AS SELECT * FROM vacia")
    lote = {k: [] for k in ESQUEMA}

    def volcar(k):
        if lote[k]:
            columnas = zip(*lote[k], strict=True)
            con.register("trozo", pa.table([pa.array(x, f.type) for x, f in zip(columnas, esquemas[k], strict=True)],
                                           schema=esquemas[k]))
            con.execute(f"INSERT INTO {k} SELECT * FROM trozo")
            lote[k].clear()

    for archivo, ruta in FUENTES.items():
        with gzip.open(ruta, "rt", encoding="utf-8", newline="\n") as f:
            for linea in f:
                if linea.strip():
                    for k, fila in filas(json.loads(linea), archivo, clave):
                        lote[k].append(fila)
                        if len(lote[k]) >= 50_000:
                            volcar(k)
    for k in ESQUEMA:
        volcar(k)
        print(f"{k:<14}{con.execute(f'SELECT count(*) FROM {k}').fetchall()[0][0]:>10,}")
    con.close()
    nueva.replace(BASE)


if __name__ == "__main__":
    main()
