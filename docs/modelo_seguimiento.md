# Fase 2: seguimiento del modelo

Generado por `modelo/10_seguimiento.py`. Un modelo se puede gastar: cambian las leyes, los precios o la forma de registrar. Esta tabla
muestra, mes a mes, si las compras nuevas se parecen a las que usó para aprender y si sigue acertando.

Es el modelo del examen final. Aprendió de 49,907 convocatorias publicadas hasta abril de 2026; su riesgo medio en ellas es 20.7 %.

| Mes | Convocatorias | Ya resueltas % | Riesgo medio % | PSI del riesgo | Observadas / esperadas | Precisión modelo % | Precisión regla % | Aviso |
|---|---|---|---|---|---|---|---|---|
| 2026-05 | 6,067 | 95.5 | 21.7 | 0.014 | 0.96 | 41.3 | 35.8 | ninguno |
| 2026-06 | 5,859 | 93.1 | 21.5 | 0.024 | 0.98 | 46.0 | 37.3 | ninguno |
| 2026-07 | 5,303 | 88.5 | 21.3 | 0.014 | – | – | – | ninguno |
| 2026-08 | 5,382 | 75.2 | 20.7 | 0.006 | – | – | – | ninguno |
| 2026-09 | 5,389 | 27.4 | 20.5 | 0.003 | – | – | – | ninguno |
| 2026-10 | 444 | 0.0 | 20.0 | 0.025 | – | – | – | ninguno |

Octubre solo tiene los días 1 y 2. **Precisión:** de cada 100 compras en el 10 % de mayor riesgo, cuántas quedaron desiertas.

## Cómo leerla

- **PSI** mide cuánto cambió una distribución. Es como comparar dos histogramas: cero es que son iguales, menos de 0.10 es poco y más
  de 0.25, mucho.
- **Observadas / esperadas:** 1 es perfecto. Menos de 1 es que el modelo exageró el riesgo.
- **Los aciertos solo se muestran en meses con al menos 90 % resuelto.** Las compras rápidas y las lentas no terminan igual, y
  un mes a medias daría una tasa engañosa.
- **De agosto en adelante no hay aciertos mientras el examen final esté cerrado.** Mirarlos antes lo echaría a perder.

## Qué datos se movieron más frente a entrenamiento

| Mes | Primero | Segundo | Tercero |
|---|---|---|---|
| 2026-05 | compras previas de la provincia (1.61) | desiertas previas de la provincia (0.42) | participantes habituales del rubro (0.20) |
| 2026-06 | compras previas de la provincia (0.92) | desiertas previas de la provincia (0.17) | participantes habituales del rubro (0.17) |
| 2026-07 | compras previas de la provincia (0.84) | desiertas previas de la provincia (0.32) | compras previas de esa clase de bien (0.27) |
| 2026-08 | participantes habituales del rubro (0.21) | desiertas previas de la provincia (0.18) | compras previas de esa clase de bien (0.17) |
| 2026-09 | compras previas de la provincia (0.79) | desiertas previas de la provincia (0.40) | participantes habituales del rubro (0.23) |
| 2026-10 | plazo de consultas (2.13) | compras previas de la provincia (0.83) | desiertas previas de la provincia (0.60) |

Entre paréntesis, el PSI de cada dato. No se mide el texto de la compra.

**Dos valores altos que se revisaron y no son una alarma:**

- **Compras previas de la provincia.** Cerca de una de cada cinco convocatorias es de la provincia de Lima, y todas las de un mismo día
  comparten casi el mismo conteo. Basta que ese número baje de unas 6,000 a 5,200 para que todas salten juntas de grupo. Sin Lima, el PSI
  de mayo baja de 1.61 a 0.11.
- **Plazo de consultas en octubre.** Son solo 444 convocatorias de dos días. No alcanza para decir que algo cambió.

## Qué hacer, escrito de antemano

| Si pasa esto | Se hace esto |
|---|---|
| El PSI del riesgo supera 0.25 | Revisar los datos antes de usar las predicciones |
| Observadas / esperadas sale de 0.90 a 1.10 dos meses seguidos | Recalibrar: corregir el nivel del riesgo sin cambiar el orden |
| La precisión baja de la mejor regla simple | Dejar de usar el modelo y volver a la regla |

## Límites

- Este modelo también aprendió de compras publicadas hasta abril cuyo resultado se conoció entre mayo y julio. Por eso sus aciertos de esos meses
  pueden salir algo mejores que en un uso real. **La cifra que vale es la de la prueba**, hecha con otro entrenamiento.
- El riesgo medio de entrenamiento se mide sobre las mismas filas con las que aprendió, lo que puede aumentar un poco el PSI.
- Todo sale de una sola copia de los datos, la del 4 de octubre de 2026. En un uso real habría que repetirlo con cada copia nueva.
