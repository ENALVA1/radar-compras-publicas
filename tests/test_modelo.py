"""Fase 2 con datos inventados: una fila por convocatoria, historiales sin futuro y metricas."""
import importlib
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "modelo"))
import metricas as m
import reglas

base = importlib.import_module("02_base")
armar = importlib.import_module("03_convocatorias")
CLAVE = b"clave inventada"


def proceso(n, titulo, publicado, estado="CONTRATADO", aviso=None, version="2026-01-01", ganador=None, entidad="E1",
            procedimiento="Subasta Inversa Electrónica", participantes=None):
    ocds = {"CONVOCADO": "active", "DESIERTO": "unsuccessful", "NULO": "unsuccessful"}.get(estado, "complete")
    d = {"ocid": f"prueba-{n}", "date": f"{version}T10:00:00-05:00", "buyer": {"id": entidad},
         "parties": [{"id": entidad, "name": "MUNICIPALIDAD DISTRITAL FICTICIA", "roles": ["buyer"],
                      "address": {"department": "LIMA"}}],
         "tender": {"title": titulo, "datePublished": f"{publicado}T09:00:00-05:00",
                    "procurementMethodDetails": procedimiento, "numberOfTenderers": participantes,
                    "mainProcurementCategory": "goods", "value": {"amount": 5.0, "currency": "PEN"},
                    "items": [{"id": str(n), "classification": {"id": "1510150500000000"}, "status": ocds,
                               "statusDetails": estado}],
                    "documents": [{"documentType": "awardNotice", "datePublished": f"{aviso}T09:00:00-05:00"}]
                    if aviso else []}}
    if ganador:
        d["awards"] = [{"date": f"{aviso}T00:00:00-05:00", "suppliers": [{"id": f"PE-RUC-{ganador}"}],
                        "items": [{"id": str(n)}]}]
    return d


def construir(procesos):
    con = duckdb.connect()
    for tabla, campos in base.ESQUEMA.items():
        esquema = base.pa.schema(campos)
        filas = [f for p in procesos for t, f in base.filas(p, 2025, CLAVE) if t == tabla]
        columnas = zip(*filas, strict=True) if filas else [[] for _ in campos]
        arreglos = [base.pa.array(x, c.type) for x, c in zip(columnas, esquema, strict=True)]
        con.register("t", base.pa.table(arreglos, schema=esquema))
        con.execute(f"CREATE TABLE {tabla} AS SELECT * FROM t")
    con.execute(armar.CONVOCATORIAS)
    con.execute(armar.HISTORIALES)
    return con


def uno(con, titulo, columnas):
    return con.execute(f"SELECT {columnas} FROM variables WHERE nomenclatura = ?", [titulo]).fetchall()


def test_varios_registros_son_una_convocatoria():
    con = construir([
        proceso(1, "SIE-1-2025-X-2", "2025-08-01", "NULO", version="2025-08-05"),
        proceso(2, "SIE-1-2025-X-2", "2025-08-06", "DESIERTO", aviso="2025-08-20", version="2025-08-25")])
    # la fecha de publicacion sale del primer registro; el resultado, del que se resolvio
    assert uno(con, "SIE-1-2025-X-2", "dia, estado, dia_conocido, numero, n_registros") == [
        (date(2025, 8, 1), "desierta", date(2025, 8, 20), 2, 2)]


@pytest.mark.parametrize(("estado", "final"), [("NULO", "anulada"), ("CONVOCADO", "abierta"), ("DESIERTO", "desierta"),
                                               ("CONTRATADO", "con proveedor")])
def test_estado_final(estado, final):
    con = construir([proceso(1, "A-1", "2025-08-01", estado, aviso="2025-08-20")])
    assert uno(con, "A-1", "estado, dia_conocido IS NULL") == [(final, final in ("anulada", "abierta"))]


@pytest.mark.parametrize(("nombre", "tipo"), [
    ("MINISTERIO DE DEFENSA", "defensa y policía"), ("INSTITUTO NACIONAL DE DEFENSA CIVIL", "otra"),
    ("ELECTRO SUR ESTE S.A.A.", "empresa pública"), ("SOCIEDAD ELECTRICA DEL SUR OESTE S.A. - SEAL", "empresa pública"),
    ("CORPORACION PERUANA DE AEROPUERTOS Y AVIACION COMERCIAL S.A.- CORPAC", "empresa pública"),
    ("GOB.REG. DE UNA REGION", "gobierno regional"), ("GOBIERNO  REGIONAL DE UNA REGION", "gobierno regional"),
    ("GOBIERNO LOCAL DISTRITAL DE UN DISTRITO", "municipalidad distrital"), ("HOSPITAL DE LA PNP", "salud"),
    ("MINISTERIO DE CULTURA", "otra")])
def test_tipo_de_entidad(nombre, tipo):
    con = construir([])
    assert con.execute("SELECT tipo_entidad(?)", [nombre]).fetchall() == [(tipo,)]


