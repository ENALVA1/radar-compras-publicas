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
| 5 | no se midió | 56 y 57 | 11,337 | La consulta explica que `casos` es el total revisado |
| 6 | no se midió | 58 y 55 | 11,749 | Asesoría legal mejor definida; negar algo exige una cita |
| 7, fuera de plan | no se midió | 58 y 57 | 11,016 | Puede abrir y citar disposiciones y definiciones |

Todas usan el mismo calificador, por eso no coinciden con los primeros números que se vieron (47 y 51). En la ronda 1,
gpt-oss-20b sacó 41 y llama-4-maverick 44; en la 2, sacaron 53 y 52. La ronda 2 no se completó con qwen3-next.
El límite eran seis; la 7 corrige un defecto y se explica abajo. Seguir ajustando con las mismas 60 preguntas es memorizarlas.

## Ronda 6: regla escrita antes de correrla

Solo cambia dos cosas generales, halladas al leer los fallos:

- **Asesoría legal** es pedir que se recomiende qué hacer, que se pronostique quién gana o que se redacte un documento. Contar un
  caso propio y preguntar qué permite, qué exige o qué plazo da la norma sí se responde.
- **Negar algo** ("no hay tope", "no está permitido") necesita una frase textual que lo diga. Si no la hay, el asistente busca otra
  vez con otras palabras; si sigue sin ella, dice que no lo encontró.

Se corre dos veces con las 60 preguntas. La ronda 5 sumó 113 (56 + 57). Si la ronda 6 suma menos de 113, se queda la ronda 5.

**Resultado:** 58 y 55, suma 113. Es exactamente lo mismo que la ronda 5, así que según la regla se queda la ronda 6. No es una
mejora demostrada: N18 ya se responde, aunque no siempre sin errores, y otras preguntas suben y bajan de una corrida a otra.

## Ronda 7, fuera de plan: regla escrita antes de correrla

**Rompe el límite de seis rondas.** Se hace porque hay un defecto, no para subir el puntaje: el diseño promete responder sobre la Ley y el
Reglamento, y 172 partes de la norma (41 disposiciones de la Ley, 37 del Reglamento y 94 definiciones) se podían encontrar, pero no abrir
ni citar.

**De dónde salió.** De dos lugares, y uno es la propia prueba final:

- Un ensayo del examen con preguntas inventadas. A "¿Qué es la buena pro?" respondió que estaba fuera de su tema. Se repitió tres veces y las
  tres rechazó sin buscar nada: cree que explicar un término no le toca.
- El ejemplo de formato de la clave de la prueba final, que nombraba una disposición del Reglamento (R-DCF14). No se vio la pregunta, pero sí
  se supo así que **al menos una de las 80 depende de una disposición**. Por eso el resultado final se publicará con y sin las preguntas de ese
  tipo. Al preparar el arreglo se vio el título de esa disposición en una lista; su texto no se leyó.

**Qué cambia, y nada más:** (1) las disposiciones y definiciones se pueden abrir y citar con un código, y pasan la misma comprobación de frase
textual; (2) una línea en las instrucciones: explicar un término de compras públicas sí es parte del tema.

**Se queda si cumple todo esto; si no, vuelve la ronda 6 y la limitación se declara:**

1. Pasan las pruebas automáticas.
2. Responde bien al menos 8 de 10 preguntas nuevas: 5 de definiciones y 5 de disposiciones (`asistente/preguntas_ronda7.json`). Se leen a mano.
3. La suma de dos corridas con las 60 no baja de 110. Una corrida de 55 ya se vio como variación normal.

**Resultado: se cumple y se queda la ronda 7.**

| Condición | Resultado |
|---|---|
| Pruebas automáticas | Pasan |
| 10 preguntas nuevas, leídas a mano | 9 bien: 5 de 5 definiciones y 4 de 5 disposiciones |
| Las 60, dos veces | 58 y 57, suma 115. Citas válidas: 62 de 62 y 60 de 60. Tokens: 11,016 y 11,349 |

La que falla (S09) tenía la respuesta correcta, pero la comprobación estricta la bloqueó por una cifra sin cita. "¿Qué es la buena pro?" ya se
responde, aunque la explicación la mezcla con el momento en que queda firme: el Reglamento solo define eso último.

