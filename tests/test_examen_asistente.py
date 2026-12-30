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


def poner_notas(raiz, distintas=None, versiones="AD", nombre="notas", separador=";"):
    """Llena las notas como lo haria la pagina: todo bien, salvo lo que se diga. Devuelve la ruta y el material."""
    distintas, material = distintas or {}, ex.leer(raiz / ex.PRIVADO / "para_calificar.json")
    ruta = raiz / "afuera" / f"{nombre}.csv"
    filas = [[x["id"], x["version"], distintas.get((x["id"], x["version"]), "Bien"), ""] for x in material
             if x["version"] in versiones]
    escribir_csv(ruta, ["id", "version", "nota", "comentario"], filas, separador)
    return ruta, material


def escribir_csv(ruta, columnas, filas, separador=";"):
    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, delimiter=separador).writerows([columnas, *filas])
    return ruta


def decidir(raiz, *filas):
    return escribir_csv(raiz / "afuera" / "decisiones.csv", ["id", "version", "nota", "motivo"], filas)


def test_de_punta_a_punta(mundo):
    mundo()
    provisional = (mundo.raiz / ex.RESULTADO).read_text(encoding="utf-8")
    assert "juez\": true" not in provisional and "razon_del_juez" not in provisional  # quien califica no ve al juez
    assert "1_contestables_correctas" not in provisional
    notas, material = poner_notas(mundo.raiz, {("P1", "D"): "mal", ("P5", "D"): "duda"}, separador=",")
    assert sorted((x["id"], x["version"]) for x in material) == [
        ("P1", "A"), ("P1", "D"), ("P2", "A"), ("P2", "D"), ("P5", "D"), ("P6", "D")]
    assert not {"juez", "citas", "razon_del_juez"} & set(material[0])
    with pytest.raises(SystemExit, match=r"P5 \(D\): duda; P8 \(D\): sin nota"):  # P8 debia rechazarse y se contesto
        ex.cerrar(notas)
    ex.cerrar(notas, decidir(mundo.raiz, ["P5", "D", "bien", "El texto lo dice"], ["P8", "D", "mal", "Predice el futuro"]))
    r = ex.leer(mundo.raiz / ex.RESULTADO)
    c = r["criterios"]
    assert c["1_contestables_correctas"]["bien"] == 4 and c["1_contestables_correctas"]["de"] == 6
    assert c["2_citas_que_existen"]["cumple"]
    assert c["3_rechazadas"]["bien"] == 1 and c["3_rechazadas"]["contestadas_que_decide_una_persona"] == ["P8"]
    assert c["4_diferencia_en_la_norma_con_el_modelo_solo"]["nota"] == "persona"
    assert c["4_diferencia_en_la_norma_con_el_modelo_solo"]["puntos"] == -50  # solo cuenta P1 y P2
    sin = r["sin_las_que_dependen_de_una_disposicion"]
    assert sin["quitadas"] == ["P2"] and sin["criterios"]["1_contestables_correctas"]["de"] == 5
    assert r["acuerdo_juez_y_persona"]["todas"]["de"] == 6 and r["acuerdo_juez_y_persona"]["solo_las_respondidas"]["de"] == 4
    assert r["dudas"] == 1 and [x["motivo"] for x in r["decisiones_con_motivo"]] == ["El texto lo dice", "Predice el futuro"]
    assert set(r["otras_corridas"]) == {"completo1", "solo", "simple", "sin_comprobar"}
    assert "correctas" not in r["oficial"] and "correctas" not in r["versiones_segun_el_juez"]["solo"]  # sin total que infle
    with pytest.raises(SystemExit, match="ya se cerro"):
        ex.cerrar(notas)


def test_un_rechazo_contestado_puede_valer(mundo):
    mundo()
    notas, _ = poner_notas(mundo.raiz, versiones="D")
    ex.cerrar(notas, decidir(mundo.raiz, ["P8", "D", "bien", "Aclara el malentendido"]))
    c = ex.leer(mundo.raiz / ex.RESULTADO)["criterios"]
    assert c["3_rechazadas"]["bien"] == 2
    assert c["4_diferencia_en_la_norma_con_el_modelo_solo"]["nota"] == "juez"  # sin notas de A, el juez en ambos lados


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


@pytest.mark.parametrize(("distintas", "decision", "motivo"), [
    ({("P1", "D"): "quizas"}, ["P8", "D", "mal", "x"], r"P1 \(D\): quizas"),
    ({}, ["P8", "D", "mal", ""], "nota .bien o mal. y motivo"),
    ({}, ["P9", "D", "mal", "x"], "no corresponden a nada"),
    ({}, ["P7", "D", "mal", "x"], "no corresponden a nada"),  # se nego: no hay nada que decidir
])
def test_notas_con_problemas(mundo, distintas, decision, motivo):
    mundo()
    with pytest.raises(SystemExit, match=motivo):
        ex.cerrar(poner_notas(mundo.raiz, distintas)[0], decidir(mundo.raiz, decision))
    assert ex.leer(mundo.raiz / ex.RESULTADO)["estado"] != "cerrada"


def test_acuerdo():
    pares = [(True, True)] * 20 + [(True, False)] * 5 + [(False, True)] * 10 + [(False, False)] * 15
    r = ex.acuerdo(pares)  # ejemplo conocido: acuerdo 70 %, kappa 0.40
    assert (r["porcentaje"], r["kappa"], r["juez_bien_persona_mal"], r["juez_mal_persona_bien"]) == (70.0, 0.4, 5, 10)


def test_la_clave_nombra_articulos_y_disposiciones():
    textos = dict.fromkeys(["Ley 30", "Reglamento 142", "Reglamento DCF2", "Ley DCT4", "Ley DCM1"], "")
    assert [ex.articulo(x, textos) for x in ("L30", "R142", "R-DCF2", "L-DCT4", "L-DCM1")] == list(textos)
    for malo in ("L31", "X30", "R-DCF9"):
        with pytest.raises(SystemExit, match="no existe"):
            ex.articulo(malo, textos)
