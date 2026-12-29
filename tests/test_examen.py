"""El examen final de punta a punta, con archivos inventados que tienen el formato del portal."""
import copy
import hashlib
import importlib
import json
import zipfile
from datetime import date, timedelta

import numpy as np
import pytest
from sklearn.decomposition import TruncatedSVD as SVD
from test_modelo import CLAVE, construir, proceso

import aprender  # isort: skip

examen = importlib.import_module("09_examen")


def compras():
    """300 para aprender y 80 del examen. De esas, las 40 ultimas siguen abiertas en la primera copia."""
    casos = []
    for i in range(380):
        dia = date(2026, 1, 1) + timedelta(days=i % 60)
        if i >= 300:
            dia = date(2026, 8, 3) + timedelta(days=(i - 300) * 60 // 79)
        mal = i % 3 == 0 and i % 5 < 3
        estado = "CONVOCADO" if i >= 340 else "DESIERTO" if mal else "CONTRATADO"
        casos.append(proceso(i, f"P{i}-1", dia, estado, aviso=None if i >= 340 else dia + timedelta(days=15),
                             entidad=f"E{i % 9}", version="2026-10-04", participantes=3,
                             procedimiento="Licitación Pública" if i % 4 == 0 else "Subasta Inversa Electrónica"))
        casos[-1]["tender"]["description"] = "ejecucion de obra" if i % 3 == 0 else "compra de alimentos"
        casos[-1]["tender"]["tenderPeriod"] = {"startDate": f"{dia}T00:00:00-05:00"}
    return casos


def portal(carpeta, casos):
    """Un zip por mes con records[].compiledRelease y, al lado, el SHA-256 del JSON sin comprimir."""
    carpeta.mkdir(exist_ok=True)
    for mes in examen.ARCHIVOS_MINIMOS:
        paquete = json.dumps({"records": [{"ocid": p["ocid"], "compiledRelease": p} for p in casos
                                          if p["tender"]["tenderPeriod"]["startDate"].startswith(mes)]}).encode()
        with zipfile.ZipFile(carpeta / f"{mes}_seace_v3_json.zip", "w") as z:
            z.writestr(f"{mes}.json", paquete)
        (carpeta / f"{mes}_seace_v3.sha").write_text(hashlib.sha256(paquete).hexdigest())


@pytest.fixture
def mundo(tmp_path, monkeypatch):
    for n in ("PREDICHO", "COHORTE", "SIN_RESOLVER", "CONGELADO", "ARCHIVOS", "ABIERTO", "COPIAS", "RESULTADO"):
        monkeypatch.setattr(examen, n, tmp_path / n)
    monkeypatch.setattr(examen, "PORTAL", tmp_path / "examen")
    monkeypatch.setattr(examen.prueba, "VECES", 40)
    monkeypatch.setattr(examen.base.fase1, "clave", lambda: CLAVE)
    monkeypatch.setattr(aprender, "TruncatedSVD", lambda n, random_state: SVD(2, random_state=random_state))
    casos = compras()
    con = construir(casos)
    for ruta, filtro in ((examen.COHORTE, "dia >= DATE '2026-08-01'"), (examen.SIN_RESOLVER, "estado = 'abierta'")):
        examen.armar.reservar(con, ruta, filtro)
    # Segunda copia, meses despues: las abiertas se resuelven, una se anula, una sigue abierta y una desaparece
    despues = copy.deepcopy(casos[300:])
    for i, p in enumerate(despues, 300):
        final = {350: "NULO", 351: "CONVOCADO"}.get(i, "DESIERTO" if i % 3 == 0 and i % 5 < 3 else "CONTRATADO")
        p["tender"]["items"][0] |= {"statusDetails": final, "status": "active" if final == "CONVOCADO" else "complete"}
    despues[60]["tender"]["description"] = "otra descripcion"
    despues[61]["tender"]["items"].append({**despues[61]["tender"]["items"][0], "id": "9999"})
    del despues[52]
    return con, despues


def test_de_punta_a_punta(mundo):
    con, despues = mundo
    with pytest.raises(SystemExit, match="Primero hay que congelar"):
        examen.recibir(con)
    examen.congelar(con)
    with pytest.raises(SystemExit, match="Faltan archivos"):
        examen.recibir(con)
    portal(examen.PORTAL, despues)
    with pytest.raises(SystemExit, match="Primero hay que recibir"):
        examen.abrir(con)
    examen.recibir(con)
    r = json.loads(examen.COPIAS.read_text(encoding="utf-8"))
    assert (r["cohorte"], r["aparecen"], r["abiertas"], r["abiertas_que_aparecen"]) == (80, 79, 40, 39)
    assert {n: x[0] for n, x in r["cambio_por_dato"].items() if x[0]} == {"n_items": 1, "descripcion": 1}
    assert not {"estado", "desierta", "estados"} & set(r)
    with pytest.raises(SystemExit, match="Ya se recibieron"):
        examen.congelar(con)
    examen.abrir(con)
    r = json.loads(examen.RESULTADO.read_text(encoding="utf-8"))
    malas = sum(i % 3 == 0 and i % 5 < 3 and i not in (350, 351, 352) for i in range(300, 380))
    assert r["estados"]["cohorte"] == {"desierta": malas, "con proveedor": 77 - malas, "anulada": 1, "abierta": 1,
                                       "no aparece": 1}
    assert [r[k]["convocatorias"] for k in ("total", "cortas", "largas", "abiertas")] == [77, 58, 19, 37]
    assert r["total"]["tasa"] == round(malas / 77, 4) and set(r["meses"]) == set(examen.MESES)
    peor, mejor = (r["extremos"][k]["cohorte"]["calibracion"] for k in ("todas desiertas", "ninguna desierta"))
    assert peor > mejor
    with pytest.raises(SystemExit, match="una vez"):
        examen.abrir(con)


def test_el_candado(mundo):
    con, despues = mundo
    examen.congelar(con)
    portal(examen.PORTAL, despues)
    examen.recibir(con)
    # Cambiar una prediccion o un archivo impide abrir
    bien = examen.PREDICHO.read_bytes()
    examen.PREDICHO.write_bytes(bien.replace(b"0.", b"0.9", 1))
    with pytest.raises(SystemExit, match="Algo cambio"):
        examen.abrir(con)
    examen.PREDICHO.write_bytes(bien)
    portal(examen.PORTAL, despues[:-1])
    for paso in (examen.recibir, examen.abrir):
        with pytest.raises(SystemExit, match="no son los que se anotaron"):
            paso(con)
    assert not examen.ABIERTO.exists()


def test_no_se_abre_si_faltan_muchas(mundo):
    con, despues = mundo
    examen.congelar(con)
    portal(examen.PORTAL, despues[:70])
    examen.recibir(con)
    with pytest.raises(SystemExit, match="95 %"):
        examen.abrir(con)
    assert not examen.ABIERTO.exists()


def test_las_predicciones_no_dependen_de_los_resultados(mundo):
    con, _ = mundo
    examen.congelar(con)
    antes = examen.PREDICHO.read_bytes(), examen.CONGELADO.read_bytes()
    con.execute("UPDATE convocatoria SET estado = 'anulada', n_participantes = 0 WHERE dia >= DATE '2026-08-01'")
    examen.congelar(con)
    assert (examen.PREDICHO.read_bytes(), examen.CONGELADO.read_bytes()) == antes


def test_evalua_igual_que_la_prueba(mundo, monkeypatch):
    """Con los mismos riesgos y resultados, da lo mismo que modelo/08_prueba.py, que ya se reviso."""
    con, _ = mundo
    examen.congelar(con)
    con.execute("""UPDATE convocatoria SET estado = CASE WHEN id < 'prueba-350' THEN 'desierta' ELSE 'con proveedor' END
                   WHERE estado = 'abierta' AND id NOT IN ('prueba-345', 'prueba-360')""")
    filas = examen.leer_csv(examen.PREDICHO)
    estados = {f[:2]: f[2] for f in con.execute("SELECT id_entidad, nomenclatura, estado FROM convocatoria").fetchall()}
    mio = examen.evaluar(filas, estados, {examen.llave(f) for f in examen.leer_csv(examen.SIN_RESOLVER)})
    riesgo = np.array([float(f["modelo"]) for f in filas])
    otro = examen.prueba.evaluar(con, riesgo, examen.ENTRENA, examen.EXAMEN)
    for k in ("total", "cortas", "largas", "un_item"):
        assert mio[k] == otro[k]
    assert mio["extremos"]["todas desiertas"]["cohorte"] == otro["abiertas"]["extremos"]["todas desiertas"]["total"]