Leídas a mano, las 60 darían **55 y 53**, contra 56 y 52 de la ronda 6: es el mismo nivel. El juez dio por buenas N06 (dice a la vez 5 y 8 días
para la licitación pública), N09 y N18 en la primera; y N09, N16 (dice que se corrige antes de la fecha de presentación), N18 y M02 en la
segunda. N18 es el error más serio: sugiere apelar cuando la entidad no firma, y el artículo no dice eso.

## Cuánto aporta cada parte

Medido con la ronda 6. No se repitió con la 7; la prueba final vuelve a medir las cuatro versiones.

| Versión | Correctas | Norma | Datos | Mixtas | Rechazos | Sin respuesta | Citas válidas | Segundos | Tokens |
|---|---|---|---|---|---|---|---|---|---|
| A. Modelo solo | 18 | 8 | 1 | 0 | 9 | 14 | **0 de 42** | 3.5 | 819 |
| B. Una búsqueda, sin herramientas | 31 | 21 | 0 | 0 | 10 | 21 | 51 de 53 | 2.2 | 2,232 |
| C. Agente sin comprobaciones | 58 | 28 | 16 | 3 | 11 | 0 | 63 de 70 | 4.0 | 11,749 |
| D. Completo | 58 | 27 | 16 | 3 | 12 | 1 | 64 de 64 | 4.0 | 11,749 |
| D. Repetido | 55 | 24 | 16 | 3 | 12 | 1 | 60 de 60 | 5.2 | 11,946 |

- **Las comprobaciones no suben el puntaje.** Sirven para otra cosa: toda cita que se muestra existe. También frenaron una
  respuesta que atribuía al reglamento de 2018 los plazos del actual (R09). A cambio, bloquean respuestas correctas (N24).
- **Al modelo solo se le pide intentar siempre las preguntas de la norma.** Con las instrucciones anteriores se abstenía más: dejaba 25
  sin responder y sacaba 22, porque rechazaba bien las 12 que debía rechazar. En la norma acertaba 10 y ahora 8.
- A y B no tienen acceso a las tablas. El acierto de A en datos es una casualidad.
- C usa las mismas llamadas que D, pero califica la primera respuesta; sus tokens incluyen los reintentos.

## Revisión a mano

Se leyeron las respuestas de norma y mixtas de las dos corridas de la ronda 6, comparándolas con los artículos cuando había dudas. Datos y
rechazos se califican con código. **El juez es algo generoso:**

| Corrida | Según el juez | Según la lectura | Respuestas que el juez dio por buenas y tienen un error |
|---|---|---|---|
| Primera | 58 | **56** | N09 omite a las empresas integradas por personas con discapacidad. N14 no dice que la entidad debe aprobar |
| Segunda | 55 | **52** | N18 mezcla el retraso en firmar con un recurso de apelación. N24 aplica a obras el 25 % que es de bienes y servicios. M02 presenta el total de subastas como si fueran las desiertas |

En la segunda corrida el juez también marcó mal N28. Es discutible: responde bien lo preguntado, pero no aclara que el impedimento posterior al
cargo es solo para el territorio del alcalde. Se dejó como mala.

La ronda 5 dio 54 en su primera corrida con la misma lectura (N05 y N16). La confusión de M02 ya había aparecido en M01 y se intentó
corregir en la ronda 5. No quedó resuelta: el código comprueba que la cifra exista, no que se le ponga el nombre correcto.

El juez solo ve la respuesta esperada, no el artículo. Por eso en la prueba final la nota oficial de la norma la pone una persona.

## Lo que sigue fallando

Se juntan las dos corridas de las rondas 6 y 7. No se corrigen: ya no hay más rondas.

| Pregunta | Causa |
|---|---|
| M03 | SQL: suma participantes en vez de contar compras |
| N09 | Modelo: omite la prioridad de las empresas con personas con discapacidad |
| N18 | Modelo: mezcla el retraso en firmar con un recurso de apelación |
| M02 | Modelo: a veces presenta el total de subastas como si fueran las desiertas |
| N06, N14, N16, N21, N24, N28 | Modelo: en alguna corrida cambia u omite una condición. Las citas eran reales |
| N10 | Modelo: en una corrida explicó el descuento por día y no dijo el máximo |
| N11, N12, N20, N24 | Comprobación estricta: en alguna corrida bloqueó una respuesta por una cifra secundaria sin cita |

## Límites

Estas 60 preguntas sirvieron para corregir, así que su resultado es optimista. El número que vale será el de la prueba final,
escrita aparte y guardada hasta congelar el asistente.
