"""Descarga el archivo 2025 del mismo registro que usa la fase 1.

Uso:  python -I modelo/01_descargar_2025.py

Va a data/modelo y no a data/raw: la fase 1 lee todo lo que hay en data/raw y sus cifras no deben cambiar.
Usa la misma funcion de descarga (reintentos, tamano y gzip comprobados) y anota el SHA-256 en su propio manifiesto.
"""
import importlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import config as c

descarga = importlib.import_module("01_descargar")
ANIO = 2025
CARPETA = c.RAIZ / "data" / "modelo"
DESTINO = CARPETA / f"oece_registro_{ANIO}.jsonl.gz"
MANIFIESTO = c.DOCS / "modelo_manifiesto.json"


def main():
    CARPETA.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFIESTO.read_text(encoding="utf-8")) if MANIFIESTO.exists() else {}
    if DESTINO.exists():
        if man.get(DESTINO.name, {}).get("sha256") == descarga.sha256(DESTINO):
            print("Sin cambios: el archivo ya existe y su hash coincide.")
            return
        raise SystemExit("El archivo local no coincide con el manifiesto.")
    url = c.URL_REGISTRO.format(anio=ANIO)
    meta = descarga.descargar(url, DESTINO)
    man[DESTINO.name] = {
        "periodo": str(ANIO), "fuente": "Open Contracting Partnership Data Registry (republica OECE)",
        "licencia": "CC BY 4.0", "url": url, **meta, "bytes": DESTINO.stat().st_size,
        "sha256": descarga.sha256(DESTINO), "origen_del_hash": "calculado localmente (el registro no publica hash)",
        "descargado_utc": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    MANIFIESTO.write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(man[DESTINO.name], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
