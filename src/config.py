"""Rutas y constantes compartidas por todo el pipeline."""
import json
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw"
PROCESADO = RAIZ / "data" / "processed"
BRONCE = PROCESADO / "bronce"
BASE = PROCESADO / "radar.duckdb"            # la que se consulta
CANDIDATA = PROCESADO / "candidata.duckdb"   # recien construida, sin aprobar
NUBE = RAIZ / "data" / "nube"           # archivos seudonimizados para Databricks
TABLERO = RAIZ / "data" / "tablero"     # tablas minimas para Power BI
CONTROLES = PROCESADO / "resultados_controles.json"
SQL = RAIZ / "sql"
DOCS = RAIZ / "docs"
# El manifiesto no contiene datos personales: se versiona como evidencia.
MANIFIESTO = DOCS / "manifiesto_datos.json"
# Clave secreta local para seudonimizar personas naturales (fuera de git).
CLAVE = RAIZ / ".secretos" / "hmac.key"

ANIO = 2026
URL_REGISTRO = (
    "https://data.open-contracting.org/en/publication/135/download"
    "?name={anio}.jsonl.gz"
)
# Cliente identificado de forma honesta y generica, sin datos personales.
AGENTE = "radar-compras-publicas/0.1 (proyecto academico)"

# Tope de recursos: si falta memoria, DuckDB usa disco en vez de fallar.
LIMITES = {"memory_limit": "5GB", "threads": 6, "temp_directory": str(PROCESADO / "tmp"),
           "preserve_insertion_order": False}
LIMA = timezone(timedelta(hours=-5))  # Peru no cambia de hora


def fecha_recoleccion() -> date:
    """Hasta que dia llegan los datos cargados (hora de Lima).

    Registro: fecha de modificacion en el origen, guardada en el manifiesto.
    Zip del portal bajado a mano: fecha del archivo, porque no trae otra.
    """
    manifiesto = json.loads(MANIFIESTO.read_text(encoding="utf-8")) if MANIFIESTO.exists() else {}
    fechas = []
    for ruta in RAW.glob("oece_registro_*.jsonl.gz"):
        modificado = manifiesto.get(ruta.name, {}).get("modificado_en_origen")
        if not modificado:
            raise SystemExit(f"El manifiesto no dice cuando se modifico {ruta.name}. Ejecuta src/01_descargar.py --forzar")
        fechas.append(parsedate_to_datetime(modificado))
    fechas += [datetime.fromtimestamp(r.stat().st_mtime, LIMA) for r in RAW.glob("*_seace_v3_json.zip")]
    if not fechas:
        raise SystemExit("No hay archivos en data/raw.")
    return max(fechas).astimezone(LIMA).date()
