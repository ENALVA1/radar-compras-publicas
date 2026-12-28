"""Descarga idempotente del archivo anual del registro de Open Contracting.

Uso:  python -I src/01_descargar.py [--forzar]

* Si el archivo existe y su SHA-256 coincide con el manifiesto, no descarga.
* Escribe a un .part y solo lo renombra tras comprobar tamano y gzip.
* El registro no publica un hash: el SHA-256 se calcula aqui. Sirve para
  detectar cambios locales, NO prueba que el origen sea correcto.
"""
import argparse
import gzip
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as c

BLOQUE = 1 << 20


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        while b := f.read(BLOQUE):
            h.update(b)
    return h.hexdigest()


def leer_manifiesto():
    if c.MANIFIESTO.exists():
        return json.loads(c.MANIFIESTO.read_text(encoding="utf-8"))
    return {}


def descargar(url, destino, intentos=4):
    """Baja con reintentos y pausa creciente. Un 4xx no se reintenta."""
    parcial = destino.with_suffix(destino.suffix + ".part")
    for n in range(1, intentos + 1):
        try:
            pet = urllib.request.Request(url, headers={"User-Agent": c.AGENTE})
            with urllib.request.urlopen(pet, timeout=120) as r, open(parcial, "wb") as f:
                esperado = int(r.headers.get("Content-Length") or 0)
                while b := r.read(BLOQUE):
                    f.write(b)
                meta = {"url_final": r.url, "modificado_en_origen": r.headers.get("Last-Modified")}
            real = parcial.stat().st_size
            if esperado and real != esperado:
                raise OSError(f"descarga incompleta: {real} de {esperado} bytes")
            with gzip.open(parcial) as g:  # leerlo entero valida el CRC del gzip
                while g.read(BLOQUE):
                    pass
            parcial.replace(destino)
            return meta
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise SystemExit(f"El servidor rechazo la descarga ({e.code}). No se insiste.")
            error = e
        except (OSError, EOFError) as e:
            error = e
        print(f"intento {n} fallo: {error}")
        if n < intentos:
            time.sleep(15 * n)
    raise SystemExit("No se pudo descargar.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--forzar", action="store_true", help="vuelve a descargar")
    forzar = p.parse_args().forzar

    nombre = f"oece_registro_{c.ANIO}.jsonl.gz"
    destino = c.RAW / nombre
    c.RAW.mkdir(parents=True, exist_ok=True)
    man = leer_manifiesto()
    if destino.exists() and not forzar:
        if man.get(nombre, {}).get("sha256") == sha256(destino):
            print("Sin cambios: el archivo ya existe y su hash coincide.")
            return
        raise SystemExit("El archivo local no coincide con el manifiesto. Revisalo o usa --forzar.")

    url = c.URL_REGISTRO.format(anio=c.ANIO)
    meta = descargar(url, destino)
    man[nombre] = {
        "periodo": str(c.ANIO),
        "fuente": "Open Contracting Partnership Data Registry (republica OECE)",
        "licencia": "CC BY 4.0",
        "url": url,
        **meta,
        "bytes": destino.stat().st_size,
        "sha256": sha256(destino),
        "origen_del_hash": "calculado localmente (el registro no publica hash)",
        "descargado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    c.MANIFIESTO.write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(man[nombre], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
