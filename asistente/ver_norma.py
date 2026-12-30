"""Imprime, tal cual, el texto completo de una lista de articulos, disposiciones y definiciones. Sirve para revisar la clave.

Uso:  python -I asistente/ver_norma.py L30 R142 L-DCF23 R-DCT4 R-DEF85
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agente as ag
import examen


def main():
    norma = ag.Norma(json.loads((ag.DATOS / "norma" / "norma.json").read_text(encoding="utf-8")), None, None)
    for codigo in sys.argv[1:]:
        clave = examen.articulo(codigo, norma.textos)
        print(f"===== {codigo}: {norma.nombres[clave]} =====\n{norma.textos[clave]}\n")


if __name__ == "__main__":
    main()
