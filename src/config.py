"""Rutas y constantes compartidas por todo el pipeline."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RAW = RAIZ / "data" / "raw"
PROCESADO = RAIZ / "data" / "processed"
BRONCE = PROCESADO / "bronce"
BASE = PROCESADO / "radar.duckdb"            # la que se consulta
CANDIDATA = PROCESADO / "candidata.duckdb"   # recien construida, sin aprobar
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
# Dia de la ultima recoleccion que declara el registro.
FECHA_RECOLECCION = "2026-10-04"
