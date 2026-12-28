"""Pruebas del codigo con datos INVENTADOS (no necesitan la base)."""
import hashlib
import importlib
import json
import zipfile

import pytest
from conftest import EMPRESA, PERSONA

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


def test_lector_portal_acepta_hash_correcto(zip_portal):
    ruta, sha, h = zip_portal
    sha.write_text(h)
    [(proceso, texto)] = bronce.leer_portal(ruta)
    assert json.loads(texto) == proceso and bronce.mes_origen(proceso) == ("2026-03", "inicio_convocatoria")


def test_lector_portal_rechaza_hash_incorrecto(zip_portal):
    ruta, sha, _ = zip_portal
    sha.write_text("0" * 64)
    with pytest.raises(SystemExit):
        list(bronce.leer_portal(ruta))


def test_seudonimos():
    a, b = b"a" * 32, b"b" * 32
    persona, empresa = f"PE-RUC-{PERSONA}", f"PE-RUC-{EMPRESA}"
    assert plata.seudonimo(a, persona) == plata.seudonimo(a, persona) != plata.seudonimo(b, persona)
    assert PERSONA[2:10] not in plata.seudonimo(a, persona)[1]
    assert plata.seudonimo(a, empresa)[1:] == (f"RUC-{EMPRESA}", "empresa", EMPRESA)
    assert plata.clasificar("PE-RUC-1234567")[0] == "consorcio"
    assert plata.clasificar("PE-RUC-L0000")[0] == "otro"


@pytest.mark.parametrize("malas,original,estado", [(0, 0, "pasa"), (5, 5, "advertencia"), (5, 4, "error"), (0, 3, "error")])
def test_severidad(malas, original, estado):
    """Solo es advertencia lo que se demuestra que ya venia en la fuente."""
    assert importlib.import_module("04_controles").clasificar(malas, original) == estado
