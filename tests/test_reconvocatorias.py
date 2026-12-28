"""Una compra que se convoca otra vez se cuenta una sola vez en la vista por compra."""
import importlib

import duckdb
import pytest
from conftest import proceso

import config

analisis = importlib.import_module("09_reconvocatorias")


def convocar(n, nomenclatura, estado):
    p = proceso(n, estado=estado)
    p["tender"]["title"] = nomenclatura
    p["tender"]["items"][0]["status"] = "active" if estado == "CONVOCADO" else "complete"
    return p


@pytest.fixture
def medidas(mundo):
    mundo([convocar(1, "LP-1-2026-X-1", "DESIERTO"), convocar(2, "LP-1-2026-X-2", "CONTRATADO"),   # se resolvio
           convocar(3, "LP-2-2026-X-1", "DESIERTO"),                                                # sin nueva convocatoria
           convocar(4, "LP-3-2026-X-1", "CONVOCADO"), convocar(5, "LP-3-2026-X-1", "CONTRATADO"),   # registrada dos veces
           convocar(6, "LP-4-2025-X-2", "DESIERTO")])                                               # la primera no esta
    with duckdb.connect(str(config.CANDIDATA)) as con:
        return analisis.medir(con)


def test_registros_convocatorias_y_compras(medidas):
    assert (medidas["registros"], medidas["convocatorias"], medidas["registros_posteriores"]) == (6, 5, 2)
    seguidas, primera, cerradas, final, desiertas, reconvocadas, resueltas = medidas["compra"]
    assert (seguidas, cerradas, desiertas, reconvocadas, resueltas) == (3, 3, 2, 1, 1)
    assert primera == pytest.approx(200 / 3) and final == pytest.approx(100 / 3)


def test_el_informe_se_redacta(medidas):
    assert "por\nconvocatoria, no por compra" in analisis.redactar(medidas)
