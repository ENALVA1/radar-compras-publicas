# Fase 2: qué modelo se eligió

Generado por `modelo/07_resultado.py`. Solo usa entrenamiento (julio a noviembre de 2025) y validación (marzo y abril de 2026).
**Estas cifras son optimistas, porque con ellas se eligió.** La prueba de mayo y junio estaba cerrada; su resultado está en
`docs/modelo_prueba.json`.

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
| Ítems y primera o posterior | 35.8 (33.1 a 38.6) | 0.262 (0.248 a 0.277) | 0.14 (0.12 a 0.16) | 0.96 (0.91 a 1.01) |
| Rubro, ítems y primera o posterior | 35.8 (32.7 a 38.9) | 0.300 (0.282 a 0.318) | 0.23 (0.20 a 0.27) | 0.99 (0.94 a 1.04) |
| Procedimiento, ítems y primera o posterior | 36.7 (33.1 a 40.0) | 0.272 (0.254 a 0.290) | 0.12 (0.08 a 0.15) | 0.96 (0.92 a 1.02) |
| Tasa previa de la entidad | 28.1 (25.3 a 31.8) | 0.237 (0.221 a 0.257) | 0.14 (0.10 a 0.18) | 0.88 (0.84 a 0.92) |
| Tasa previa del rubro en la zona | 27.7 (24.8 a 30.4) | 0.244 (0.227 a 0.261) | 0.15 (0.12 a 0.18) | 0.97 (0.93 a 1.02) |
| A, Regresión logística | 38.9 (35.7 a 41.5) | 0.311 (0.291 a 0.333) | 0.24 (0.21 a 0.28) | 0.99 (0.94 a 1.04) |
| A, LightGBM | 40.6 (36.8 a 43.5) | 0.336 (0.314 a 0.360) | 0.28 (0.25 a 0.31) | 1.00 (0.96 a 1.05) |
| A+B, Regresión logística | 40.6 (37.4 a 44.5) | 0.332 (0.311 a 0.357) | 0.28 (0.25 a 0.32) | 0.98 (0.93 a 1.02) |
| A+B, LightGBM | 41.3 (38.6 a 44.2) | 0.360 (0.339 a 0.382) | 0.31 (0.27 a 0.34) | 0.99 (0.94 a 1.03) |
| A+B+C, Regresión logística | 41.6 (38.5 a 45.2) | 0.338 (0.317 a 0.364) | 0.30 (0.27 a 0.34) | 0.98 (0.93 a 1.03) |
| **A+B+C, LightGBM** | 44.9 (41.8 a 47.8) | 0.372 (0.351 a 0.394) | 0.32 (0.29 a 0.36) | 0.99 (0.94 a 1.04) |

**Elegido: A+B+C, LightGBM.** Frente a la mejor regla de cada métrica gana 8.2 puntos de precisión (5.0 a 11.6)
y 0.072 de PR-AUC (0.057 a 0.089). La forma de elegir se escribió antes de la primera corrida: el más simple que
no pierda con claridad frente al mejor.

El dato de proyecto de inversión estuvo en la primera corrida y se quitó: hay dudas de si cambia después de publicar, y sin él el
modelo valida igual.

**Un cambio se decidió después de mirar la validación.** La segunda corrida exageraba el riesgo: hubo 0.92 desiertas por cada una
esperada. Desde entonces las tasas previas se usan menos la tasa general del día. La elección se repitió igual y ganó otro ajuste del
mismo modelo: 400 árboles de 7 hojas. Fue el último cambio de variables, con la prueba cerrada.

**Después se subió la vara, no el modelo.** Al medir qué mira el modelo se vio que el número de ítems pesa mucho, y ninguna regla lo
usaba. Se agregaron tres reglas que sí lo usan, con la prueba cerrada. La ventaja en precisión bajó de 10.8 a 8.2 puntos.

## Por qué exageraba

La tasa general de los historiales pasó de 18.3 % en entrenamiento a 21.1 % en validación. Hay dos causas:

- **La ley de 2025.** Los primeros historiales todavía incluyen meses con menos desiertas.
- **La fecha de la copia.** El 37 % de las desiertas entra al historial con la última actualización del registro. Las antiguas pudieron
  actualizarse muchos meses después; las recientes, solo hasta el 4 de octubre. El retraso del 10 % más lento baja de 211 días
  en mayo de 2025 a 118 en abril de 2026. Sin ese retraso el salto sería de 1.7 puntos y no de 2.7.

**Límite:** la segunda causa también afecta al examen final. Restar la tasa general la corrige en gran parte, no del todo.

## Pruebas contra trampas

| Prueba | Resultado |
|---|---|
| Invertir todo lo que se supo desde el 2 de marzo y volver a entrenar | Cambian 0 de 216 riesgos de ese día |
| Control: invertir también lo de las dos semanas previas | Cambian 216 de 216 |
| Barajar las etiquetas de entrenamiento, 10 veces | Gini medio -0.008 (de -0.048 a 0.042) |
| Dos corridas | Idénticas |
| Palabras que se escriban después del resultado, entre las 3,699 que usa | 0 |
| Misma compra convocada otra vez: el texto es igual al de la desierta | 92 % de 4,676 |

**Peor caso de fechas.** Si cada resultado se hubiera conocido recién en la última actualización del registro:

