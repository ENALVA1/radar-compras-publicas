"""El examen final: compras publicadas del 1 de agosto al 2 de octubre de 2026, con lo que paso hasta diciembre.

Uso, en este orden:
  python -I modelo/09_examen.py congelar   entrena, guarda el riesgo de las 11,215 en data/modelo y publica su huella
  python -I modelo/09_examen.py recibir    anota la huella de los archivos del portal y recien despues los abre: cuantas
                                           compras aparecen y que datos del aviso cambiaron. NO muestra resultados
  python -I modelo/09_examen.py abrir      compara con lo que paso y escribe docs/modelo_examen.json una sola vez

Los archivos se bajan a mano del portal y van en data/modelo/examen: AAAA-MM_seace_v3_json.zip y AAAA-MM_seace_v3.sha.
"""
import csv
import hashlib
import importlib
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import aprender as a
import duckdb
import metricas as m
import numpy as np
import pyarrow as pa
from reglas import MEJOR_AREA, MEJOR_PRECISION, UN_ITEM_AREA, UN_ITEM_PRECISION, aprende, entre, todas

import config as c

prueba, base, armar, bronce = map(importlib.import_module, ("08_prueba", "02_base", "03_convocatorias", "02_bronce"))
sha, escribir = prueba.sha, prueba.escribir

DATOS = c.RAIZ / "data" / "modelo"
COHORTE, SIN_RESOLVER = DATOS / "examen_cohorte.csv", DATOS / "examen_reservado.csv"
PREDICHO, PORTAL = DATOS / "examen_predicho.csv", DATOS / "examen"
CONGELADO, ARCHIVOS, ABIERTO = (AQUI / f"examen_{n}.json" for n in ("congelado", "archivos", "abierto"))
COPIAS, RESULTADO = c.RAIZ / "docs" / "modelo_examen_copias.json", c.RAIZ / "docs" / "modelo_examen.json"
ENTRENA, EXAMEN = ("2025-07-01", "2026-04-30"), ("2026-08-01", "2026-10-02")
MESES = ("2026-08", "2026-09")  # lo publicado el 1 y 2 de octubre cuenta en el total
ARCHIVOS_MINIMOS = ("2026-08", "2026-09", "2026-10")
CODIGO = (*prueba.CODIGO, "09_examen.py", "../src/02_bronce.py", "../src/03_plata_oro.py")
# Datos del aviso que se comparan entre las dos copias. "tiene_proyecto" no se usa: se quito por dudar de el
DEL_AVISO = (*a.PERMITIDAS["aviso"], "provincia", "clase", "dia", "tiene_proyecto", "descripcion")


def leer_csv(ruta):
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def codigo():
    return {n: sha((AQUI / n).read_bytes().replace(b"\r\n", b"\n")) for n in CODIGO}


def congelar(con):
    """Riesgo de TODAS las de la cohorte, tambien las anuladas: que algo se anule es un resultado."""
    if ARCHIVOS.exists() or ABIERTO.exists() or RESULTADO.exists():
        raise SystemExit("Ya se recibieron los archivos del portal: las predicciones no se pueden cambiar.")
    e = json.loads((AQUI / "elegido.json").read_text(encoding="utf-8"))
    filas, evaluadas = a.leer(con, aprende(ENTRENA, EXAMEN)), a.leer(con, entre(EXAMEN))
    lista = {f["id"]: f for f in leer_csv(COHORTE)}
    if set(evaluadas["id"]) != set(lista):
        raise SystemExit("La cohorte no es la que se reservo.")
    riesgo, ajustado, matriz = a.entrenar(e["modelo"], e["ajuste"], e["grupo"], filas)
    columnas = {"modelo": riesgo(evaluadas).tolist()}
    # Cada regla devuelve tambien el resultado; aqui se descarta y solo queda el riesgo
    columnas |= {n: [x[0] for x in f] for n, f in todas(con, ENTRENA, EXAMEN, "TRUE").items()}
    aviso = dict(con.execute(f"SELECT id, (procedimiento, n_items) FROM variables WHERE {entre(EXAMEN)}").fetchall())
    with open(PREDICHO, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "id_entidad", "nomenclatura", "dia", "procedimiento", "n_items", *columnas])
        for i, x in enumerate(evaluadas["id"]):
            w.writerow([*(lista[x][k] for k in ("id", "id_entidad", "nomenclatura", "dia")), *aviso[x],
                        *(repr(float(v[i])) for v in columnas.values())])
    escribir(CONGELADO, {
        "codigo": codigo(), "entrena": ENTRENA, "examen": EXAMEN, "filas_para_aprender": len(filas["y"]),
        "convocatorias": len(lista), "modelo": sha(ajustado.booster_.model_to_string().encode()),
        "matriz_para_aprender": sha(matriz(filas, True).toarray().tobytes()),
        "listas": {r.name: sha(r.read_bytes()) for r in (COHORTE, SIN_RESOLVER)}, "predicciones": sha(PREDICHO.read_bytes()),
        "versiones": prueba.huella({})["versiones"]})
    print(f"Congelado: {len(filas['y']):,} para aprender y {len(lista):,} predichas. No se miro ningun resultado de ellas.")


