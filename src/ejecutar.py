"""Corre todo el pipeline en orden y se detiene en el primer error.

Uso:  python -I src/ejecutar.py
"""
import subprocess
import sys
from pathlib import Path

PASOS = ("01_descargar.py", "02_bronce.py", "03_plata_oro.py", "04_controles.py", "05_reporte.py")

for paso in PASOS:
    print(f"\n=== {paso}", flush=True)
    if subprocess.run([sys.executable, "-I", str(Path(__file__).resolve().parent / paso)]).returncode:
        raise SystemExit(f"Detenido en {paso}. Los pasos siguientes no se ejecutaron.")
