# Fase 2: qué modelo se eligió

Generado por `modelo/07_resultado.py`. Solo usa entrenamiento (julio a noviembre de 2025) y validación (marzo y abril de 2026).
**La prueba de mayo y junio sigue sin abrirse**, así que estas cifras son optimistas: con ellas se eligió.

## Comparación en validación

Intervalos del 95 %, remuestreando entidades. A es lo que dice el aviso, B agrega los historiales y C, el texto.

| Regla o modelo | Desiertas en el 10 % de mayor riesgo % | PR-AUC | Gini | Observadas / esperadas |
|---|---|---|---|---|
| Primera o posterior | 32.7 (29.9 a 35.3) | 0.224 (0.213 a 0.237) | 0.10 (0.08 a 0.12) | 0.97 (0.92 a 1.02) |
| Procedimiento y primera o posterior | 34.2 (31.2 a 37.0) | 0.234 (0.219 a 0.250) | 0.09 (0.06 a 0.12) | 0.98 (0.93 a 1.03) |
| Tipo de entidad y primera o posterior | 33.9 (30.5 a 37.1) | 0.252 (0.234 a 0.270) | 0.14 (0.10 a 0.18) | 0.98 (0.93 a 1.03) |
| Rubro y primera o posterior | 32.0 (29.0 a 34.8) | 0.263 (0.246 a 0.279) | 0.21 (0.17 a 0.24) | 0.99 (0.94 a 1.04) |
| Rubro, tipo de entidad y primera o posterior | 31.2 (28.1 a 34.2) | 0.269 (0.249 a 0.289) | 0.22 (0.19 a 0.25) | 1.00 (0.95 a 1.05) |
| Rubro, procedimiento y primera o posterior | 32.4 (29.5 a 35.4) | 0.264 (0.246 a 0.281) | 0.20 (0.17 a 0.23) | 0.99 (0.94 a 1.04) |
| Tasa previa de la entidad | 28.1 (25.3 a 31.8) | 0.237 (0.221 a 0.257) | 0.14 (0.10 a 0.18) | 0.88 (0.84 a 0.92) |
| Tasa previa del rubro en la zona | 27.7 (24.8 a 30.4) | 0.244 (0.227 a 0.261) | 0.15 (0.12 a 0.18) | 0.97 (0.93 a 1.02) |
| A, Regresión logística | 38.9 (35.7 a 41.5) | 0.311 (0.291 a 0.333) | 0.24 (0.21 a 0.28) | 0.99 (0.94 a 1.04) |
| A, LightGBM | 40.6 (36.8 a 43.5) | 0.336 (0.314 a 0.360) | 0.28 (0.25 a 0.31) | 1.00 (0.96 a 1.05) |
| A+B, Regresión logística | 41.2 (37.8 a 44.6) | 0.335 (0.314 a 0.359) | 0.28 (0.25 a 0.32) | 0.91 (0.86 a 0.95) |
| A+B, LightGBM | 41.5 (38.2 a 44.5) | 0.352 (0.330 a 0.374) | 0.28 (0.25 a 0.31) | 0.88 (0.84 a 0.92) |
| A+B+C, Regresión logística | 41.5 (38.7 a 45.7) | 0.342 (0.321 a 0.367) | 0.31 (0.28 a 0.34) | 0.92 (0.87 a 0.96) |
| **A+B+C, LightGBM** | 42.9 (40.4 a 46.3) | 0.370 (0.351 a 0.392) | 0.32 (0.29 a 0.35) | 0.92 (0.87 a 0.96) |

**Elegido: A+B+C, LightGBM.** Frente a la mejor regla de cada métrica gana 8.7 puntos de precisión (5.4 a 12.5)
y 0.101 de PR-AUC (0.084 a 0.119). La forma de elegir se escribió antes de la primera corrida: el más simple que
no pierda con claridad frente al mejor.

El dato de proyecto de inversión estuvo en la primera corrida y se quitó: hay dudas de si cambia después de publicar, y sin él el
modelo valida igual.

## Pruebas contra trampas

| Prueba | Resultado |
|---|---|
| Invertir todo lo que se supo desde el 2 de marzo y volver a entrenar | Cambian 0 de 216 riesgos de ese día |
| Control: invertir también lo de las dos semanas previas | Cambian 216 de 216 |
| Barajar las etiquetas de entrenamiento, 10 veces | Gini medio -0.004 (de -0.063 a 0.058) |
| Dos corridas | Idénticas |
| Palabras que se escriban después del resultado, entre las 3,699 que usa | 0 |
| Misma compra convocada otra vez: el texto es igual al de la desierta | 92 % de 4,676 |

**Peor caso de fechas.** Si cada resultado se hubiera conocido recién en la última actualización del registro:

| Qué se cambia | Precisión % | PR-AUC | Gini | Observadas / esperadas | Mejor regla: precisión % | Mejor regla: PR-AUC |
|---|---|---|---|---|---|---|
| Solo los historiales | 42.3 | 0.367 | 0.33 | 0.98 | 34.2 | 0.269 |
| También las filas para aprender | 42.3 | 0.356 | 0.32 | 0.86 | 34.2 | 0.261 |

La ventaja sobre las reglas se mantiene en los dos casos.

## Lo que todavía no está bien

- **Exagera un poco el riesgo:** por cada desierta esperada hubo 0.92 (0.87 a 0.96). El criterio pide de 0.90 a 1.10, así que pasa por
  poco. La causa probable son los historiales de julio a noviembre de 2025, que aún incluyen la ley anterior, con menos desiertas.
- **En las compras largas falla la calibración:** 0.70. Son 1,113 y parte de ellas sigue sin resultado.

| Parte de la validación | Convocatorias | Desiertas % | Precisión en el 10 % % | PR-AUC | Gini | Observadas / esperadas |
|---|---|---|---|---|---|---|
| Marzo | 6,123 | 19.3 | 40.8 | 0.365 | 0.32 | 0.90 |
| Abril | 5,792 | 20.3 | 44.9 | 0.377 | 0.33 | 0.93 |
| Cortas | 10,802 | 20.3 | 44.7 | 0.381 | 0.33 | 0.94 |
| Largas | 1,113 | 14.6 | 27.0 | 0.250 | 0.28 | 0.70 |

Riesgo por grupos, de menor a mayor:

| Grupo | Convocatorias | Riesgo esperado % | Desiertas % |
|---|---|---|---|
| 1 | 1,192 | 10.3 | 7.9 |
| 2 | 1,192 | 13.4 | 11.9 |
| 3 | 1,192 | 15.4 | 13.3 |
| 4 | 1,192 | 17.1 | 15.9 |
| 5 | 1,192 | 18.7 | 16.8 |
| 6 | 1,191 | 20.4 | 17.4 |
| 7 | 1,191 | 22.6 | 20.2 |
| 8 | 1,191 | 25.4 | 22.3 |
| 9 | 1,191 | 29.6 | 29.6 |
| 10 | 1,191 | 42.6 | 42.9 |

**Lectura honesta:** de cada 100 convocatorias marcadas como las más riesgosas, quedan desiertas unas 43; las otras 57 no. Sirve
para decidir cuáles revisar primero, no para anunciar qué pasará con una compra.
