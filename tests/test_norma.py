"""La conversion de la norma, con renglones inventados: sin el PDF ni la libreria que lo lee."""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "asistente"))
norma = importlib.import_module("01_norma")


def renglon(texto, nota="", rojo=False, negrita=False, **otros):
    return {"texto": texto, "nota": nota, "rojo": rojo, "negrita": negrita, "pagina": 1, **otros}


FILAS = [
    renglon("TÍTULO I", rojo=True, negrita=True), renglon("REGLAS DEL JUEGO", rojo=True, negrita=True),
    renglon("Artículo 1. Quién puede", negrita=True), renglon("jugar", negrita=True),
    renglon("1.1. Juega toda persona que conozca las re-"), renglon("glas, según el costo-"),
    renglon("beneficio del numeral"),
    renglon("1.2. Puede traer:"), renglon("a) Un dado."),
    renglon("b) Fichas.”", nota="(*) Numeral modificado ayer."),
    renglon("1.3.", nota="(*) Numeral derogado hoy."),
    renglon("Artículo 2. Premio", negrita=True), renglon("El costo-beneficio decide."),
    renglon("DISPOSICIONES COMPLEMENTARIAS FINALES", rojo=True, negrita=True),
    renglon("PRIMERA. Vigencia", negrita=True), renglon("Rige desde hoy."),
    renglon("ANEXO I", rojo=True, negrita=True), renglon("1. Dado: cubo con puntos."), renglon("2. Ficha: pieza plana."),
]


def convertir(filas):
    registros = [r for a in norma.articulos(filas, "Ley") for r in norma.numerales(a)]
    norma.quitar_guiones(registros)
    return registros


def test_escribe_las_fracciones_y_avisa_si_falta_una():
    registros = [{"texto": "Penalidad diaria = 0.10 x monto F x plazo Donde"}]
    assert len(norma.escribir_fracciones(registros)) == 1
    assert registros[0]["texto"] == "Penalidad diaria = (0.10 x monto) / (F x plazo) Donde"


def test_un_registro_por_numeral_con_la_nota_aparte():
    r = convertir(FILAS)
    assert [x["numeral"] or x["numero"] for x in r] == ["1.1", "1.2", "1.3", "2", "Primera", "1", "2"]
    assert r[0]["nombre"] == "Quién puede jugar" and r[0]["titulo"] == "TÍTULO I REGLAS DEL JUEGO"
    assert r[1]["texto"] == "Puede traer:\na) Un dado.\nb) Fichas." and r[1]["nota"] == "(*) Numeral modificado ayer."
    assert r[2]["texto"] == "Numeral derogado."
    assert [x["tipo"] for x in r[-3:]] == ["disposicion", "definicion", "definicion"] and r[-1]["nombre"] == "Ficha"
    assert not norma.controles(r)


def test_une_palabras_cortadas_y_respeta_las_compuestas():
    texto = convertir(FILAS)[0]["texto"]
    assert "las reglas, según el costo-beneficio" in texto


def test_una_tabla_lleva_el_nombre_de_cada_columna():
    def fila(*celdas, encabezado=False):
        return {"tabla": True, "celdas": list(celdas), "encabezado": encabezado, "nota": ""}
    textos = [f["texto"] for f in norma.con_encabezado([fila("Obra", "Plazo", encabezado=True), fila("Puente", "5 días"),
                                                        fila("", "o 6 con lluvia")])]
    assert textos == ["Obra: Puente; Plazo: 5 días", "Obra: Puente (continúa); Plazo: o 6 con lluvia"]


def test_los_controles_encuentran_huecos_y_restos():
    r = convertir(FILAS)
    assert norma.controles([])
    assert any("huecos" in m for m in norma.controles([x for x in r if x["numero"] != "1" or x["tipo"] != "articulo"]))
    r[0]["texto"] += "\n1.7. Perdido"
    r[3]["texto"] += " NORMAS LEGALES ACTUALIZADAS"
    malos = norma.controles(r)
    assert any("dentro de otro" in m for m in malos) and any("encabezado" in m for m in malos)
