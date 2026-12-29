"""Escribe docs/modelo_seleccion.md con lo que midieron 05_elegir.py y 06_comprobar.py.

Uso:  python -I modelo/07_resultado.py
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data" / "modelo"


# Palabras genericas revisadas una por una: sin nombres propios ni lugares. Se exige que las usen 50 entidades o mas.
MAS = ("elaboracion", "expediente tecnico", "combustible", "sistema", "instalacion", "servidores", "unidades vehiculares",
       "concreto premezclado")
MENOS = ("acero corrugado", "avena", "puente", "infraestructura", "renovacion", "centro poblado", "seguros")
NOMBRES = {
    "numero": "Número de convocatoria", "items": "Número de ítems", "texto": "Texto de la compra",
    "tasa_clase": "Tasa previa de la clase de bien o servicio", "tasa_entidad": "Tasa previa de la entidad",
    "anterior_dias": "Días desde la convocatoria anterior", "participantes": "Participantes promedio del rubro en la zona",
    "anterior_participantes": "Participantes de la convocatoria anterior", "tasa_rubro": "Tasa previa del rubro en la zona",
    "casos_provincia": "Casos previos de la provincia", "tasa_provincia": "Tasa previa de la provincia",
    "casos_clase": "Casos previos de la clase", "procedimiento": "Procedimiento", "rubro": "Rubro"}


def tabla(cabecera, filas):
    return "\n".join(["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
                     + ["| " + " | ".join(map(str, f)) + " |" for f in filas])


def con_intervalo(v, por=1, d=3):
    return f"{por * v[0]:.{d}f} ({por * v[1]:.{d}f} a {por * v[2]:.{d}f})"


def redactar(sel, k, elegido, palabras):
    usadas = {p: (int(e), float(t)) for p, _, e, _, t in palabras}
    if pocas := [p for p in MAS + MENOS if p not in usadas or usadas[p][0] < 50]:
        raise SystemExit(f"Palabras que ya no se pueden publicar: {pocas}")
    it = k["por_items"]
    imp, psi, atraso = k["importancia"], k["psi"], {f[0]: f for f in k["retraso"]}
    (a0, a1), (b0, b1) = k["causas_del_salto"]["como_es"], k["causas_del_salto"]["sin_retraso"]
    nombre = f"{elegido['grupo']}, {elegido['modelo']}"
    gana = next(t for t in sel if t["nombre"] == nombre)
    filas = [(f"**{t['nombre']}**" if t is gana else t["nombre"], con_intervalo(t["precision"], 100, 1),
              con_intervalo(t["pr_auc"]), con_intervalo(t["gini"], 1, 2), con_intervalo(t["calibracion"], 1, 2))
             for t in sel]
    f, d, todo, hist = k["futuro"], k["detalle"], k["peor_caso_todo"], k["peor_caso_historiales"]
    baraja = k["barajar"]
    return f"""# Fase 2: qué modelo se eligió

Generado por `modelo/07_resultado.py`. Solo usa entrenamiento (julio a noviembre de 2025) y validación (marzo y abril de 2026).
**Estas cifras son optimistas, porque con ellas se eligió.** La prueba de mayo y junio estaba cerrada; su resultado está en
`docs/modelo_prueba.json`.

## Comparación en validación

Intervalos del 95 %, remuestreando entidades. A es lo que dice el aviso, B agrega los historiales y C, el texto.

{tabla(["Regla o modelo", "Desiertas en el 10 % de mayor riesgo %", "PR-AUC", "Gini", "Observadas / esperadas"], filas)}

**Elegido: {nombre}.** Frente a la mejor regla de cada métrica gana {100 * gana["dif_precision"][0]:.1f} puntos de precisión ({100 * gana["dif_precision"][1]:.1f} a {100 * gana["dif_precision"][2]:.1f})
y {gana["dif_pr_auc"][0]:.3f} de PR-AUC ({gana["dif_pr_auc"][1]:.3f} a {gana["dif_pr_auc"][2]:.3f}). La forma de elegir se escribió antes de la primera corrida: el más simple que
no pierda con claridad frente al mejor.

El dato de proyecto de inversión estuvo en la primera corrida y se quitó: hay dudas de si cambia después de publicar, y sin él el
modelo valida igual.

**Un cambio se decidió después de mirar la validación.** La segunda corrida exageraba el riesgo: hubo 0.92 desiertas por cada una
esperada. Desde entonces las tasas previas se usan menos la tasa general del día. La elección se repitió igual y ganó otro ajuste del
mismo modelo: {elegido["ajuste"]["n_estimators"]} árboles de {elegido["ajuste"]["num_leaves"]} hojas. Fue el último cambio de variables, con la prueba cerrada.

**Después se subió la vara, no el modelo.** Al medir qué mira el modelo se vio que el número de ítems pesa mucho, y ninguna regla lo
usaba. Se agregaron tres reglas que sí lo usan, con la prueba cerrada. La ventaja en precisión bajó de 10.8 a {100 * gana["dif_precision"][0]:.1f} puntos.

## Por qué exageraba

La tasa general de los historiales pasó de {a0:.1f} % en entrenamiento a {a1:.1f} % en validación. Hay dos causas:

