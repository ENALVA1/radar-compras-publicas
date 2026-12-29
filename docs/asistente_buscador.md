# ¿Qué buscador encuentra mejor los artículos?

Se buscó la respuesta de las 28 preguntas de desarrollo sobre la norma. Están escritas como las haría una persona común, sin las palabras de la ley.

| Buscador | Artículo correcto entre los 5 primeros | MRR | Segundos por pregunta |
|---|---|---|---|
| Palabras (BM25) | 7 de 28 (25 %) | 0.183 | 0.002 |
| **Significado (qwen3-embedding-0-6b)** | **21 de 28 (75 %)** | **0.561** | 0.26 |
| Mezcla de los dos (RRF) | 15 de 28 (54 %) | 0.420 | 0.26 |

El MRR promedia 1 dividido entre el puesto del primer artículo correcto: vale 1 si siempre sale primero.

**Se elige el de significado.** Acierta 50 puntos más que el de palabras (intervalo del 95 %: de 29 a 71). La mezcla empeora porque la gente
no usa las palabras de la ley: dice "partir una compra" y la norma dice "fraccionar". El buscador de palabras aporta sobre todo ruido.

## Lo que hay que saber

- **Un error propio.** La primera versión le daba al modelo una instrucción que mencionaba las compras públicas del Perú. Bajaba el acierto a
  15 de 28, y artículos sobre la entidad Perú Compras aparecían en muchas listas. Con la instrucción neutra del fabricante acierta 20, y sin instrucción, 21.
  Se usa sin instrucción por ser lo más simple.
- **El 75 % es algo optimista.** La instrucción se eligió con estas mismas preguntas, y son solo 28.
- **Todavía no alcanza.** Si el artículo no aparece, el asistente no puede responder bien. Fallan sobre todo preguntas muy alejadas del
  vocabulario legal, como "¿la pueden dejar fuera para siempre?" (inhabilitación definitiva). En la siguiente etapa el modelo de lenguaje
  podrá reformular la pregunta antes de buscar, y se medirá si eso ayuda.

Se repite con `python -I asistente/04_buscador.py`. Los puestos de cada pregunta están en [asistente_buscador.json](asistente_buscador.json).
