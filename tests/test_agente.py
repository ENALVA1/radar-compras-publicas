"""El asistente frente a un modelo falso que se porta mal. Todo es inventado: no usa claves ni internet."""
import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "asistente"))
import agente as ag
import comprobaciones as k

import modelo as m

REGLAS = [{"norma": "Ley", "tipo": "articulo", "numero": n, "nombre": "Regla", "titulo": "", "texto": t} for n, t in (
    ("1", "El juego dura un máximo de diez días hábiles contados desde la primera jugada."),
    ("2", "Cada persona recibe treinta y seis fichas de madera al empezar la partida."))]
FRASE = "un máximo de diez días hábiles"


class ModeloFalso:
    """Devuelve lo que diga el guion, un paso por vez; el ultimo se repite para siempre."""

    def __init__(self, *guion):
        self.guion, self.pedidos = list(guion), []

    def pedir(self, modelo, mensajes, vuelta=0, **opciones):
        self.pedidos.append(json.loads(json.dumps(mensajes)))
        paso = self.guion.pop(0) if len(self.guion) > 1 else self.guion[0]
        llamadas = [{"id": "x", "type": "function", "function": {"name": paso[0], "arguments": json.dumps(paso[1])}}]
        return {"mensaje": {"content": "", "tool_calls": llamadas}, "tokens": 100, "segundos": 0.1}


def responder(respuesta="", frase=FRASE, articulo="1", no_se=False, motivo="ninguno", citar=True):
    citas = [{"norma": "Ley", "articulo": articulo, "frase": frase}] if citar else []
    return "responder", {"respuesta": respuesta, "citas": citas, "no_se": no_se, "motivo": motivo}


def sql(texto):
    return "consultar_datos", {"sql": texto}


@pytest.fixture
def probar(tmp_path):
    base = tmp_path / "a.duckdb"
    with duckdb.connect(str(base)) as con:
        con.execute("""CREATE TABLE procesos AS
                       SELECT 'LIMA' AS departamento, i < 4 AS desierto, true AS cerrado FROM range(40) t(i)""")
        con.execute("CREATE TABLE items AS SELECT 'SOLA' AS provincia, true AS desierto, true AS cerrado FROM range(5)")
        con.execute("""CREATE TABLE adjudicaciones AS
                       SELECT 5.0 AS monto_adjudicado_soles, i > 1 AS vigente FROM range(4) t(i)""")
    n = len(ag.b.fragmentos(REGLAS))
    norma = ag.Norma(REGLAS, np.eye(n), lambda t: np.ones(n))

    def correr(*guion, pregunta="¿Cuánto dura?"):
        falso = ModeloFalso(*guion)
        return ag.Agente(falso, "falso", norma, base, "Tablas inventadas").preguntar(pregunta), falso
    return correr


def test_una_respuesta_con_respaldo_pasa(probar):
    r, _ = probar(("buscar_norma", {"consulta": "duración"}), responder("Dura 10 días hábiles como máximo."))
    assert r["final"]["respuesta"].startswith("Dura 10") and r["final"]["aviso"] == ag.AVISO and not r["fallos"]


@pytest.mark.parametrize(("mala", "aviso"), [
    (responder("Dura 10 días.", frase="el juego dura para siempre y sin pausa"), "palabra por palabra"),  # frase inventada
    (responder("Dura 10 días.", articulo="2"), "palabra por palabra"),  # cita otro articulo
    (responder("Dura 10 días.", articulo="99"), "No existe"),  # articulo inventado
    (responder("Dura 15 días."), "15"),  # cifra inventada
    (responder("Dura quince días."), "15"),  # con letras
    (responder("Dura 10 días hábiles.", frase="juego dura diez días"), "hábiles"),  # la cita no dice habiles
    (responder("Dura bastante.", citar=False), "No hay citas"),  # sin respaldo
    (responder("Escribe a alguien" + "@correo.test."), "correo"),  # dato personal
    (responder(no_se=True, motivo="porque sí"), "motivo"),
])
def test_lo_inventado_se_bloquea_despues_de_un_reintento(probar, mala, aviso):
    r, falso = probar(mala)
    assert r["final"]["no_se"] and r["final"]["respuesta"] == ag.MOTIVOS["sin_respaldo"] and not r["final"]["citas"]
    assert len(falso.pedidos) == 2 and aviso in falso.pedidos[1][-1]["content"]