def verificar():
    """Las predicciones, las listas y el codigo deben ser los mismos que se congelaron."""
    if not CONGELADO.exists():
        raise SystemExit("Primero hay que congelar las predicciones.")
    antes = json.loads(CONGELADO.read_text(encoding="utf-8"))
    listas = {r.name: sha(r.read_bytes()) for r in (COHORTE, SIN_RESOLVER)}
    if (antes["codigo"], antes["listas"], antes["predicciones"]) != (codigo(), listas, sha(PREDICHO.read_bytes())):
        raise SystemExit("Algo cambio desde que se congelaron las predicciones.")


def huella_archivos():
    """SHA-256 de cada archivo tal como llego, sin abrirlo."""
    r = {}
    for ruta in sorted(PORTAL.glob("*_seace_v3*")):
        with open(ruta, "rb") as f:
            h = hashlib.file_digest(f, "sha256").hexdigest()
        r[ruta.name] = {"bytes": ruta.stat().st_size, "sha256": " ".join(h[i:i + 4] for i in range(0, 64, 4))}
    faltan = [x for x in ARCHIVOS_MINIMOS if f"{x}_seace_v3_json.zip" not in r]
    if faltan:
        raise SystemExit(f"Faltan archivos del portal: {', '.join(faltan)}")
    return r


def segunda_copia():
    """Pasa los archivos del portal a las mismas tablas y con las mismas consultas que la primera copia."""
    clave, filas = base.fase1.clave(), {k: [] for k in base.ESQUEMA}
    for ruta in sorted(PORTAL.glob("*_seace_v3_json.zip")):
        for proceso, _ in bronce.leer_portal(ruta):  # verifica el .sha publicado si esta al lado
            for tabla, fila in base.filas(proceso, 2026, clave):
                filas[tabla].append(fila)
    con = duckdb.connect(config=c.LIMITES)
    for tabla, campos in base.ESQUEMA.items():
        esquema = pa.schema(campos)
        columnas = zip(*filas[tabla], strict=True) if filas[tabla] else [[] for _ in campos]
        con.register("t", pa.table([pa.array(x, f.type) for x, f in zip(columnas, esquema, strict=True)], schema=esquema))
        con.execute(f"CREATE TABLE {tabla} AS SELECT * FROM t")
    con.execute(armar.CONVOCATORIAS)
    return con


def del_aviso(con):
    """(entidad, nomenclatura) -> datos del aviso. No incluye el estado."""
    columnas = ", ".join("trim(t.objeto)" if x == "descripcion" else f"v.{x}" for x in DEL_AVISO)
    return {f[:2]: f[2:] for f in con.execute(f"""SELECT v.id_entidad, v.nomenclatura, {columnas}
        FROM convocatoria v LEFT JOIN texto t ON t.ocid = v.id""").fetchall()}


def llave(fila):
    return fila["id_entidad"], fila["nomenclatura"]


def recibir(con):
    verificar()
    ahora = huella_archivos()
    if not ARCHIVOS.exists():
        escribir(ARCHIVOS, {"recibidos": datetime.now(UTC).isoformat(timespec="seconds"), "archivos": ahora}, nueva=True)
    elif json.loads(ARCHIVOS.read_text(encoding="utf-8"))["archivos"] != ahora:
        raise SystemExit("Los archivos no son los que se anotaron al recibirlos.")
    antes, despues = del_aviso(con), del_aviso(segunda_copia())
    cohorte, lista = [llave(f) for f in leer_csv(PREDICHO)], {llave(f) for f in leer_csv(SIN_RESOLVER)}
    abiertas = [k for k in cohorte if k in lista]
    ambas = [k for k in abiertas if k in despues]
    cambian = {n: sum(antes[k][i] != despues[k][i] for k in ambas) for i, n in enumerate(DEL_AVISO)}
    r = {"cohorte": len(cohorte), "aparecen": sum(k in despues for k in cohorte), "abiertas": len(abiertas),
         "abiertas_que_aparecen": len(ambas),
         "cambio_por_dato": {n: [x, round(100 * x / max(len(ambas), 1), 2)] for n, x in cambian.items()}}
    escribir(COPIAS, r)
    print(json.dumps(r, indent=1))


