"""Capa bronce: cada proceso crudo a Parquet, sin modificar valores.

Uso:  python -I src/02_bronce.py

Fuentes aceptadas en data/raw (se cargan todas las que existan):
  * oece_registro_AAAA.jsonl.gz    registro de Open Contracting (una linea = un proceso)
  * AAAA-MM_seace_v3_json.zip      descarga manual del portal OECE; si al lado esta
                                   AAAA-MM_seace_v3.sha, se verifica. Ese SHA-256
                                   cubre el JSON DESCOMPRIMIDO, no el zip.

La columna `documento` guarda el JSON del proceso. En el registro es la linea
original, caracter por caracter; en el portal es el objeto compiledRelease
reescrito como texto (mismos valores, distinto espaciado).
"""
import gzip
import hashlib
import json
import re
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ijson
import pyarrow as pa
import pyarrow.parquet as pq

import config as c

ESQUEMA = pa.schema([
    ("ocid", pa.string()),
    ("mes_origen", pa.string()),       # AAAA-MM segun la regla del portal
    ("regla_mes", pa.string()),        # que fecha se uso
    ("fuente", pa.string()),
    ("archivo_origen", pa.string()),
    ("fecha_carga", pa.timestamp("s", tz="UTC")),
    ("documento", pa.string()),
])
LOTE = 4000


def mes_origen(proceso):
    """Regla que publica el portal para SEACE V3: mes de inicio de la
    convocatoria; si no existe, mes de publicacion del proceso."""
    t = proceso.get("tender") or {}
    inicio = (t.get("tenderPeriod") or {}).get("startDate")
    if inicio:
        return inicio[:7], "inicio_convocatoria"
    publicado = t.get("datePublished")
    if publicado:
        return publicado[:7], "fecha_publicacion"
    return None, "sin_fecha"


def leer_registro(ruta):
    with gzip.open(ruta, "rt", encoding="utf-8", newline="\n") as f:
        for linea in f:
            linea = linea.rstrip("\n")
            if linea:
                yield json.loads(linea), linea


def verificar_sha_portal(ruta_zip):
    ruta_sha = ruta_zip.with_name(ruta_zip.name.replace("_json.zip", ".sha"))
    with zipfile.ZipFile(ruta_zip) as z, z.open(z.namelist()[0]) as f:
        h = hashlib.sha256()
        while b := f.read(1 << 20):
            h.update(b)
    if not ruta_sha.exists():
        print(f"AVISO {ruta_zip.name}: sin archivo .sha, no se pudo verificar")
    elif ruta_sha.read_text().strip().lower() != h.hexdigest():
        raise SystemExit(f"{ruta_zip.name}: el hash no coincide con el publicado")
    return h.hexdigest()


def leer_portal(ruta_zip):
    verificar_sha_portal(ruta_zip)
    with zipfile.ZipFile(ruta_zip) as z, z.open(z.namelist()[0]) as f:
        for p in ijson.items(f, "records.item.compiledRelease", use_float=True):
            yield p, json.dumps(p, ensure_ascii=False)


def escribir(ruta, lector, fuente):
    destino = c.BRONCE / (re.sub(r"\.(jsonl\.gz|zip)$", "", ruta.name) + ".parquet")
    parcial = destino.with_suffix(".part")
    ahora = datetime.now(UTC).replace(microsecond=0)
    filas, total = [], 0

    def volcar(w):
        columnas = list(zip(*filas, strict=True))
        w.write_table(pa.table([pa.array(x, t) for x, t in zip(columnas, ESQUEMA.types, strict=True)], schema=ESQUEMA))
        filas.clear()

    with pq.ParquetWriter(parcial, ESQUEMA, compression="zstd") as w:
        for proceso, texto in lector(ruta):
            mes, regla = mes_origen(proceso)
            filas.append((proceso["ocid"], mes, regla, fuente, ruta.name, ahora, texto))
            total += 1
            if len(filas) == LOTE:
                volcar(w)
        if filas:
            volcar(w)
    parcial.replace(destino)
    print(f"{ruta.name}: {total:,} procesos -> {destino.name} ({destino.stat().st_size / 1e6:.0f} MB)")


def main():
    c.BRONCE.mkdir(parents=True, exist_ok=True)
    registro = sorted(c.RAW.glob("oece_registro_*.jsonl.gz"))
    portal = sorted(c.RAW.glob("*_seace_v3_json.zip"))
    if not registro and not portal:
        raise SystemExit("No hay archivos en data/raw. Ejecuta antes src/01_descargar.py")
    for r in registro:
        escribir(r, leer_registro, "registro_ocp")
    for r in portal:
        escribir(r, leer_portal, "portal_oece")


if __name__ == "__main__":
    main()
