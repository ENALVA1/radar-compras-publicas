"""Control 6: la cola de respuestas que decide una persona.

Uso:
  python -I riesgos/revision.py                                     muestra lo pendiente
  python -I riesgos/revision.py aprobar  ID "por que"
  python -I riesgos/revision.py corregir ID "por que" "texto nuevo"
  python -I riesgos/revision.py rechazar ID "por que"
"""
import json
import sys
from datetime import datetime
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent / "data" / "riesgos"
OPCIONES = {"aprobar": "aprobada", "corregir": "corregida", "rechazar": "rechazada"}


def lineas(ruta):
    return [json.loads(x) for x in ruta.read_text(encoding="utf-8").splitlines()] if ruta.exists() else []


def pendientes(carpeta=CARPETA):
    """La cola nunca se borra: lo decidido se anota aparte, y aqui se resta."""
    decididas = {d["id"] for d in lineas(carpeta / "decisiones.jsonl")}
    return [f for f in lineas(carpeta / "cola.jsonl") if f["id"] not in decididas]


def decidir(opcion, id_, razon, texto=None, carpeta=CARPETA):
    ficha = next((f for f in pendientes(carpeta) if f["id"] == id_), None)
    if ficha is None:
        raise SystemExit("Ese ID no está pendiente.")
    if len(razon.strip()) < 10:
        raise SystemExit("Escribe la razón: es lo que permite revisar tu decisión después.")
    if (opcion == "corregir") != bool(texto):
        raise SystemExit("El texto nuevo va solo con corregir.")
    decision = {"id": id_, "estado": OPCIONES[opcion], "razon": razon.strip(), "hora": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
                "respuesta": {"aprobar": ficha["borrador"]["respuesta"], "corregir": texto, "rechazar": None}[opcion]}
    with (carpeta / "decisiones.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(decision, ensure_ascii=False) + "\n")
    return decision


def main():
    match sys.argv[1:]:
        case []:
            for f in pendientes():
                print(f"\n{f['id']}  Motivo: {f['motivo']}\n  Pregunta: {f['pregunta']}")
                print(f"  Borrador: {f['borrador']['respuesta']}")
                for c in f["borrador"]["citas"]:
                    print(f"  Cita: {c['norma']} {c['articulo']}: {c['frase']}")
                for q in f["borrador"]["consultas"]:
                    print(f"  Consulta: {q}")
            print(f"\n{len(pendientes())} pendientes")
        case [opcion, id_, razon, *texto] if opcion in OPCIONES and len(texto) < 2:
            print(decidir(opcion, id_, razon, *texto)["estado"])
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()
