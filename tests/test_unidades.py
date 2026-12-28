"""Pruebas del codigo con datos INVENTADOS (no necesitan la base)."""
import hashlib
import importlib
import json
import zipfile

import pytest

bronce = importlib.import_module("02_bronce")
plata = importlib.import_module("03_plata_oro")


@pytest.fixture
def zip_portal(tmp_path):
    datos = json.dumps({"records": [{"compiledRelease": {
        "ocid": "x-1", "tender": {"tenderPeriod": {"startDate": "2026-03-05T00:00:00-05:00"},
                                  "value": {"amount": 10.5}}}}]}).encode()
    ruta = tmp_path / "2026-03_seace_v3_json.zip"
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("2026-03_seace_v3.json", datos)
    return ruta, tmp_path / "2026-03_seace_v3.sha", hashlib.sha256(datos).hexdigest()


def test_lector_portal_acepta_hash_correcto(zip_portal, anotar):
    anotar("codigo", "El lector de los zip del portal acepta un hash correcto", 0, 1)
    ruta, sha, h = zip_portal
    sha.write_text(h)
    [(proceso, texto)] = bronce.leer_portal(ruta)
    assert json.loads(texto) == proceso and bronce.mes_origen(proceso) == ("2026-03", "inicio_convocatoria")


def test_lector_portal_rechaza_hash_incorrecto(zip_portal, anotar):
    anotar("codigo", "El lector de los zip del portal rechaza un hash incorrecto", 0, 1)
    ruta, sha, _ = zip_portal
    sha.write_text("0" * 64)
    with pytest.raises(SystemExit):
        list(bronce.leer_portal(ruta))


def test_seudonimos(anotar):
    anotar("codigo", "Seudónimos estables, dependientes de la clave y sin el número original", 0, 1)
    a, b = b"a" * 32, b"b" * 32
    persona = "PE-RUC-10000000001"
    assert plata.seudonimo(a, persona) == plata.seudonimo(a, persona) != plata.seudonimo(b, persona)
    assert "0000000" not in plata.seudonimo(a, persona)[1]
    assert plata.seudonimo(a, "PE-RUC-20000000001")[1:] == ("RUC-20000000001", "empresa", "20000000001")
    assert plata.clasificar("PE-RUC-1234567")[0] == "consorcio"
    assert plata.clasificar("PE-RUC-L0000000001")[0] == "otro"