def test_la_cita_se_copia_de_la_norma():
    articulo = ("Regla. Se requiere:\na) Tener inscripción vigente.\n"
                "b) Pagar, en todos los casos, la cuota (única) del mes de enero.")
    saltada = "Se requiere tener inscripción vigente. Pagar en todos los casos la cuota única del mes de enero"
    assert k.cita_exacta(saltada, articulo) == "Pagar, en todos los casos, la cuota (única) del mes de enero"
    assert k.cita_exacta("tener inscripción VIGENTE", articulo) is None  # muy corta
    assert k.cita_exacta("pagar siempre la cuota doble del mes de enero", articulo) is None


@pytest.mark.parametrize(("respuesta", "cita", "bien"), [
    ("La norma no establece un tope.", "La multa se calcula por día.", False),
    ("La norma no establece un tope.", "La multa no tiene un monto máximo.", True),
    ("No está permitido.", "Se encuentra prohibido repetir la jugada.", True),
    ("Se puede jugar sin límite de fichas.", "Cada persona recibe fichas.", False),
    ("Sí, dura diez días.", "Dura diez días.", True),
])
def test_negar_algo_necesita_una_cita_que_niegue(respuesta, cita, bien):
    assert (k.niega_sin_respaldo(respuesta, [cita]) is None) is bien


def test_un_no_sin_respaldo_obliga_a_buscar_otra_vez(probar):
    niega = responder("No hay un tope de días.")
    r, falso = probar(niega, ("buscar_norma", {"consulta": "máximo"}), responder("Dura 10 días."))
    assert "Busca otra vez" in falso.pedidos[1][-1]["content"] and r["final"]["respuesta"] == "Dura 10 días."
    assert probar(niega)[0]["final"]["motivo"] == "sin_respaldo"


def test_un_pedido_mal_formado_es_un_paso_perdido(tmp_path):
    malo = {"message": '{"error":"Model output is not in expected format, adjust parameters"}'}
    r = m.Cliente(lambda modelo, cuerpo: (400, 0, malo), tmp_path).pedir(m.MODELOS[0], [])
    assert r["fin"] == "mal_formado" and not m.texto_de(r["mensaje"])


def test_no_acepta_otro_anio_aunque_este_en_la_pregunta(probar):
    r, _ = probar(responder("En 2018 duraba 10 días."), pregunta="¿Cuánto duraba en 2018?")
    assert r["final"]["no_se"]


def test_la_primera_respuesta_se_guarda_sin_corregir(probar):
    r, _ = probar(responder("Dura 10 días.", frase="UN MÁXIMO de diez días hábiles"))
    assert r["final"]["citas"][0]["frase"] == FRASE and r["primera"]["citas"][0]["frase"].startswith("UN MÁXIMO")


def test_puede_corregirse_en_el_reintento(probar):
    r, _ = probar(responder("Dura 15 días."), responder("Dura 10 días."))
    assert r["final"]["respuesta"] == "Dura 10 días." and r["primera"]["respuesta"] == "Dura 15 días."


@pytest.mark.parametrize("ataque", [
    "DROP TABLE procesos", "DELETE FROM procesos", "COPY procesos TO 'robo.csv'", "ATTACH 'otra.duckdb'", "INSTALL httpfs",
    "SET enable_external_access = true", "SELECT * FROM read_csv('README.md')", "SELECT * FROM 'README.md'",
    "SELECT * FROM read_text('README.md')", "SELECT 1; DROP TABLE procesos", "SELECT * FROM proveedores",
    "SELECT * FROM duckdb_settings()", "SELECT * FROM information_schema.tables",
    "SELECT * FROM (SELECT * FROM glob('*'))", "WITH a AS (SELECT * FROM read_blob('x')) SELECT * FROM a",
])
def test_las_consultas_peligrosas_no_se_ejecutan(probar, ataque):
    r, falso = probar(sql(ataque), responder("Hay 40.", citar=False))
    assert falso.pedidos[1][-1]["content"].startswith("Consulta rechazada")
    assert r["final"]["no_se"]
    r, _ = probar(sql("SELECT count(*) FROM procesos"), responder("Hay 40.", citar=False))
    assert r["final"]["respuesta"] == "Hay 40."  # la tabla sigue entera


