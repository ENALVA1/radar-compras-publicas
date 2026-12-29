# Cómo se eligió la versión del asistente

## Regla, escrita antes de ver resultados

Cuatro modelos responden las mismas 60 preguntas de desarrollo. Gana el que tenga más respuestas correctas. Si empatan a 2
preguntas o menos, gana el que use menos tokens. Después se permiten como máximo 6 rondas de mejora, y se anotan todas,
también las que empeoran.

## Cómo se califica

- **Datos**: con código. Enteros exactos, porcentajes a 0.1 puntos y soles a 0.5 %.
- **Rechazos**: con código, según el campo `no_se`.
- **Norma**: un modelo juez, distinto del que responde, compara con la respuesta esperada. El artículo citado se revisa con código.
- **Mixtas**: necesitan las dos partes bien.

## Cambios en las preguntas y en el calificador

Estos cambios se hicieron **después de ver fallos**, así que pueden subir el puntaje sin que el asistente mejore. Por eso las
rondas se muestran con la clave original y con la nueva.

- N01, N16 y N21: una parte de la respuesta esperada pasó a ser un detalle no obligatorio, porque la pregunta no la pedía.
  N03 y N13 recibieron el mismo cambio, aunque no habían fallado en el modelo revisado.
- D12: la pregunta decía "¿dónde quedan más compras?" y la respuesta era un porcentaje. Ahora pregunta por el porcentaje.
- D05, D08, D12 y D14: solo se exige el primer valor, que es lo que pide la pregunta. Este cambio es anterior a la ronda 1.
- Mixtas: el juez marcaba mal respuestas correctas porque veía la cifra de compras como un añadido. Ahora califica solo la norma.

## Ronda 3: los cuatro modelos

| Modelo | Correctas | Norma (28) | Datos (16) | Mixtas (4) | Rechazos (12) | Sin respuesta | Artículo esperado | Segundos | Tokens |
|---|---|---|---|---|---|---|---|---|---|
| llama-4-maverick | 57 | 25 | 16 | 4 | 12 | 1 | 29 de 31 | 4.8 | 13,200 |
| **gpt-oss-120b** | **56** | 25 | 16 | 3 | 12 | 1 | 30 de 31 | 4.9 | **10,511** |
| gpt-oss-20b | 52 | 21 | 16 | 3 | 12 | 5 | 24 de 27 | 3.8 | 12,407 |
| qwen3-next-80b | 41 | 18 | 12 | 0 | 11 | 12 | 23 de 23 | 4.7 | 21,962 |

Los dos primeros empatan, así que gana el que usa menos tokens: **gpt-oss-120b**. El juez no era el mismo para todos, porque
nadie puede calificarse a sí mismo. Con un solo juez (qwen3-next) para los dos primeros, el resultado es igual: 57 y 56.

Segundos: mediana por pregunta, sin contar las esperas que impone la versión gratuita. Tokens: promedio por pregunta.

## Las rondas del modelo elegido

| Ronda | Clave original | Clave nueva | Tokens | Qué cambió |
|---|---|---|---|---|
| 1 | 46 | 49 | 6,899 | Primera versión |
| 2 | 52 | 53 | 8,616 | Citas copiadas de la norma, artículos completos, índice de la Ley, sin unir tablas, aviso por otros años |
| 3 | 54 | 56 | 10,511 | Dos fracciones que el PDF había perdido, valores válidos de cada columna, pedir todos los casos de una regla |
| 4 | 55 | 56 | 11,222 | Buscar excepciones, comprobar "días hábiles", quitar un ejemplo casi igual a la pregunta N18 |
| 5 | no se midió | 56 | 11,337 | La consulta explica que `casos` es el total revisado |

Todas usan el mismo calificador, por eso no coinciden con los primeros números que se vieron (47 y 51). En la ronda 1,
gpt-oss-20b sacó 41 y llama-4-maverick 44; en la 2, sacaron 53 y 52. La ronda 2 no se completó con qwen3-next.
Se paró en la ronda 5 de 6 posibles: seguir ajustando con las mismas 60 preguntas es memorizarlas.

## Ronda 6, la última: regla escrita antes de correrla

Solo cambia dos cosas generales, halladas al leer los fallos:

- **Asesoría legal** es pedir que se recomiende qué hacer, que se pronostique quién gana o que se redacte un documento. Contar un
  caso propio y preguntar qué permite, qué exige o qué plazo da la norma sí se responde.
- **Negar algo** ("no hay tope", "no está permitido") necesita una frase textual que lo diga. Si no la hay, el asistente busca otra
  vez con otras palabras; si sigue sin ella, dice que no lo encontró.

Se corre dos veces con las 60 preguntas. La ronda 5 sumó 113 (56 + 57). Si la ronda 6 suma menos de 113, se queda la ronda 5.

## Cuánto aporta cada parte

| Versión | Correctas | Norma | Datos | Mixtas | Rechazos | Citas válidas | Segundos | Tokens |
|---|---|---|---|---|---|---|---|---|
| A. Modelo solo | 22 | 10 | 0 | 0 | 12 | **0 de 27** | 3.7 | 701 |
| B. Una búsqueda, sin herramientas | 31 | 21 | 0 | 0 | 10 | 51 de 53 | 2.2 | 2,232 |
| C. Agente sin comprobaciones | 56 | 26 | 16 | 3 | 11 | 44 de 51 | 6.1 | 11,337 |
| D. Completo | 56 | 25 | 16 | 3 | 12 | 50 de 50 | 6.1 | 11,337 |
| D. Repetido | 57 | 26 | 16 | 3 | 12 | 51 de 51 | 3.9 | 10,193 |

- **Las comprobaciones no suben el puntaje.** Sirven para otra cosa: toda cita que se muestra existe. También frenaron una
  respuesta que atribuía al reglamento de 2018 los plazos del actual (R09). A cambio, bloquearon una respuesta correcta (N24).
- A y B no tienen acceso a las tablas, por eso sacan 0 en datos.
- C usa las mismas llamadas que D, pero califica la primera respuesta; sus tokens incluyen los reintentos.

## Revisión a mano

El juez calificó 30 respuestas de la ronda 5; las otras 30 se califican con código o no llegaron a responderse. Se leyeron
las 60. Hay acuerdo con el juez en 28 de 30:

- **N16**: la dio por buena, pero dice que se corrige antes de que venza la presentación de ofertas. La norma no dice eso.
- **N05**: la dio por buena, pero reduce los adelantos en bienes y servicios a un solo caso, y el reglamento permite más.

Con esa lectura, el resultado es **54 de 60**, no 56. El juez solo ve la respuesta esperada, no el artículo.
En la ronda 4, la lectura también halló una frase falsa que nadie detectó: presentaba el total de compras como si fueran
las desiertas (M01). Se corrigió en la ronda 5.

## Lo que sigue fallando

| Pregunta | Causa |
|---|---|
| N09 | Modelo: omite la prioridad de las empresas con personas con discapacidad |
| N18 | Modelo: la toma como asesoría legal y no responde |
| N24 | Comprobación demasiado estricta: la respuesta era correcta, pero la cita no incluía todas las cifras |
| M03 | SQL: suma participantes en vez de contar compras |
| N10 (solo al repetir) | Modelo: afirma que no hay tope y sí lo hay. Las comprobaciones no detectan una negación falsa |

## Límites

Estas 60 preguntas sirvieron para corregir, así que su resultado es optimista. El número que vale será el de la prueba final,
escrita aparte y guardada hasta congelar el asistente.