- **La ley de 2025.** Los primeros historiales todavía incluyen meses con menos desiertas.
- **La fecha de la copia.** El 37 % de las desiertas entra al historial con la última actualización del registro. Las antiguas pudieron
  actualizarse muchos meses después; las recientes, solo hasta el 4 de octubre. El retraso del 10 % más lento baja de {atraso["2025-05"][5]:.0f} días
  en mayo de 2025 a {atraso["2026-04"][5]:.0f} en abril de 2026. Sin ese retraso el salto sería de {b1 - b0:.1f} puntos y no de {a1 - a0:.1f}.

**Límite:** la segunda causa también afecta al examen final. Restar la tasa general la corrige en gran parte, no del todo.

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

- **Parte de la ventaja viene de cómo se define "desierta".** En una compra de varios ítems basta que uno falle, y en el {it["parcial"]:.0f} % de esas
  desiertas otros sí tuvieron proveedor. Son solo {it["varios_items"]:,} convocatorias, pero ocupan el {it["varios_arriba"]:.0f} % de las marcadas como más riesgosas. Por eso se
  agregaron reglas que también miran los ítems. **Con un solo ítem**, frente a las mejores reglas de ese grupo, el modelo acierta {100 * it["precision"][0]:.1f} % frente a {100 * it["precision"][1]:.1f} % (ventaja de {100 * it["precision"][2]:.1f} a {100 * it["precision"][3]:.1f} puntos), con PR-AUC de
  {it["pr_auc"][0]:.3f} frente a {it["pr_auc"][1]:.3f}: sigue ganando, por menos. Los dos resultados se citan siempre juntos.
- **En las compras largas exagera el riesgo:** hubo {d["partes"]["largas"][5]:.2f} desiertas por cada una esperada. Son {d["partes"]["largas"][0]:,} y parte de ellas sigue sin
  resultado. Con la regla escrita en el diseño, hoy no se recomendaría usarlo en ellas.
- **Algunos datos cambian con el tiempo**, y el modelo puede envejecer. El PSI mide cuánto: menos de 0.10 es poco y más de 0.25, mucho.

{tabla(["Lo que más cambió de entrenamiento a validación", "PSI", "Promedio antes", "Promedio después"],
       [(NOMBRES[n], f"{v[0]:.2f}", *("" if x is None else f"{x:.2f}" for x in v[1:])) for n, v in list(psi.items())[:6]])}

Los participantes y los casos previos van en logaritmo.

{tabla(["Parte de la validación", "Convocatorias", "Desiertas %", "Precisión en el 10 % %", "PR-AUC", "Gini", "Observadas / esperadas"],
       [(n.capitalize(), f"{v[0]:,}", v[1], f"{100 * v[2]:.1f}", f"{v[3]:.3f}", f"{v[4]:.2f}", f"{v[5]:.2f}")
        for n, v in d["partes"].items()])}

Riesgo por grupos, de menor a mayor:

{tabla(["Grupo", "Convocatorias", "Riesgo esperado %", "Desiertas %"], [(i + 1, f"{g[0]:,}", g[1], g[2]) for i, g in enumerate(d["grupos"])])}

## Qué mira el modelo

Se desordena un dato en validación y se mide cuánto PR-AUC se pierde. Si no se pierde nada, el modelo casi no lo usa.

{tabla(["Dato", "PR-AUC que se pierde"], [(NOMBRES[n], f"{v[0]:.3f}") for n, v in imp.items() if n in NOMBRES][:8])}

Por grupos: lo que dice el aviso, {imp["GRUPO A, aviso"][0]:.3f}; los historiales, {imp["GRUPO B, historiales"][0]:.3f}; el texto, {imp["texto"][0]:.3f}. Los datos parecidos se
reemplazan entre sí, así que esto no se puede sumar ni leer como causa.

**Qué aprendió del texto.** LightGBM usa 50 temas, no palabras. Para entenderlo se miran las palabras con más peso en la regresión
logística. Solo se publican palabras genéricas que usan al menos 50 entidades:

{tabla(["Palabra", "Entidades", "Quedan desiertas %"], [(p, usadas[p][0], f"{usadas[p][1]:.0f}") for p in MAS + MENOS])}

Quedan desiertas más veces los estudios y expedientes técnicos, el combustible y los equipos que incluyen instalación. Menos, los
materiales comunes como el acero y los alimentos, y las obras de infraestructura.

**Lectura honesta:** de cada 100 convocatorias marcadas como las más riesgosas, quedan desiertas unas {100 * gana["precision"][0]:.0f}; las otras {100 - 100 * gana["precision"][0]:.0f} no. Sirve
para decidir cuáles revisar primero, no para anunciar qué pasará con una compra.
"""  # noqa: E501  (texto en Markdown)


def main():
    leer = [json.loads(p.read_text(encoding="utf-8")) for p in
            (DATOS / "seleccion.json", DATOS / "comprobaciones.json", RAIZ / "modelo" / "elegido.json")]
    leer.append([x.split(";") for x in (DATOS / "palabras.csv").read_text(encoding="utf-8").split("\n")])
    (RAIZ / "docs" / "modelo_seleccion.md").write_text(redactar(*leer), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