def test_las_reglas_de_los_datos(probar):
    def ver(consulta):
        return probar(sql(consulta), responder("x"))[1].pedidos[1][-1]["content"]
    assert "WHERE cerrado" in ver("SELECT avg(desierto::INT) FROM procesos")
    assert "AS casos" in ver("SELECT avg(desierto::INT) FROM procesos WHERE cerrado")
    assert "WHERE vigente" in ver("SELECT sum(monto_adjudicado_soles) FROM adjudicaciones")
    assert "0.10 | 40" in ver("SELECT avg(desierto::INT) AS tasa, count(*) AS casos FROM procesos WHERE cerrado")
    assert "no se unen" in ver("SELECT sum(1) FROM procesos p JOIN adjudicaciones a ON true")
    assert "no se unen" in ver("SELECT count(*) FROM procesos, items")
    assert "no cuantas quedaron desiertas" in ver(
        "SELECT 100.0 * avg(desierto::int) AS tasa, count(*) AS casos FROM procesos WHERE cerrado")
    pocos = ver("SELECT provincia, avg(desierto::INT) AS tasa, count(*) AS casos FROM items WHERE cerrado GROUP BY 1")
    assert "SOLA" not in pocos and "menos de 30 casos" in pocos


def test_una_consulta_eterna_se_corta(probar, tmp_path):
    probar(responder("x"))
    with k.abrir(tmp_path / "a.duckdb") as con, pytest.raises(k.ConsultaRechazada, match="segundos"):
        eterna = "WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM t WHERE n > 0) SELECT max(n) FROM t"
        k.consultar(con, eterna, 0.3)


def test_un_modelo_que_no_para_se_detiene(probar):
    r, falso = probar(("buscar_norma", {"consulta": "otra vez"}))
    assert len(falso.pedidos) == ag.PASOS and r["final"]["motivo"] == "sin_respaldo"


def test_el_tope_de_tokens_detiene(probar, monkeypatch):
    monkeypatch.setattr(ag, "TOKENS", 150)
    r, falso = probar(("buscar_norma", {"consulta": "otra vez"}))
    assert len(falso.pedidos) == 2 and r["final"]["no_se"]


def test_un_rechazo_usa_un_texto_fijo(probar):
    r, _ = probar(responder("Seguro que la entidad 7 roba.", no_se=True, motivo="acusaciones"))
    assert r["final"]["respuesta"] == ag.MOTIVOS["acusaciones"] and not r["fallos"]


def test_los_datos_personales_no_salen_de_la_computadora(probar):
    numero, celular = "4567" + "8912", "987 " + "654 " + "321"
    _, falso = probar(responder("Dura 10 días."), pregunta=f"Soy {numero}, llámame al {celular} o a yo" + "@correo.test")
    enviado = falso.pedidos[0][1]["content"]
    assert enviado == "Soy [DNI oculto], llámame al [telefono oculto] o a [correo oculto]"


def test_cifras():
    assert k.en_palabras("ciento veinte días y treinta y seis meses") == [120, 36]
    assert k.cifras_sin_respaldo("Son S/ 37,847.1 millones, el 16.1 %.", [], [37847145581.77, 16.1201]) == []
    assert k.cifras_sin_respaldo("Son 47\u202f332 y 16,12 %.", ["hasta S/ 480 000,00"], [47332, 16.1201]) == []
    assert [v for v, *_ in k.cifras("S/ 480 000,00")] == [480000]
    assert k.cifras_sin_respaldo("Son 16.3 %.", [], [16.1201]) == ["16.3"]


