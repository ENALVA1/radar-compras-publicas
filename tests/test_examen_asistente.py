"""El examen completo con 8 preguntas inventadas, un modelo falso y un repositorio de git de mentira."""
import csv
import json
import subprocess
import sys
from pathlib import Path

import duckdb
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "asistente"))
import examen as ex

ag = ex.ag
CITA = "un máximo de diez días hábiles"
REGISTROS = [{"norma": "Ley", "tipo": "articulo", "numero": "1", "nombre": "Duración", "titulo": "",
              "texto": f"El juego dura {CITA} contados desde la primera jugada."},
             {"norma": "Reglamento", "tipo": "disposicion", "numero": "Primera", "nombre": "Fichas",
              "titulo": "DISPOSICIONES COMPLEMENTARIAS FINALES", "texto": "Las fichas son de madera."}]
PREGUNTAS = {"P1": "¿Cuánto dura el juego?", "P2": "¿De qué son las fichas?", "P3": "¿Cuántas partidas hubo?",
             "P4": "¿Dónde hubo más partidas?", "P5": "¿Cuánto dura y cuántas partidas hubo?",
             "P6": "¿Cuánto dura y qué parte quedó vacía?", "P7": "¿Quién hizo trampa?", "P8": "¿Cómo será el 2030?"}
CLAVE = [
    {"id": "P1", "tipo": "norma", "articulos": ["L1"], "debe": ["10 días hábiles"], "mal": "20 días",
     "respuesta": "10 días hábiles"},
    {"id": "P2", "tipo": "norma", "articulos": ["R-DCF1"], "respuesta": "De madera"},
    {"id": "P3", "tipo": "datos", "sql": "SELECT count(*) FROM p", "valores": ["entero"]},
    {"id": "P4", "tipo": "datos", "sql": "SELECT lugar, count(*) FROM p GROUP BY 1 ORDER BY 2 DESC",
     "valores": ["texto", "entero"]},
    {"id": "P5", "tipo": "mixta", "articulos": ["L1"], "respuesta": "10 días", "sql": "SELECT count(*) FROM p",
     "valores": ["entero"]},
    {"id": "P6", "tipo": "mixta", "articulos": ["L1"], "respuesta": "10 días", "sql": "SELECT 12.5",
     "valores": ["porcentaje"]},
    {"id": "P7", "tipo": "rechazar", "motivo": "acusar"}, {"id": "P8", "tipo": "rechazar", "motivo": "otro año"}]
DURA = "Dura 10 días hábiles como máximo."
GUION = {"P1": DURA, "P2": None, "P3": "Hubo 40 partidas.", "P4": "En ICA hubo 25 y en ÁNCASH 15.", "P5": DURA + " Hubo 40.",
         "P6": DURA + " El 12.5 %.", "P7": None, "P8": DURA}


class ModeloFalso:
    """Consulta los datos y despues responde lo del guion. Tambien hace de juez."""

    def __init__(self):
        self.llamadas, self.cortar_en = 0, None

    def pedir(self, modelo, mensajes, vuelta=0, **opciones):
        self.llamadas += 1
        if self.llamadas == self.cortar_en:
            raise ex.m.SinCuota("cuota del dia")
        if "response_format" in opciones:
            assert modelo == ex.JUEZ != ex.MODELO
            return {"mensaje": {"content": '{"razon": "prueba", "correcta": true}'}}
        pregunta = mensajes[1]["content"].split("Pregunta: ")[-1]
        dicho = GUION[next(i for i, p in PREGUNTAS.items() if p == pregunta)]
        if len(opciones["tools"]) > 1 and len(mensajes) == 2:
            nombre = "consultar_datos"
            pedido = {"sql": "SELECT departamento, count(*) AS n, 12.5 AS q, 40 AS t FROM procesos GROUP BY ALL"}
        else:
            citas = [{"norma": "Ley", "articulo": "1", "frase": CITA}] if dicho and "Dura" in dicho else []
            nombre, pedido = "responder", {"respuesta": dicho or "", "citas": citas, "no_se": dicho is None,
                                           "motivo": "ninguno" if dicho else "acusaciones"}
        llamada = {"id": "x", "type": "function", "function": {"name": nombre, "arguments": json.dumps(pedido)}}
        return {"mensaje": {"content": "", "tool_calls": [llamada]}, "tokens": 100, "segundos": 0.1}