| Qué se cambia | Precisión % | PR-AUC | Gini | Observadas / esperadas | Mejor regla: precisión % | Mejor regla: PR-AUC |
|---|---|---|---|---|---|---|
| Solo los historiales | 43.3 | 0.368 | 0.33 | 1.00 | 36.7 | 0.300 |
| También las filas para aprender | 42.4 | 0.359 | 0.31 | 0.89 | 36.4 | 0.303 |

La ventaja sobre las reglas se mantiene en los dos casos.

## Lo que todavía no está bien

- **Parte de la ventaja viene de cómo se define "desierta".** En una compra de varios ítems basta que uno falle, y en el 71 % de esas
  desiertas otros sí tuvieron proveedor. Son solo 601 convocatorias, pero ocupan el 28 % de las marcadas como más riesgosas. Por eso se
  agregaron reglas que también miran los ítems. **Con un solo ítem**, frente a las mejores reglas de ese grupo, el modelo acierta 37.1 % frente a 29.7 % (ventaja de 4.2 a 11.5 puntos), con PR-AUC de
  0.295 frente a 0.246: sigue ganando, por menos. Los dos resultados se citan siempre juntos.
- **En las compras largas exagera el riesgo:** hubo 0.77 desiertas por cada una esperada. Son 1,113 y parte de ellas sigue sin
  resultado. Con la regla escrita en el diseño, hoy no se recomendaría usarlo en ellas.
- **Algunos datos cambian con el tiempo**, y el modelo puede envejecer. El PSI mide cuánto: menos de 0.10 es poco y más de 0.25, mucho.

| Lo que más cambió de entrenamiento a validación | PSI | Promedio antes | Promedio después |
|---|---|---|---|
| Participantes promedio del rubro en la zona | 0.30 | 2.71 | 2.51 |
| Casos previos de la provincia | 0.26 | 6.14 | 5.87 |
| Tasa previa de la provincia | 0.13 | 0.00 | 0.00 |
| Casos previos de la clase | 0.12 | 3.48 | 3.51 |
| Procedimiento | 0.11 |  |  |
| Rubro | 0.10 |  |  |

Los participantes y los casos previos van en logaritmo.

| Parte de la validación | Convocatorias | Desiertas % | Precisión en el 10 % % | PR-AUC | Gini | Observadas / esperadas |
|---|---|---|---|---|---|---|
| Marzo | 6,123 | 19.3 | 43.6 | 0.364 | 0.32 | 1.00 |
| Abril | 5,792 | 20.3 | 46.1 | 0.381 | 0.33 | 0.99 |
| Cortas | 10,802 | 20.3 | 46.6 | 0.383 | 0.33 | 1.02 |
| Largas | 1,113 | 14.6 | 27.9 | 0.240 | 0.28 | 0.77 |

Riesgo por grupos, de menor a mayor:

| Grupo | Convocatorias | Riesgo esperado % | Desiertas % |
|---|---|---|---|
| 1 | 1,192 | 9.0 | 8.4 |
| 2 | 1,192 | 11.6 | 12.0 |
| 3 | 1,192 | 13.3 | 12.3 |
| 4 | 1,192 | 15.0 | 15.8 |
| 5 | 1,192 | 16.8 | 16.9 |
| 6 | 1,191 | 18.8 | 17.9 |
| 7 | 1,191 | 21.0 | 19.5 |
| 8 | 1,191 | 23.9 | 21.7 |
| 9 | 1,191 | 28.3 | 28.6 |
| 10 | 1,191 | 41.9 | 44.9 |

## Qué mira el modelo

Se desordena un dato en validación y se mide cuánto PR-AUC se pierde. Si no se pierde nada, el modelo casi no lo usa.

| Dato | PR-AUC que se pierde |
|---|---|
| Número de convocatoria | 0.079 |
| Número de ítems | 0.066 |
| Texto de la compra | 0.024 |
| Tasa previa de la clase de bien o servicio | 0.019 |
| Tasa previa de la entidad | 0.019 |
| Días desde la convocatoria anterior | 0.009 |
| Participantes de la convocatoria anterior | 0.003 |
| Tasa previa del rubro en la zona | 0.003 |

Por grupos: lo que dice el aviso, 0.117; los historiales, 0.072; el texto, 0.024. Los datos parecidos se
reemplazan entre sí, así que esto no se puede sumar ni leer como causa.

**Qué aprendió del texto.** LightGBM usa 50 temas, no palabras. Para entenderlo se miran las palabras con más peso en la regresión
logística. Solo se publican palabras genéricas que usan al menos 50 entidades:

| Palabra | Entidades | Quedan desiertas % |
|---|---|---|
| elaboracion | 609 | 34 |
| expediente tecnico | 526 | 31 |
| combustible | 364 | 32 |
| sistema | 578 | 25 |
| instalacion | 415 | 26 |
| servidores | 114 | 33 |
| unidades vehiculares | 101 | 38 |
| concreto premezclado | 58 | 33 |
| acero corrugado | 115 | 1 |
| avena | 119 | 3 |
| puente | 579 | 17 |
| infraestructura | 281 | 17 |
| renovacion | 631 | 16 |
| centro poblado | 844 | 17 |
| seguros | 78 | 13 |

Quedan desiertas más veces los estudios y expedientes técnicos, el combustible y los equipos que incluyen instalación. Menos, los
materiales comunes como el acero y los alimentos, y las obras de infraestructura.

**Lectura honesta:** de cada 100 convocatorias marcadas como las más riesgosas, quedan desiertas unas 45; las otras 55 no. Sirve
para decidir cuáles revisar primero, no para anunciar qué pasará con una compra.
