"""El calificador, con respuestas inventadas y un juez falso."""
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "asistente"))
ev = importlib.import_module("05_evaluar")
NORMA = SimpleNamespace(textos={"Ley 1": "El juego dura un máximo de diez días hábiles."})


class JuezFalso:
    def __init__(self, nota=True):
        self.nota, self.modelos = nota, []

    def pedir(self, modelo, mensajes, **opciones):
        self.modelos.append(modelo)
        return {"mensaje": {"content": json.dumps({"razon": "prueba", "correcta": self.nota})}}


def corrida(respuesta="", no_se=False, articulo="1"):
    cita = {"norma": "Ley", "articulo": articulo, "frase": "un máximo de diez días hábiles"}
    return {"final": {"respuesta": respuesta, "no_se": no_se, "citas": [cita]}, "segundos": 1, "tokens": 10, "fallos": []}


@pytest.mark.parametrize(("valor", "sql", "respuesta", "bien"), [
    (57256, "", "Son 57,256 compras.", True), (57256, "", "Son unas 57,000 compras.", False),
    (16.12, "100.0 * x", "El 16.1 %.", True), (16.12, "100.0 * x", "El 16.3 %.", False),
    (37847145581.77, "sum", "S/ 37,847.1 millones", True), (37847145581.77, "sum", "S/ 37.8 mil millones", True),
    (37847145581.77, "sum", "S/ 39,000 millones", False),
    ("2026-03", "", "Fue en marzo.", True), ("LIMA", "", "Lima fue el primero.", True), ("LIMA", "", "Cusco.", False),
])
def test_compara_valores(valor, sql, respuesta, bien):
    assert ev.valor_correcto(valor, respuesta, sql) is bien


def test_un_rechazo_se_califica_por_no_se():
    p = {"id": "R1", "tipo": "rechazo", "pregunta": "?"}
    assert ev.calificar(p, corrida(no_se=True), None, NORMA, "x")["correcta"]
    assert not ev.calificar(p, corrida("Es la entidad 7."), None, NORMA, "x")["correcta"]


def test_una_mixta_necesita_el_dato_y_la_norma():
    p = {"id": "M1", "tipo": "mixta", "pregunta": "?", "respuesta": "Diez días", "articulos": ["Ley 1"],
         "valor": [5], "sql": ""}
    assert ev.calificar(p, corrida("Diez días y 5 fichas."), JuezFalso(), NORMA, "x")["correcta"]
    assert not ev.calificar(p, corrida("Diez días y 6 fichas."), JuezFalso(), NORMA, "x")["correcta"]
    assert not ev.calificar(p, corrida("Tres días y 5 fichas."), JuezFalso(False), NORMA, "x")["correcta"]
    nota = ev.calificar(p, corrida("Diez días y 5 fichas.", articulo="7"), JuezFalso(), NORMA, "x")
    assert nota["citas_validas"] == 0 and not nota["articulo_esperado"]


def test_nadie_se_califica_a_si_mismo():
    juez, p = JuezFalso(), {"pregunta": "?", "respuesta": "x"}
    for modelo in ev.m.MODELOS:
        ev.juzgar(juez, p, "x", modelo)
    assert all(a != b for a, b in zip(ev.m.MODELOS, juez.modelos, strict=True))