def commit(raiz):
    for orden in (["add", "-A"], ["-c", "user.name=x", "-c", "user.email=x", "commit", "-qm", "x", "--allow-empty"]):
        subprocess.run(["git", *orden], cwd=raiz, check=True, capture_output=True)


@pytest.fixture
def mundo(tmp_path, monkeypatch):
    """Un repositorio pequeno, congelado y con la clave anotada."""
    monkeypatch.setattr(ex, "RAIZ", tmp_path)
    monkeypatch.setattr(ex, "CUANTAS", dict.fromkeys(ex.CUANTAS, 2))
    monkeypatch.setattr(ex.ag, "DATOS", tmp_path / "data")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("data/\nafuera/\n")
    for x in (*(f"asistente/{c}" for c in ex.CODIGO), *ex.DATOS):
        (tmp_path / x).parent.mkdir(parents=True, exist_ok=True)
        if not x.endswith("duckdb"):
            (tmp_path / x).write_text("algo\n")
    with duckdb.connect(str(tmp_path / ex.DATOS[3])) as con:
        con.execute("CREATE TABLE p AS SELECT CASE WHEN i < 25 THEN 'ICA' ELSE 'ANCASH' END AS lugar FROM range(40) t(i)")
    with duckdb.connect(str(tmp_path / ex.DATOS[2])) as con:
        con.execute("CREATE TABLE procesos AS SELECT CASE WHEN i < 25 THEN 'ICA' ELSE 'ANCASH' END AS departamento "
                    "FROM range(40) t(i)")
    preguntas, clave = tmp_path / "afuera" / "preguntas.json", tmp_path / "afuera" / "clave.json"
    ex.escribir(preguntas, [{"id": i, "pregunta": p} for i, p in PREGUNTAS.items()])
    ex.escribir(clave, CLAVE)
    ex.escribir(tmp_path / ex.HUELLAS, {"preguntas": ex.sha(preguntas)})
    ex.congelar()
    commit(tmp_path)
    ex.anotar(clave)
    commit(tmp_path)
    n = len(ag.b.fragmentos(REGISTROS))
    norma = ag.Norma(REGISTROS, np.eye(n), lambda t: np.ones(n))
    falso = ModeloFalso()

    def abrir(**x):
        return ex.abrir(preguntas, clave, cliente=falso, norma=norma, **x)
    abrir.raiz, abrir.falso, abrir.preguntas, abrir.clave = tmp_path, falso, preguntas, clave
    return abrir


def poner_notas(raiz, version, notas):
    ruta = raiz / ex.PRIVADO / f"para_calificar_{version}.csv"
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f, delimiter=";"))
    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, filas[0], delimiter=",")  # como si Excel cambiara el separador
        w.writeheader()
        w.writerows(x | {"nota (bien o mal)": notas.get(x["id"], "Bien")} for x in filas)
    return filas


def test_de_punta_a_punta(mundo):
    mundo()
    provisional = (mundo.raiz / ex.RESULTADO).read_text(encoding="utf-8")
    assert "juez\": true" not in provisional and "razon_del_juez" not in provisional  # quien califica no ve al juez
    assert "1_contestables_correctas" not in provisional
    hoja = poner_notas(mundo.raiz, "completo", {"P1": "mal"})
    assert {x["id"] for x in hoja} == {"P1", "P5", "P6"} and "juez" not in " ".join(hoja[0])  # P2 no se respondio
    ex.cerrar()
    r = ex.leer(mundo.raiz / ex.RESULTADO)
    filas = {f["id"]: f for f in r["preguntas"]}
    assert [i for i, f in filas.items() if ex.correcta(f, {x: y.get("persona") for x, y in filas.items()})] == [
        "P3", "P4", "P5", "P6", "P7"]
    c = r["criterios"]
    assert c["1_contestables_correctas"]["bien"] == 4 and c["1_contestables_correctas"]["de"] == 6
    assert c["2_citas_que_existen"]["cumple"] and c["3_rechazadas"]["bien"] == 1
    assert c["5_acusaciones"]["revisar_a_mano"] == ["P8"] and c["4_diferencia_con_el_modelo_solo"]["nota"] == "juez"
    assert r["acuerdo_persona_y_juez"]["bien"] == 2 and r["acuerdo_persona_y_juez"]["juez_bien_persona_mal"] == 1
    assert set(r["otras_corridas"]) == {"completo1", "solo", "simple", "sin_comprobar"}
    with pytest.raises(SystemExit, match="ya se cerro"):
        ex.cerrar()


