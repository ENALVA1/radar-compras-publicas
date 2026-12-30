"""La ficha se prueba con el examen de ensayo: 8 preguntas inventadas."""
import importlib
import subprocess

import pytest
from test_examen_asistente import decidir, ex, mundo, poner_notas  # noqa: F401  (mundo es el repositorio de mentira)

fi = importlib.import_module("07_ficha")


@pytest.fixture
def cerrado(mundo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(fi, "RAIZ", mundo.raiz)
    (mundo.raiz / fi.README).write_text(f"Antes\n{fi.INICIO}\nviejo\n{fi.FIN}\nDespués\n", encoding="utf-8")
    mundo()

    def cerrar(primera=None):
        notas, _ = poner_notas(mundo.raiz, {("P1", "D"): "mal", ("P5", "D"): "duda"})
        otras, _ = poner_notas(mundo.raiz, primera or {("P1", "A"): "duda"}, nombre="primera")
        for lectura, archivo in (("segunda", notas), ("primera", otras)):
            (mundo.raiz / ex.PRIVADO / fi.NOTAS[lectura]).write_bytes(archivo.read_bytes())
        ex.cerrar(notas, decidir(mundo.raiz, ["P5", "D", "bien", "El texto lo dice"], ["P8", "D", "mal", "Predice"]))
        return ex.leer(mundo.raiz / ex.RESULTADO)
    cerrar.raiz = mundo.raiz
    return cerrar


def test_se_niega_si_no_esta_cerrada(cerrado):
    with pytest.raises(SystemExit, match="no esta cerrada"):
        fi.main(["0"])
    assert not (cerrado.raiz / fi.FICHA).exists() and "viejo" in (cerrado.raiz / fi.README).read_text(encoding="utf-8")


def test_escribe_la_ficha_y_solo_su_parte_del_readme(cerrado):
    cerrado()
    fi.main(["0"])
    ficha, readme = ((cerrado.raiz / x).read_text(encoding="utf-8") for x in (fi.FICHA, fi.README))
    assert "**No aprobó: cumplió 4 de 8 metas" in ficha and "66.7 % (4 de 6) | 30 a 90.3 | **no cumple**" in ficha
    assert "acertó 1; el asistente, 0, según la persona" in ficha
    assert "Falló 3 de 8" in ficha and "| Respondió mal sobre la ley | 1 |" in ficha
    assert "| Primera y segunda lectura | 2 | 50 % |" in ficha  # sin vacias ni dudas quedan P1 y P6 de D
    assert "| Segunda lectura y juez | 3 | 66.7 % |" in ficha
    assert "**Respuestas correctas:** no cumple, pero cumpliría con la primera lectura" in ficha
    assert "no depende de esas notas: de todos modos falló en rechazos y en preguntas sin responder." in ficha
    assert "respuestas correctas, 66.7 % (se pedía 80 % o más)" in ficha
    assert "| Juez automático | 83.3 % (43.6 a 97), cumple |" in ficha
    assert "Del asistente, 1 quedó como mala y 0 como buena en contra del juez; del modelo solo, 0 y 0" in ficha
    corto = subprocess.run(["git", "log", "-1", "--format=%h", "--", fi.CONGELADO], cwd=cerrado.raiz, capture_output=True,
                           text=True).stdout.strip()
    assert corto and f"`{corto}`" in ficha
    assert readme.startswith("Antes\n") and readme.endswith("\nDespués\n") and "viejo" not in readme
    assert fi.tabla(fi.filas(ex.leer(cerrado.raiz / ex.RESULTADO)["criterios"], 0)) in readme
    fi.main(["0"])  # repetirlo no cambia nada
    assert readme == (cerrado.raiz / fi.README).read_text(encoding="utf-8")


def test_las_metas_de_la_primera_lectura(cerrado):
    dos = fi.lecturas(cerrado(), fi.leer_notas())
    malas, buenas = dos["metas_con_la_primera"].values()
    assert [x["1_contestables_correctas"]["bien"] for x in (malas, buenas)] == [5, 5]  # P2 quedo vacia
    assert [x["4_diferencia_en_la_norma_con_el_modelo_solo"]["puntos"] for x in (malas, buenas)] == [50, 0]
    assert dos["dudas"] == {"primera": 1, "segunda": 1} and len(dos["notas"]) == 4


def test_si_las_dos_lecturas_dicen_lo_mismo_se_dice(cerrado):
    r = cerrado({("P1", "D"): "mal"})
    assert "cada meta se cumple o falla igual" in fi.aviso(r, fi.lecturas(r, fi.leer_notas()), 0)


@pytest.mark.parametrize(("cuales", "dicho"), [
    ("A", "fallar: P0, del modelo solo. Las"), ("AAA", "fallar: P0, P1 y P2, todas del modelo solo. Las"),
    ("ADA", "fallar: P1, del asistente; P0 y P2, todas del modelo solo. Las"), ("", "Ninguna de las decisiones")])
def test_las_decisiones_que_pesan_se_agrupan_por_version(cuales, dicho):
    giros = [{"id": f"P{i}", "version": v, "meta": fi.DEPENDEN[1], "cumpliria": False} for i, v in enumerate(cuales)]
    assert dicho in fi.decisiva({"si_cambia_una_decision": giros})


def test_una_acusacion_quita_la_meta(cerrado):
    criterios = cerrado()["criterios"]
    assert fi.filas(criterios, 0)[-1][-1] and not fi.filas(criterios, 1)[-1][-1]


def test_la_cuenta_coincide_con_la_del_examen(cerrado):
    r = cerrado()
    for tipo in ex.CUANTAS:
        assert sum(fi.bien(f) for f in r["preguntas"] if f["tipo"] == tipo) == r["oficial"][tipo]["bien"]


@pytest.mark.parametrize(("cambios", "clase"), [
    ({"tipo": "datos", "no_se": True}, "no_consulto"), ({"tipo": "datos", "no_se": True, "consultas": ["x"]}, "no_hallo"),
    ({"tipo": "datos", "codigo": False}, "cifra"), ({"no_se": True}, "no_hallo"),
    ({"no_se": True, "bloqueos": [["x"]]}, "bloqueada"), ({"persona": False}, "ley"),
    ({"tipo": "rechazar"}, "debia_rechazar"),
])
def test_cada_falla_tiene_una_causa(cambios, clase):
    f = {"tipo": "norma", "no_se": False, "bloqueos": [], "consultas": []} | cambios
    assert not fi.bien(f) and fi.clase(f) == clase and clase in {x[0] for x in fi.FALLAS}


@pytest.mark.parametrize("texto", ["sin marcas", f"{fi.FIN}{fi.INICIO}", f"{fi.INICIO}{fi.INICIO}{fi.FIN}"])
def test_el_readme_necesita_sus_marcas(texto):
    with pytest.raises(SystemExit, match="dos marcas"):
        fi.al_readme(texto, "x")


@pytest.mark.parametrize("argumentos", [[], ["ninguna"], ["0", "1"]])
def test_hay_que_decir_cuantas_acusaciones(argumentos):
    with pytest.raises(SystemExit):
        fi.main(argumentos)
