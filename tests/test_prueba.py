"""El candado de la prueba, con datos inventados: se abre una vez, con el modelo congelado, y no antes."""
import importlib
import json

import pytest
from sklearn.decomposition import TruncatedSVD as SVD
from test_aprender import compras_variadas

import aprender  # isort: skip

prueba = importlib.import_module("08_prueba")


@pytest.fixture
def candado(tmp_path, monkeypatch):
    """Archivos en una carpeta temporal y, como periodo de prueba, el de las compras inventadas."""
    for n in ("CONGELADO", "ABIERTA", "RESULTADO"):
        monkeypatch.setattr(prueba, n, tmp_path / f"{n}.json")
    monkeypatch.setattr(prueba, "PRUEBA", ("2026-03-01", "2026-04-30"))
    monkeypatch.setattr(prueba, "VECES", 40)
    monkeypatch.setattr(prueba, "LARGAS", ("Licitación Pública",))
    monkeypatch.setattr(aprender, "TruncatedSVD", lambda n, random_state: SVD(2, random_state=random_state))
    # De las 60 evaluadas: 20 son largas y 6 siguen abiertas
    return compras_variadas("""UPDATE convocatoria SET procedimiento = 'Licitación Pública' WHERE dia >= DATE '2026-03-21';
        UPDATE convocatoria SET estado = 'abierta', dia_conocido = NULL WHERE dia IN (DATE '2026-03-05', DATE '2026-03-10',
        DATE '2026-03-25')""")


def test_se_abre_una_sola_vez(candado):
    with pytest.raises(SystemExit, match="Primero"):
        prueba.abrir(candado)
    prueba.congelar(candado)
    assert not prueba.RESULTADO.exists() and not prueba.ABIERTA.exists()
    prueba.abrir(candado)
    r = json.loads(prueba.RESULTADO.read_text(encoding="utf-8"))
    assert (r["total"]["convocatorias"], r["cortas"]["convocatorias"], r["largas"]["convocatorias"]) == (54, 36, 18)
    assert r["un_item"]["convocatorias"] == 54
    assert r["abiertas"]["total"] == 6 and r["abiertas"]["largas"] == 2
    extremos = r["abiertas"]["extremos"]
    assert extremos["todas desiertas"]["total"]["calibracion"] > extremos["ninguna desierta"]["total"]["calibracion"]
    with pytest.raises(SystemExit, match="una vez"):
        prueba.abrir(candado)
    with pytest.raises(SystemExit, match="ya se abrio"):
        prueba.congelar(candado)


def test_no_se_abre_si_cambia_el_modelo_o_los_datos(candado, monkeypatch):
    prueba.congelar(candado)
    with monkeypatch.context() as otro:
        otro.setattr(aprender, "SUAVE", 5)
        otro.setitem(aprender.NUMEROS["historial"], "tasa_entidad", aprender.relativa("entidad"))
        with pytest.raises(SystemExit, match="Algo cambio"):
            prueba.abrir(candado)
    candado.execute("UPDATE convocatoria SET n_items = 9 WHERE dia = DATE '2026-03-07'")
    with pytest.raises(SystemExit, match="Algo cambio"):
        prueba.abrir(candado)
    assert not prueba.ABIERTA.exists()  # ni siquiera se marco como abierta


def test_si_se_corta_solo_sigue_el_mismo_modelo(candado):
    prueba.congelar(candado)
    prueba.escribir(prueba.ABIERTA, {"congelado": "otro modelo"})
    with pytest.raises(SystemExit, match="otro modelo"):
        prueba.abrir(candado)


def test_congelar_no_depende_de_los_resultados(candado):
    prueba.congelar(candado)
    antes = prueba.CONGELADO.read_bytes()
    candado.execute("""UPDATE convocatoria SET estado = 'desierta', n_participantes = 0
                       WHERE dia >= DATE '2026-03-01' AND estado <> 'abierta'""")
    prueba.congelar(candado)
    assert prueba.CONGELADO.read_bytes() == antes


def test_condiciones_del_criterio():
    bien = {"dif_precision": [0.06, 0.01, 0.1], "dif_pr_auc": [0.05, 0.01, 0.1], "modelo": {"calibracion": [1.0, 0.9, 1.1]}}
    meses = {"2026-05": {"modelo": 0.4, "regla": 0.3}, "2026-06": {"modelo": 0.4, "regla": 0.3}}
    assert all(prueba.condiciones(bien, meses).values())
    for cambio in ({"dif_precision": [0.049, 0.01, 0.1]}, {"dif_precision": [0.06, -0.01, 0.1]},
                   {"dif_pr_auc": [0.05, 0, 0.1]}, {"modelo": {"calibracion": [0.89, 0.8, 1]}}):
        assert sum(prueba.condiciones({**bien, **cambio}, meses).values()) == 3
    assert sum(prueba.condiciones(bien, {**meses, "2026-06": {"modelo": 0.3, "regla": 0.3}}).values()) == 3
    largas = {"modelo": {"calibracion": [0.79, 0, 0], "pr_auc": [0.3, 0, 0]}, "mejor_regla_aqui": {"pr_auc": 0.2}}
    assert not prueba.sirve_en_largas(largas)
    largas["modelo"]["calibracion"][0] = 0.8
    assert prueba.sirve_en_largas(largas)
    largas["mejor_regla_aqui"]["pr_auc"] = 0.3
    assert not prueba.sirve_en_largas(largas)
