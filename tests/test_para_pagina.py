"""La pagina para calificar a ciegas no puede dar pistas de la version. Todo con datos inventados."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "asistente"))
import examen as ex
import para_pagina as pp

NORMALES = [f"X{i:02}" for i in range(1, 37)]
MIXTAS = [f"X{i:02}" for i in range(37, 41)]
CLAVE = [{"id": i, "tipo": "norma", "pregunta": f"Pregunta {i}", "respuesta": "Son 5 dias.", "debe": ["5 dias"]}
         for i in NORMALES]
CLAVE += [{"id": i, "tipo": "mixta", "pregunta": f"Pregunta {i}", "respuesta": "Es S/ 500 000, como maximo. Hay {0} obras.",
           "debe": ["S/ 500 000"]} for i in MIXTAS]
CLAVE += [{"id": "X99", "tipo": "datos", "pregunta": "Otra", "respuesta": "{0}"}]
NORMA = {i: [{"fuente": "Ley, articulo 1", "texto": "Son cinco dias."}] for i in NORMALES + MIXTAS}


def fila(i, version, **otros):
    return {"id": i, "version": version, "tipo": "norma", "pregunta": "",
            "respuesta": f"texto {i} {'uno' if version == 'D' else 'dos'}",
            "no_respondio": False, "juez": "NOTA_DEL_JUEZ", "razon_del_juez": "RAZON_DEL_JUEZ"} | otros


HOJA = [fila(i, "D") for i in NORMALES + MIXTAS] + [fila(i, "A") for i in NORMALES]
HOJA[0] |= {"no_respondio": True, "respuesta": "No encontre respaldo"}


def test_la_pagina_no_da_pistas_de_la_version_ni_del_juez():
    pagina, orden = pp.armar(HOJA, CLAVE[::-1], NORMA)
    assert [p["id"] for p in pagina] == NORMALES + MIXTAS
    assert all(set(p) == {"id", "pregunta", "esperada", "debe", "norma", "nota", "respuestas"} for p in pagina)
    texto = json.dumps(pagina)
    assert not any(x in texto for x in ("version", "juez", "JUEZ", "completo", "no_respondio", "No encontre respaldo"))
    primeras = [orden[i][0] for i in NORMALES]
    assert 9 < primeras.count("D") < 27  # el orden cambia de una pregunta a otra
    for p in pagina[1:]:  # y orden_ciego dice la verdad
        assert p["respuestas"] == [f"texto {p['id']} {'uno' if v == 'D' else 'dos'}" for v in orden[p["id"]]]
    assert pagina[0]["respuestas"][orden["X01"].index("D")] == ""
    assert pp.armar(HOJA, CLAVE, NORMA) == (pagina, orden)  # se puede repetir


@pytest.mark.parametrize(("texto", "tapado"), [
    ("Lo dice el artículo 84 de la Ley 32069.", "Lo dice el artículo […] de la Ley 32069."),
    ("Ver arts. 31 y 32, y el numeral 90.1.", "Ver arts. […], y el numeral […]."),
    ("Son 8 UIT (Reglamento 136), **no** 10.", "Son 8 UIT (Reglamento […]), no 10."),
    ("La disposición complementaria final 14 da 30 días.", "La disposición complementaria final […] da 30 días."),
    ("Según la norma (Ley 32069), son 5 días.", "Según la norma (Ley 32069), son 5 días.")])
def test_se_tapan_los_articulos_y_no_las_cifras(texto, tapado):
    assert pp.tapar_articulos(texto) == tapado


def test_se_tapan_en_las_dos_versiones():
    hoja = [x | {"respuesta": "Son 5 dias, segun el articulo 84."} for x in HOJA[1:]] + HOJA[:1]
    pagina, _ = pp.armar(hoja, CLAVE, NORMA)
    assert {r for p in pagina[1:] for r in p["respuestas"]} == {"Son 5 dias, segun el articulo […]."}


def test_en_las_mixtas_solo_va_la_parte_de_la_ley():
    pagina, orden = pp.armar(HOJA, CLAVE, NORMA)
    for p in pagina[-4:]:
        assert (p["esperada"], p["nota"], orden[p["id"]]) == ("Es S/ 500 000, como maximo.", pp.AVISO_MIXTA, ["D"])
    assert pagina[0]["nota"] == "" and pagina[0]["esperada"] == "Son 5 dias."


def test_las_notas_vuelven_a_su_version_y_examen_las_lee(tmp_path, monkeypatch):
    monkeypatch.setattr(pp, "CARPETA", tmp_path)
    pagina, orden = pp.armar(HOJA, CLAVE, NORMA)
    pp.escribir(tmp_path / "pagina" / "respuestas.json", pagina)
    pp.escribir(tmp_path / "orden_ciego.json", orden)
    vuelta = [{"id": i, "notas": ["Bien" if v == "D" else "duda" for v in o], "comentario": 'coma, y "comillas"\notra linea'}
              for i, o in orden.items()]
    pp.escribir(tmp_path / "vuelta.json", vuelta[::-1])
    pp.notas(tmp_path / "vuelta.json")
    filas = ex.leer_csv(tmp_path / "notas.csv", ("id", "version", "nota", "comentario"))
    assert len(filas) == 76 and filas[5]["comentario"] == vuelta[0]["comentario"]
    for f in filas:
        assert f["nota"] == ("mal" if (f["id"], f["version"]) == ("X01", "D") else "bien" if f["version"] == "D" else "duda")


@pytest.mark.parametrize("cambio", [
    lambda v: v.pop(), lambda v: v.append(v[0]), lambda v: v[1]["notas"].pop(), lambda v: v[1].update(notas=["bien", ""]),
    lambda v: v[1].update(notas=["bien", "regular"])])
def test_no_acepta_notas_incompletas(cambio):
    pagina, orden = pp.armar(HOJA, CLAVE, NORMA)
    vuelta = [{"id": i, "notas": ["bien"] * len(o), "comentario": ""} for i, o in orden.items()]
    assert len(pp.a_filas(vuelta, pagina, orden)) == 76
    cambio(vuelta)
    with pytest.raises(SystemExit):
        pp.a_filas(vuelta, pagina, orden)


def test_la_segunda_lectura_cambia_el_orden_y_las_notas_vuelven_a_su_version(tmp_path, monkeypatch):
    monkeypatch.setattr(pp, "CARPETA", tmp_path)
    hoja = [x | ({"no_respondio": True} if x["id"] == "X40" else {}) for x in HOJA]  # una mixta vacia: no se muestra
    pagina, orden = pp.armar(hoja, CLAVE, NORMA)
    pp.escribir(tmp_path / "pagina" / "respuestas.json", pagina)
    pp.escribir(tmp_path / "orden_ciego.json", orden)
    pp.preparar_segunda()
    vista = pp.leer(tmp_path / "segunda.json")
    assert sorted(p["id"] for p in vista) == [p["id"] for p in pagina][:-1] != [p["id"] for p in vista]
    assert 9 < len(pp.segunda(pagina)[1]) < 27
    # Quien califica solo ve el texto: buena si termina en "uno", que es del asistente; las vacias quedan sin nota
    vuelta = [{"id": p["id"], "notas": [("bien" if r.endswith("uno") else "mal") if r else None for r in p["respuestas"]]}
              for p in vista]
    pp.escribir(tmp_path / "vuelta.json", vuelta)
    pp.notas(tmp_path / "vuelta.json", es_segunda=True)
    filas = ex.leer_csv(tmp_path / "notas.csv", ("id", "version", "nota", "comentario"))
    assert len(filas) == 76
    for f in filas:
        assert f["nota"] == ("bien" if f["version"] == "D" and f["id"] not in ("X01", "X40") else "mal")
    for malas in (vuelta[1:], [*vuelta, vuelta[0]]):
        with pytest.raises(SystemExit, match="Faltan, sobran o se repiten"):
            pp.al_orden_primero(malas, pagina)


def test_un_texto_oficial_mal_copiado_se_nota(tmp_path):
    linea = json.dumps({"id": "X01", "norma": NORMA["X01"]})
    ruta = tmp_path / "norma.txt"
    ruta.write_text(f"{linea}|{hashlib.sha256(linea.encode()).hexdigest()[:4]}\n", encoding="utf-8")
    assert pp.leer_norma(ruta) == {"X01": NORMA["X01"]}
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("cinco", "seis"), encoding="utf-8")
    with pytest.raises(SystemExit):
        pp.leer_norma(ruta)
