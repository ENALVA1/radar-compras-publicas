"""Cuenta cada incoherencia directamente en los archivos originales descargados.

Es a proposito INDEPENDIENTE del pipeline: solo biblioteca estandar, sin DuckDB,
sin SQL y sin bronce. Aplica las reglas al JSON tal como se publico.
  * mismo numero que en nuestras tablas -> la incoherencia ya venia en la fuente
  * numero distinto                     -> hay un error nuestro
"""
import gzip
import json
import sys
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as c

MAXIMO = 1e10            # 10 mil millones de soles


def dia(texto):
    return texto[:10] if texto else None


def mas_diez_anios(inicio, fin):
    a = date.fromisoformat(inicio)
    try:
        limite = a.replace(year=a.year + 10)
    except ValueError:                       # 29 de febrero
        limite = a.replace(year=a.year + 10, day=28)
    return date.fromisoformat(fin) > limite


def en_soles(valor):
    monto = valor.get("amount") or 0
    if valor.get("currency") == "PEN":
        return monto
    tasas = valor.get("exchangeRates") or [{}]
    return monto * tasas[0].get("rate", 0) if tasas[0].get("currency") == "PEN" else 0


def ruc_invalido(ruc):
    suma = sum(int(x) * y for x, y in zip(ruc, (5, 4, 3, 2, 7, 6, 5, 4, 3, 2), strict=False))
    return (11 - suma % 11) % 10 != int(ruc[10])


def revisar(p, base, corte):
    """Incoherencias de UN proceso; `base` es su fecha de convocatoria y `corte` la de recoleccion."""
    n = Counter()
    t = p["tender"]
    periodo, valor = t.get("tenderPeriod") or {}, t.get("value") or {}
    monto = valor.get("amount") or 0
    soles = monto if valor.get("currency") == "PEN" else valor.get("amount_PEN") or 0
    n["nulos_procesos_procedimiento"] = not t.get("procurementMethodDetails")
    n["nulos_procesos_monto"] = monto == 0
    n["monto_sin_tipo_cambio"] = monto != 0 and not soles
    n["montos_procesos"] = not 0 <= soles <= MAXIMO
    n["convocatoria_orden"] = bool(periodo.get("endDate") and periodo.get("startDate")
                                   and dia(periodo["endDate"]) < dia(periodo["startDate"]))
    suma, ids_items = 0, set()
    for i in t.get("items", []):
        ids_items.add(i["id"])
        n["nulos_items_estado"] += i.get("statusDetails") is None
        n["nulos_items_cubso"] += (i.get("classification") or {}).get("id") is None
        suma += (i.get("totalValue") or {}).get("amount") or 0
    n["suma_items"] = abs(suma - monto) > 1
    ids, veces = set(), Counter()
    for a in p.get("awards", []):
        ids.add(a["id"])
        v = a.get("value") or {}
        n["montos_adjudicaciones"] += not v.get("amount") or v["amount"] < 0 or en_soles(v) > MAXIMO
        n["adjudicacion_antes"] += bool(a.get("date")) and dia(a["date"]) < base
        for i in a.get("items", []):
            veces[i["id"]] += 1
            n["adjudicacion_item_huerfano"] += i["id"] not in ids_items
    n["item_en_varias_adjudicaciones"] = sum(v > 1 for v in veces.values())
    for k in p.get("contracts", []):
        n["contrato_huerfano"] += k.get("awardID") not in ids
        v, firma, per = k.get("value") or {}, dia(k.get("dateSigned")), k.get("period") or {}
        n["montos_contratos"] += not v.get("amount") or v["amount"] < 0 or en_soles(v) > MAXIMO
        n["contrato_antes"] += bool(firma) and firma < base
        n["contrato_firma_futura"] += bool(firma) and firma > corte
        if per.get("startDate") and per.get("endDate"):
            n["contrato_orden"] += dia(per["endDate"]) < dia(per["startDate"])
            n["contrato_duracion"] += mas_diez_anios(dia(per["startDate"]), dia(per["endDate"]))
    return n


def procesos():
    for ruta in sorted(c.RAW.glob("oece_registro_*.jsonl.gz")):
        with gzip.open(ruta, "rt", encoding="utf-8") as f:
            for linea in f:
                yield json.loads(linea)
    for ruta in sorted(c.RAW.glob("*_seace_v3_json.zip")):
        with zipfile.ZipFile(ruta) as z:
            for r in json.loads(z.read(z.namelist()[0]))["records"]:
                yield r["compiledRelease"]


def contar():
    por_proceso, rucs = {}, set()
    corte = c.fecha_recoleccion().isoformat()
    for p in procesos():
        t = p["tender"]
        base = dia((t.get("tenderPeriod") or {}).get("startDate")) or dia(t.get("datePublished"))
        if not base or base[:4] != str(c.ANIO):
            continue
        previo = por_proceso.get(p["ocid"])
        if previo and previo[0] >= p["date"]:
            continue
        por_proceso[p["ocid"]] = (p["date"], revisar(p, base, corte))
        for a in p.get("awards", []):
            for s in a.get("suppliers", []):
                ruc = s["id"].removeprefix("PE-RUC-")
                if len(ruc) == 11 and ruc.isdigit() and ruc.startswith("20"):
                    rucs.add(ruc)
    total = Counter()
    for _, n in por_proceso.values():
        for clave, valor in n.items():
            total[clave] += int(valor)
    total["ruc_digito"] = sum(map(ruc_invalido, rucs))
    return dict(total)


if __name__ == "__main__":
    for clave, valor in sorted(contar().items(), key=lambda x: -x[1]):
        print(f"{clave:<32}{valor:>8,}")
