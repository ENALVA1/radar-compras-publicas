"""Escribe docs/modelo_seleccion.md con lo que midieron 05_elegir.py y 06_comprobar.py.

Uso:  python -I modelo/07_resultado.py
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data" / "modelo"


def tabla(cabecera, filas):
    return "\n".join(["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
                     + ["| " + " | ".join(map(str, f)) + " |" for f in filas])


def con_intervalo(v, por=1, d=3):
    return f"{por * v[0]:.{d}f} ({por * v[1]:.{d}f} a {por * v[2]:.{d}f})"


def redactar(sel, k, elegido):
    nombre = f"{elegido['grupo']}, {elegido['modelo']}"
    gana = next(t for t in sel if t["nombre"] == nombre)
    filas = [(f"**{t['nombre']}**" if t is gana else t["nombre"], con_intervalo(t["precision"], 100, 1),
              con_intervalo(t["pr_auc"]), con_intervalo(t["gini"], 1, 2), con_intervalo(t["calibracion"], 1, 2))
             for t in sel]
    f, d, todo, hist = k["futuro"], k["detalle"], k["peor_caso_todo"], k["peor_caso_historiales"]
    baraja = k["barajar"]
    return f"""# Fase 2: qué modelo se eligió

Generado por `modelo/07_resultado.py`. Solo usa entrenamiento (julio a noviembre de 2025) y validación (marzo y abril de 2026).
**La prueba de mayo y junio sigue sin abrirse**, así que estas cifras son optimistas: con ellas se eligió.

## Comparación en validación

Intervalos del 95 %, remuestreando entidades. A es lo que dice el aviso, B agrega los historiales y C, el texto.

{tabla(["Regla o modelo", "Desiertas en el 10 % de mayor riesgo %", "PR-AUC", "Gini", "Observadas / esperadas"], filas)}

**Elegido: {nombre}.** Frente a la mejor regla de cada métrica gana {100 * gana["dif_precision"][0]:.1f} puntos de precisión ({100 * gana["dif_precision"][1]:.1f} a {100 * gana["dif_precision"][2]:.1f})
y {gana["dif_pr_auc"][0]:.3f} de PR-AUC ({gana["dif_pr_auc"][1]:.3f} a {gana["dif_pr_auc"][2]:.3f}). La forma de elegir se escribió antes de la primera corrida: el más simple que
no pierda con claridad frente al mejor.

El dato de proyecto de inversión estuvo en la primera corrida y se quitó: hay dudas de si cambia después de publicar, y sin él el
modelo valida igual.

## Pruebas contra trampas

| Prueba | Resultado |
|---|---|
| Invertir todo lo que se supo desde el 2 de marzo y volver a entrenar | Cambian {f["cambian"]} de {f["convocatorias"]} riesgos de ese día |
| Control: invertir también lo de las dos semanas previas | Cambian {f["cambian_control"]} de {f["convocatorias"]} |
| Barajar las etiquetas de entrenamiento, 10 veces | Gini medio {sum(baraja) / len(baraja):.3f} (de {min(baraja):.3f} a {max(baraja):.3f}) |
| Dos corridas | {"Idénticas" if d["iguales"] else "DISTINTAS"} |
| Palabras que se escriban después del resultado, entre las {d["palabras"]:,} que usa | {len(d["palabras_de_despues"])} |
| Misma compra convocada otra vez: el texto es igual al de la desierta | {d["texto_igual_en_la_segunda"][1]:.0f} % de {d["texto_igual_en_la_segunda"][0]:,} |

**Peor caso de fechas.** Si cada resultado se hubiera conocido recién en la última actualización del registro:

{tabla(["Qué se cambia", "Precisión %", "PR-AUC", "Gini", "Observadas / esperadas", "Mejor regla: precisión %", "Mejor regla: PR-AUC"],
       [(n, *(f"{v:.{x}f}" for v, x in zip(p["modelo"], (1, 3, 2, 2), strict=True)), p["mejor_regla_precision"],
         f"{p['mejor_regla_pr_auc']:.3f}") for n, p in (("Solo los historiales", hist), ("También las filas para aprender", todo))])}

La ventaja sobre las reglas se mantiene en los dos casos.

## Lo que todavía no está bien

- **Exagera un poco el riesgo:** por cada desierta esperada hubo {gana["calibracion"][0]:.2f} ({gana["calibracion"][1]:.2f} a {gana["calibracion"][2]:.2f}). El criterio pide de 0.90 a 1.10, así que pasa por
  poco. La causa probable son los historiales de julio a noviembre de 2025, que aún incluyen la ley anterior, con menos desiertas.
- **En las compras largas falla la calibración:** {d["partes"]["largas"][5]:.2f}. Son {d["partes"]["largas"][0]:,} y parte de ellas sigue sin resultado.

{tabla(["Parte de la validación", "Convocatorias", "Desiertas %", "Precisión en el 10 % %", "PR-AUC", "Gini", "Observadas / esperadas"],
       [(n.capitalize(), f"{v[0]:,}", v[1], f"{100 * v[2]:.1f}", f"{v[3]:.3f}", f"{v[4]:.2f}", f"{v[5]:.2f}")
        for n, v in d["partes"].items()])}

Riesgo por grupos, de menor a mayor:

{tabla(["Grupo", "Convocatorias", "Riesgo esperado %", "Desiertas %"], [(i + 1, f"{g[0]:,}", g[1], g[2]) for i, g in enumerate(d["grupos"])])}

**Lectura honesta:** de cada 100 convocatorias marcadas como las más riesgosas, quedan desiertas unas {100 * gana["precision"][0]:.0f}; las otras {100 - 100 * gana["precision"][0]:.0f} no. Sirve
para decidir cuáles revisar primero, no para anunciar qué pasará con una compra.
"""  # noqa: E501  (texto en Markdown)


def main():
    leer = [json.loads(p.read_text(encoding="utf-8")) for p in
            (DATOS / "seleccion.json", DATOS / "comprobaciones.json", RAIZ / "modelo" / "elegido.json")]
    (RAIZ / "docs" / "modelo_seleccion.md").write_text(redactar(*leer), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