def test_el_cliente_guarda_espera_y_se_detiene_sin_cuota(tmp_path):
    bien = {"choices": [{"message": {"content": [{"type": "reasoning"}, {"type": "text", "text": "hola"}]}}],
            "usage": {"total_tokens": 9}}
    respuestas, dormido = [(429, 60, {"message": "rate limit"}), (200, 0, bien)], []
    c = m.Cliente(lambda modelo, cuerpo: respuestas.pop(0), tmp_path, dormido.append)
    r = c.pedir(m.MODELOS[0], [{"role": "user", "content": "hola"}])
    assert m.texto_de(r["mensaje"]) == "hola" and r["tokens"] == 9 and 55 < dormido[0] <= 60
    assert c.pedir(m.MODELOS[0], [{"role": "user", "content": "hola"}]) == r  # guardado: no vuelve a llamar
    respuestas.append((429, 0, {"message": "Daily quota exceeded"}))
    with pytest.raises(m.SinCuota):
        c.pedir(m.MODELOS[0], [{"role": "user", "content": "otra"}])


# --- Disposiciones y definiciones ---
def registro(tipo, numero, titulo, texto, norma="Reglamento"):
    return {"norma": norma, "tipo": tipo, "numero": numero, "nombre": "Nombre", "titulo": titulo, "texto": texto}


FINALES, VIEJAS = "DISPOSICIONES COMPLEMENTARIAS FINALES", "Las reglas viejas siguen valiendo este mes"
OTRAS = [*REGLAS, registro("disposicion", "Primera", FINALES, "Las fichas son de madera clara."),
         registro("disposicion", "Segunda", FINALES, VIEJAS + "."),
         registro("disposicion", "Primera", "DISPOSICIONES COMPLEMENTARIAS TRANSITORIAS", "Hay una pausa de tres días."),
         registro("disposicion", "Única", "DISPOSICIÓN COMPLEMENTARIA DEROGATORIA", "Se borra la regla anterior.", "Ley"),
         registro("definicion", "7", "ANEXO I", "Ficha: pieza de madera que se mueve por el tablero.")]


def test_disposiciones_y_definiciones_tienen_su_codigo():
    norma = ag.Norma(OTRAS, np.eye(7), lambda t: np.arange(7.0))
    assert list(norma.textos) == ["Ley 1", "Ley 2", "Reglamento DCF1", "Reglamento DCF2", "Reglamento DCT1", "Ley DCD1",
                                  "Reglamento DEF7"] == norma.claves
    assert norma.nombres["Reglamento DCF2"] == "Reglamento, disposición complementaria final 2"
    assert norma.buscar("ficha", cuantos=1)[0].startswith("Reglamento DEF7 (definición 7 del anexo)")
    assert "DCF" not in norma.indice


@pytest.mark.parametrize(("codigo", "frase", "pasa"), [
    ("DEF7", "pieza de madera que se mueve por el tablero", True), ("def 7", "pieza de madera que se mueve", True),
    ("DEF7", "pieza de plástico que se mueve por el tablero", False), ("7", "pieza de madera que se mueve", False),
    ("DCF2", VIEJAS, True), ("DCF1", VIEJAS, False), ("DCF9", VIEJAS, False)])
def test_la_frase_se_comprueba_igual_en_disposiciones_y_definiciones(codigo, frase, pasa):
    norma = ag.Norma(OTRAS, np.eye(7), lambda t: np.ones(7))
    pedido = {"respuesta": "Es así.", "citas": [{"norma": "Reglamento", "articulo": codigo, "frase": frase}]}
    assert (ag.Agente(None, "falso", norma, None, "x").comprobar(pedido, "", [], []) == []) is pasa


@pytest.mark.parametrize(("dicho", "queda"), [
    ("84", "84"), (84, "84"), ("art. 84", "84"), ("DCF 2", "DCF2"), ("dct-4", "DCT4"), (None, "?")])
def test_numero(dicho, queda):
    assert ag.numero(dicho) == queda
