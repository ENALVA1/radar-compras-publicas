"""Un mini mundo INVENTADO: 5 procesos que recorren el pipeline completo.

Ninguna persona, empresa ni RUC es real. No usa data/ ni la clave de .secretos.
"""
import gzip
import importlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import config

EMPRESA = "20" + "0" * 8 + "1"      # digito verificador correcto
PERSONA = "10" + "5" * 8 + "1"
CONSORCIO = "1234567"
NOMBRE_PERSONA = "PRUEBAPATERNO PRUEBAMATERNO FULANITO INVENTADO"


def pen(x):
    return {"amount": x, "currency": "PEN"}


def proceso(n, ganador=None, nombre=None, descripcion="COMPRA DE PAPEL", inicio="2026-03-05", publicado="2026-03-04",
            estado="CONTRATADO", monto=100.0, moneda="PEN", contratos=(), firma="2026-03-20"):
    ocid = f"ocds-prueba-{n}"
    p = {
        "ocid": ocid, "date": "2026-04-01T00:00:00-05:00", "buyer": {"id": "PE-CONSUCODE-1", "name": "ENTIDAD FICTICIA"},
        "parties": [{"id": "PE-CONSUCODE-1", "name": "ENTIDAD FICTICIA", "roles": ["buyer"],
                     "address": {"department": "LIMA", "region": "LIMA", "locality": "LIMA"},
                     "additionalIdentifiers": [{"id": EMPRESA}]}],
        "tender": {
            "id": str(n), "title": f"PRUEBA-{n}", "description": descripcion, "datePublished": f"{publicado}T10:00:00-05:00",
            "procurementMethodDetails": "Licitación Pública", "procurementMethod": "open",
            "mainProcurementCategory": "goods",
            "value": {"amount": monto, "currency": moneda, "amount_PEN": monto if moneda == "PEN" else monto * 4},
            "items": [{"id": "1", "position": "1", "description": descripcion, "quantity": 1.0, "statusDetails": estado,
                       "status": "complete", "classification": {"id": "123", "description": "PAPEL"},
                       "unit": {"name": "UNIDAD"}, "totalValue": {"amount": monto, "currency": moneda}}]}}
    if inicio:
        p["tender"]["tenderPeriod"] = {"startDate": f"{inicio}T00:00:00-05:00", "endDate": f"{inicio}T00:00:00-05:00"}
    if ganador:
        valor = {"amount": monto, "currency": moneda}
        if moneda != "PEN":
            valor["exchangeRates"] = [{"rate": 4.0, "currency": "PEN"}]
        id_adj = f"{n}-{ganador}"
        p["parties"].append({"id": f"PE-RUC-{ganador}", "name": nombre, "roles": ["supplier"]})
        p["awards"] = [{"id": id_adj, "date": "2026-03-15T00:00:00-05:00", "value": valor,
                        "suppliers": [{"id": f"PE-RUC-{ganador}", "name": nombre}],
                        "items": [{"id": "1", "totalValue": {"amount": monto, "currency": moneda}}]}]
        p["contracts"] = [{"id": f"c{n}-{j}", "awardID": id_adj, "dateSigned": f"{firma}T00:00:00-05:00",
                           "period": {"startDate": "2026-03-21T00:00:00-05:00", "endDate": "2026-06-21T00:00:00-05:00"},
                           "value": {**valor, "amount": x}} for j, x in enumerate(contratos)]
    return p


@pytest.fixture
def mundo(tmp_path, monkeypatch):
    """Carpeta temporal con la misma forma que data/. Devuelve una funcion que corre el pipeline."""
    for nombre, ruta in {
        "RAW": "raw", "PROCESADO": "p", "BRONCE": "p/bronce", "BASE": "p/radar.duckdb",
        "CANDIDATA": "p/candidata.duckdb", "CONTROLES": "p/controles.json",
        "NUBE": "nube", "TABLERO": "tablero", "CLAVE": "secreto/hmac.key",
        "MANIFIESTO": "manifiesto.json",
    }.items():
        monkeypatch.setattr(config, nombre, tmp_path / ruta)
    monkeypatch.setattr(config, "LIMITES", {"threads": 2})
    config.RAW.mkdir()
    config.MANIFIESTO.write_text(json.dumps(
        {"oece_registro_2026.jsonl.gz": {"modificado_en_origen": "Fri, 01 May 2026 12:00:00 GMT"}}))

    def correr(procesos):
        with gzip.open(config.RAW / "oece_registro_2026.jsonl.gz", "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(p, ensure_ascii=False) + "\n" for p in procesos)
        importlib.import_module("02_bronce").main()
        importlib.import_module("03_plata_oro").main()
    return correr


@pytest.fixture
def procesos():
    return [
        proceso(1, EMPRESA, "EMPRESA FICTICIA S.A.C.", contratos=(60.0, 40.0)),      # dos contratos
        proceso(2, PERSONA, NOMBRE_PERSONA, monto=10.0, moneda="USD",
                descripcion="SERVICIO DE FULANITO INVENTADO PRUEBAPATERNO PRUEBAMATERNO"),
        proceso(3, CONSORCIO, "CONSORCIO FICTICIO", monto=500.0),
        proceso(4, estado="DESIERTO", monto=0.0, inicio=None, publicado="2026-05-02"),
        proceso(5, inicio="2025-12-31", publicado="2025-12-30"),                       # no es de 2026
    ]
