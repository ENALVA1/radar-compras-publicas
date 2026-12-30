# ¿Qué buscador encuentra mejor los artículos?

Se buscó la respuesta de las 28 preguntas de desarrollo sobre la norma. Están escritas como las haría una persona común, sin las palabras de la ley.

| Buscador | Entre los 5 primeros | Entre los 10 | Entre los 20 | MRR |
|---|---|---|---|---|
| Palabras (BM25) | 7 | 10 | 12 | 0.183 |
| **Significado (qwen3-embedding-0-6b)** | 21 | 22 | 25 | 0.561 |
| Mezcla de los dos (RRF) | 15 | 18 | 23 | 0.420 |

Son preguntas acertadas de 28, contando artículos distintos. Buscar por palabras tarda 0.002 segundos; por significado, 0.26.
El MRR promedia 1 dividido entre el puesto del primer artículo correcto: vale 1 si siempre sale primero.

**Se elige el de significado.** Acierta 50 puntos más que el de palabras (intervalo del 95 %: de 29 a 71). La mezcla empeora porque la gente
no usa las palabras de la ley: dice "partir una compra" y la norma dice "fraccionar". El buscador de palabras aporta sobre todo ruido.

## Lo que hay que saber

- **Un error propio.** La primera versión le daba al modelo una instrucción que mencionaba las compras públicas del Perú. Bajaba el acierto a
  15 de 28, y artículos sobre la entidad Perú Compras aparecían en muchas listas. Con la instrucción neutra del fabricante acierta 20, y sin instrucción, 21.
  Se usa sin instrucción por ser lo más simple.
- **El 75 % es algo optimista.** La instrucción se eligió con estas mismas preguntas, y son solo 28.
- Al asistente se le entregan 10 artículos, así que importa la columna "entre los 10".

## ¿Ayuda traducir la pregunta a términos legales?

Un modelo de lenguaje reescribe la pregunta antes de buscar: "partir una compra" pasa a "fraccionamiento".

| Quién reescribe | Qué se busca | Entre los 5 | Entre los 10 | Entre los 20 | MRR |
|---|---|---|---|---|---|
| Nadie | Pregunta original | 21 | 22 | 25 | 0.561 |
| gpt-oss-20b | Solo la reescrita | 17 | 22 | 26 | 0.567 |
| gpt-oss-20b | Las dos juntas | 20 | 25 | 27 | 0.582 |
| gpt-oss-120b | Solo la reescrita | 24 | 26 | 26 | 0.659 |
| gpt-oss-120b | Las dos juntas | 25 | 26 | 26 | 0.633 |
| qwen3-next-80b-a3b-instruct | Solo la reescrita | 21 | 23 | 26 | 0.679 |
| qwen3-next-80b-a3b-instruct | Las dos juntas | 23 | 26 | 27 | 0.679 |
| llama-4-maverick | Solo la reescrita | 24 | 24 | 24 | 0.765 |
| llama-4-maverick | Las dos juntas | 22 | 25 | 27 | 0.676 |

**Sí ayuda.** Con las dos juntas, el artículo correcto está entre los 10 primeros en 25 o 26 de 28 preguntas; sin reescribir, en 22. El asistente
busca así. "Las dos juntas" suma los puestos de ambas listas y protege de una mala traducción.

La medición se repitió después de recuperar dos fórmulas que el PDF había perdido. Los tres buscadores dieron lo mismo. Las filas
con pregunta reescrita cambiaron hasta en 4 aciertos solo por volver a pedir la frase: el modelo no escribe siempre lo mismo.

Se repite con `python -I asistente/04_buscador.py`. Los puestos de cada pregunta están en [asistente_buscador.json](asistente_buscador.json).