def test_no_entra_la_contratacion_directa():
    assert not uno(construir([proceso(1, "A-1", "2025-08-01", procedimiento="Contratación Directa")]), "A-1", "*")


def test_dia_conocido_usa_la_version_cuando_el_aviso_no_sirve():
    con = construir([
        proceso(1, "SIN-AVISO-1", "2025-08-01", "DESIERTO", version="2025-09-10"),
        proceso(2, "ADJUDICADA-ANTES-1", "2025-08-01", "DESIERTO", aviso="2025-08-15", version="2025-10-01",
                ganador="1234567"),
        proceso(3, "AVISO-IMPOSIBLE-1", "2025-08-01", aviso="2025-01-01", version="2025-09-12")])
    assert con.execute("SELECT dia_conocido FROM convocatoria ORDER BY id").fetchall() == [
        (date(2025, 9, 10),), (date(2025, 10, 1),), (date(2025, 9, 12),)]


EMPRESA, CONSORCIO = "20" + "0" * 8 + "1", "1234567"


def mundo(resultado_futuro="CONTRATADO", dia="2025-09-15"):
    return construir([
        proceso(1, "V-1", "2025-08-01", "DESIERTO", aviso="2025-09-14"),                      # conocida el dia anterior
        proceso(2, "V-2", "2025-08-01", "CONTRATADO", aviso="2025-09-01", ganador=EMPRESA),
        proceso(3, "V-3", "2025-08-01", "CONTRATADO", aviso="2025-09-02", ganador=CONSORCIO),  # su codigo no se cuenta
        proceso(4, "V-4", "2025-08-01", resultado_futuro, aviso="2025-09-15"),                 # se conoce ese mismo dia
        proceso(5, "V-5", "2025-08-01", resultado_futuro, aviso="2025-09-30"),                 # se conoce despues
        proceso(6, "V-6", "2025-01-02", "DESIERTO", aviso="2025-02-01"),                       # hace mas de 180 dias
        proceso(7, "V-7", "2015-01-02", "DESIERTO", version="2025-09-01"),                     # antigua, actualizada ahora
        proceso(9, "NUEVA-1", dia, "CONVOCADO")])


HISTORIAL = "entidad_n, entidad_desiertas, rubro_n, rubro_desiertas, rubro_ganadores"


def test_el_historial_cuenta_solo_lo_conocido_antes():
    assert uno(mundo(), "NUEVA-1", HISTORIAL) == [(3, 1, 3, 1, 1)]


def test_cambiar_el_futuro_no_cambia_el_historial():
    assert uno(mundo("DESIERTO"), "NUEVA-1", HISTORIAL) == uno(mundo("CONTRATADO"), "NUEVA-1", HISTORIAL)
    # y la prueba si detecta el cambio cuando esos resultados ya eran pasado
    a, b = (uno(mundo(x, "2025-10-15"), "NUEVA-1", HISTORIAL) for x in ("DESIERTO", "CONTRATADO"))
    assert a != b


def test_historiales_nuevos():
    con = construir([
        proceso(1, "COMPRA-1", "2025-08-01", "DESIERTO", aviso="2025-08-10", participantes=4),
        proceso(2, "OTRA-1", "2025-08-05", aviso="2025-08-20", participantes=8),
        proceso(3, "TARDE-1", "2025-08-25", "DESIERTO", aviso="2025-09-30", participantes=90),  # aun no se conoce
        proceso(4, "COMPRA-2", "2025-09-01", "CONVOCADO", participantes=70)])                     # los propios no cuentan
    assert uno(con, "COMPRA-2", """anterior_dias, anterior_participantes, rubro_participantes, clase_n, clase_desiertas,
        provincia_n, provincia_desiertas, rubro_recientes, tasa_general""") == [(31, 4, 6, 2, 1, 2, 1, 1, 0.5)]
    assert uno(con, "COMPRA-1", "anterior_dias, anterior_participantes") == [(None, None)]


def test_metricas_en_casos_que_se_calculan_a_mano():
    perfecta = [(0.9, 1, 1), (0.8, 1, 1), (0.2, 0, 1), (0.1, 0, 1)]
    al_reves = [(1 - r, y, p) for r, y, p in perfecta]
    empatada = [(0.5, y, p) for _, y, p in perfecta]
    assert (m.gini(perfecta), m.gini(al_reves), m.gini(empatada)) == (1, -1, 0)
    assert (m.pr_auc(perfecta), m.pr_auc(empatada)) == (1, 0.5)
    assert m.precision_arriba(perfecta, 0.5) == 1 and m.precision_arriba(empatada, 0.25) == 0.5
    assert m.precision_arriba(perfecta, 0.75) == pytest.approx(2 / 3)
    assert m.calibracion(empatada) == 1 and m.brier(empatada) == 0.25