def evaluar(filas, estados, sin_resolver):
    """Aqui, y solo aqui, se miran los resultados. `estados` va por (entidad, nomenclatura)."""
    estado = np.array([estados.get(llave(f), "no aparece") for f in filas])
    y = (estado == "desierta").astype(float)
    unos = np.ones(len(y))
    nombres = [n for n in filas[0] if n not in ("id", "id_entidad", "nomenclatura", "dia", "procedimiento", "n_items")]
    todo = {n: np.column_stack([[float(f[n]) for f in filas], y, unos]) for n in nombres}
    modelo = todo.pop("modelo")
    entidad, mes = (np.array(x) for x in zip(*((f["id_entidad"], f["dia"][:7]) for f in filas), strict=True))
    larga = np.array([f["procedimiento"] in prueba.LARGAS for f in filas])
    un_item = np.array([int(f["n_items"]) == 1 for f in filas])
    abierta = np.array([llave(f) in sin_resolver for f in filas])
    sabida = np.isin(estado, ("desierta", "con proveedor"))

    def parte(cuales, *mejores):
        x = cuales & sabida
        return prueba.comparar(modelo[x], {n: f[x] for n, f in todo.items()}, entidad[x], *mejores)
    solo_uno = UN_ITEM_PRECISION, UN_ITEM_AREA
    r = {"estados": {n: dict(Counter(estado[x].tolist())) for n, x in (("cohorte", sabida | True), ("abiertas", abierta))},
         "total": parte(sabida), "un_item": parte(un_item, *solo_uno), "cortas": parte(~larga), "largas": parte(larga),
         "abiertas": parte(abierta), "abiertas_un_item": parte(abierta & un_item, *solo_uno)}
    r["meses"] = {k: {n: round(m.precision_arriba(f[(mes == k) & sabida]), 4)
                      for n, f in (("modelo", modelo), ("regla", todo[MEJOR_PRECISION]))} for k in MESES}
    r["condiciones"] = prueba.condiciones(r["total"], r["meses"])
    r["cumple"] = all(r["condiciones"].values())
    r["sirve_en_largas"] = prueba.sirve_en_largas(r["largas"])
    # Las que siguen abiertas, se anularon o no aparecen: los dos extremos de lo que podria haber pasado con ellas
    r["extremos"] = {}
    for caso, valor in (("todas desiertas", 1.0), ("ninguna desierta", 0.0)):
        for f in (modelo, *todo.values()):
            f[~sabida, 1] = valor
        r["extremos"][caso] = {n: {
            "precision": round(m.precision_arriba(modelo[x]), 4), "pr_auc": round(m.pr_auc(modelo[x]), 4),
            "calibracion": round(m.calibracion(modelo[x]), 4),
            "dif_precision": round(m.precision_arriba(modelo[x]) - m.precision_arriba(todo[MEJOR_PRECISION][x]), 4),
            "dif_pr_auc": round(m.pr_auc(modelo[x]) - m.pr_auc(todo[MEJOR_AREA][x]), 4)}
            for n, x in (("cohorte", sabida | True), ("abiertas", abierta))}
    return r


def abrir(_):
    if RESULTADO.exists():
        raise SystemExit("El examen ya tiene resultado y solo se abre una vez.")
    verificar()
    if not (ARCHIVOS.exists() and COPIAS.exists()):
        raise SystemExit("Primero hay que recibir los archivos.")
    if json.loads(ARCHIVOS.read_text(encoding="utf-8"))["archivos"] != huella_archivos():
        raise SystemExit("Los archivos no son los que se anotaron al recibirlos.")
    copias = json.loads(COPIAS.read_text(encoding="utf-8"))
    if copias["aparecen"] < 0.95 * copias["cohorte"]:
        raise SystemExit("Aparece menos del 95 % de la cohorte: hay que saber por que antes de mirar resultados.")
    sello = sha(CONGELADO.read_bytes().replace(b"\r\n", b"\n"))
    if not ABIERTO.exists():  # la marca se escribe ANTES de mirar
        escribir(ABIERTO, {"congelado": sello, "fecha": datetime.now(UTC).isoformat(timespec="seconds")}, nueva=True)
    elif json.loads(ABIERTO.read_text(encoding="utf-8"))["congelado"] != sello:
        raise SystemExit("El examen ya se abrio con otras predicciones.")
    estados = {f[:2]: f[2] for f in segunda_copia().execute(
        "SELECT id_entidad, nomenclatura, estado FROM convocatoria").fetchall()}
    r = evaluar(leer_csv(PREDICHO), estados, {llave(f) for f in leer_csv(SIN_RESOLVER)})
    escribir(RESULTADO, {"congelado": sello, **r}, nueva=True)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    orden = {"congelar": congelar, "recibir": recibir, "abrir": abrir}.get(" ".join(sys.argv[1:]))
    if not orden:
        raise SystemExit(__doc__)
    with duckdb.connect(str(DATOS / "base.duckdb"), read_only=True, config=c.LIMITES) as conexion:
        orden(conexion)