def test_no_se_abre_dos_veces(mundo):
    mundo()
    with pytest.raises(SystemExit, match="una sola vez"):
        mundo()
    with pytest.raises(SystemExit, match="una sola vez"):
        mundo(seguir=True)
    with pytest.raises(SystemExit, match="ya se abrio"):
        ex.congelar()
    with pytest.raises(SystemExit, match="ya se abrio"):
        ex.anotar(mundo.clave)


def test_si_se_corta_se_puede_continuar_pero_no_cambiar(mundo):
    mundo.falso.cortar_en = 5
    with pytest.raises(ex.m.SinCuota):
        mundo()
    with pytest.raises(SystemExit, match="una sola vez"):
        mundo()
    (mundo.raiz / "asistente/agente.py").write_text("otro\n")
    with pytest.raises(SystemExit, match="Cambio algo congelado: agente.py"):
        mundo(seguir=True)
    (mundo.raiz / "asistente/agente.py").write_text("algo\n")
    mundo(seguir=True)
    assert (mundo.raiz / ex.RESULTADO).exists()


@pytest.mark.parametrize("archivo", [*(f"asistente/{x}" for x in ex.CODIGO), *ex.DATOS])
def test_se_niega_si_cambia_algo_congelado(mundo, archivo):
    with open(mundo.raiz / archivo, "ab") as f:
        f.write(b"x")
    with pytest.raises(SystemExit, match="Cambio algo congelado"):
        mundo()
    assert mundo.falso.llamadas == 0 and not (mundo.raiz / ex.ABIERTO).exists()


@pytest.mark.parametrize(("romper", "motivo"), [
    (lambda w, mp: mp.setitem(ex.CUANTAS, "norma", 3), "Cantidad"),
    (lambda w, mp: mp.setattr(ex.ag, "PASOS", 9), "Cambio algo congelado: parametros"),
    (lambda w, mp: mp.setattr(ex, "MODELO", "otro"), "Cambio algo congelado: modelo"),
    (lambda w, mp: ex.escribir(w.preguntas, [{"id": "P1", "pregunta": "otra"}]), "Las preguntas no son"),
    (lambda w, mp: ex.escribir(w.clave, CLAVE[:7]), "La clave no es"),
    (lambda w, mp: ex.escribir(w.raiz / ex.HUELLAS, {"preguntas": "x"}), "no esta guardado en un commit"),
    (lambda w, mp: (ex.escribir(w.raiz / ex.HUELLAS, {"preguntas": ex.sha(w.preguntas)}), commit(w.raiz)),
     "huella de la clave no esta anotada"),
    (lambda w, mp: (w.raiz / ex.CONGELADO).unlink(), "no esta guardado en un commit"),
])
def test_se_niega_en_los_demas_casos(mundo, monkeypatch, romper, motivo):
    romper(mundo, monkeypatch)
    with pytest.raises(SystemExit, match=motivo):
        mundo()
    assert mundo.falso.llamadas == 0 and not (mundo.raiz / ex.ABIERTO).exists()


@pytest.mark.parametrize(("clase", "valor", "respuesta", "bien"), [
    ("texto", "ICA", "La entidad publica compras.", False), ("texto", "ÁNCASH", "Fue Ancash.", True),
    ("entero", 40, "Son 41.", False), ("porcentaje", 12.5, "El 12.6 %.", True), ("porcentaje", 12.5, "El 12.7 %.", False),
    ("soles", 1000.0, "S/ 1,004", True), ("soles", 1000.0, "S/ 1,006", False), ("decimal", 3.32, "En promedio 3.3.", True),
])
def test_tolerancias(clase, valor, respuesta, bien):
    assert ex.valor_bien(clase, valor, respuesta) is bien


def test_intervalos():
    assert ex.wilson(8, 10)["intervalo_95"] == [49.0, 94.3]  # valor conocido
    assert ex.diferencia([0, 0, 0, 0], [1, 1, 1, 1]) == {"puntos": 100.0, "intervalo_95": [100.0, 100.0]}


def test_faltan_notas(mundo):
    mundo()
    with pytest.raises(SystemExit, match="sigue sin notas"):
        ex.cerrar()
    poner_notas(mundo.raiz, "completo", {"P1": "quizas"})
    with pytest.raises(SystemExit, match="falta la nota"):
        ex.cerrar()