def test_el_peso_equivale_a_repetir_filas():
    pesadas = [(0.9, 1, 2), (0.5, 0, 3), (0.4, 1, 1)]
    repetidas = [(r, y, 1) for r, y, p in pesadas for _ in range(p)]
    for f in (m.gini, m.pr_auc, m.precision_arriba, m.calibracion, m.brier):
        assert f(pesadas) == pytest.approx(f(repetidas))


def test_intervalo_contiene_el_valor_y_es_repetible():
    filas = [(i / 200, int(i % 3 == 0), 1) for i in range(200)]
    entidades = [i // 4 for i in range(200)]
    bajo, alto = m.intervalo(filas, entidades, m.gini)
    assert bajo < m.gini(filas) < alto and (bajo, alto) == m.intervalo(filas, entidades, m.gini)
    assert m.intervalo(filas, entidades, m.gini, contra=filas) == (0, 0)  # contra si misma no hay diferencia


def test_regla_de_tres_claves_vuelve_a_la_de_dos_si_hay_pocos_casos():
    # 40 casos del rubro: 10 de otra entidad no alcanzan para una tasa propia
    casos = [proceso(i, f"P{i}-1", "2025-08-01", "DESIERTO" if i % 4 == 0 else "CONTRATADO", aviso="2025-08-20")
             for i in range(40)]
    con = construir([*casos, proceso(99, "V-1", "2026-03-05", "DESIERTO", aviso="2026-03-20")])
    assert reglas.predecir(con, [("rubro", "n_items > 5", "numero > 1"), reglas.RUBRO])[0][:2] == (0.25, 1)
    con.execute("UPDATE convocatoria SET tipo_entidad = 'salud' WHERE id IN ('prueba-0', 'prueba-1', 'prueba-99')")
    assert reglas.predecir(con, reglas.REGLAS["Rubro, tipo de entidad y primera o posterior"])[0][0] == 0.25


def test_reglas_con_items_no_los_pierden_si_hay_pocos_casos():
    casos = [proceso(i, f"P{i}-1", "2025-08-01", "DESIERTO" if i % 4 == 0 or i >= 40 else "CONTRATADO", aviso="2025-08-20")
             for i in range(80)]
    con = construir([*casos, proceso(99, "V-1", "2026-03-05", "DESIERTO", aviso="2026-03-20")])
    con.execute("""UPDATE convocatoria SET n_items = 3
                   WHERE id = 'prueba-99' OR id IN (SELECT 'prueba-' || i FROM range(40, 80) t(i))""")
    con.execute("UPDATE convocatoria SET rubro = 'otro' WHERE id = 'prueba-99'")
    con.execute("CREATE OR REPLACE TEMP VIEW variables AS SELECT * FROM convocatoria")
    # Nadie del rubro "otro" en entrenamiento: usa la tabla de items (de 2 a 4), no la tasa general de 62.5 %
    assert reglas.predecir(con, reglas.REGLAS["Rubro, ítems y primera o posterior"])[0][0] == 1
    con.execute("UPDATE convocatoria SET n_items = 1 WHERE id = 'prueba-99'")
    assert reglas.predecir(con, reglas.REGLAS["Rubro, ítems y primera o posterior"])[0][0] == 0.25


def test_las_particiones_dejan_90_dias_y_no_tocan_agosto():
    fin, inicio = date.fromisoformat(reglas.ENTRENA[1]), date.fromisoformat(reglas.VALIDA[0])
    assert inicio - fin >= timedelta(days=90)
    assert reglas.VALIDA[1] < reglas.PRUEBA[0] and reglas.PRUEBA[1] < armar.INICIO_EXAMEN


def test_el_examen_no_aporta_a_los_historiales_anteriores():
    def julio(resultado):
        return uno(construir([proceso(1, "EXAMEN-1", "2026-08-01", resultado, aviso="2026-08-03"),
                              proceso(2, "JULIO-1", "2026-07-31", "CONVOCADO")]), "JULIO-1", HISTORIAL)
    assert julio("DESIERTO") == julio("CONTRATADO") == [(0, 0, 0, 0, 0)]


def test_la_lista_del_examen_no_cambia_ni_guarda_resultados(tmp_path):
    ruta, filtro = tmp_path / "lista.csv", f"dia >= DATE '{armar.INICIO_EXAMEN}'"
    con = construir([proceso(1, "A-1", "2026-08-01", "DESIERTO", aviso="2026-08-20"), proceso(2, "B-1", "2026-07-31")])
    assert armar.reservar(con, ruta, filtro)[0] == 1  # entra aunque ya este resuelta
    assert ruta.read_text(encoding="utf-8").splitlines()[0] == "id,id_entidad,nomenclatura,dia"
    with pytest.raises(SystemExit):
        armar.reservar(construir([proceso(3, "C-1", "2026-08-05")]), ruta, filtro)
