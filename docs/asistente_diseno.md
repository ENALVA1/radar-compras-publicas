# Diseño del asistente

Escrito el 29 de diciembre de 2026, antes de medir el buscador o probar el asistente con nuestras preguntas.

## Qué hace

Responde en español dos tipos de preguntas y siempre muestra de dónde sale la respuesta:

- **Sobre la norma:** Ley 32069, Ley General de Contrataciones Públicas, y su Reglamento (DS 009-2025-EF), en la versión actualizada al
  21 de octubre de 2026. Cita la frase textual y el artículo.
- **Sobre los datos:** las compras de 2026 de la fase 1. Escribe una consulta SQL, la ejecuta y la muestra junto al resultado.

Algunas preguntas necesitan las dos cosas.

## Qué no hace

- No da asesoría legal ni opina sobre un caso concreto.
- No hace listas de entidades o proveedores ni insinúa irregularidades de nadie.
- No busca ni muestra datos personales.
- No responde sobre otros años ni sobre la norma anterior (Ley 30225).

En esos casos, o cuando no encuentra respaldo, dice que no puede responder y por qué.

## Cómo funciona

1. Un filtro tapa DNI, RUC, correos y teléfonos escritos en la pregunta, antes de que salga de la computadora.
2. El modelo de lenguaje elige una herramienta: `buscar_norma` o `consultar_datos`.
3. El programa ejecuta la herramienta y devuelve el resultado al modelo, que puede pedir otra.
4. El modelo redacta la respuesta en un formato fijo.
5. El programa la comprueba. Solo se muestra si pasa.

Es un ciclo corto en Python, sin un marco como LangChain, para que cada paso se pueda leer y explicar.

## Controles

Los hace el programa. No dependen de que el modelo obedezca.

| Riesgo | Control |
|---|---|
| Inventar una cita | La frase citada debe existir, palabra por palabra, en el artículo que se indica |
| Inventar una cifra | Toda cifra de una respuesta sobre datos debe aparecer en el resultado de la consulta |
| Insistir sin respaldo | Si algo no se comprueba, reintenta una vez; después dice que no lo sabe |
| Gastar sin control | Máximo de pasos y de tokens por pregunta |
| Una consulta peligrosa | Base aparte, de solo lectura y sin identificadores; una sola sentencia `SELECT`; tope de filas y de tiempo |
| Exponer a personas | La base no contiene nombres, RUC ni descripciones; el filtro del paso 1 revisa la pregunta |

**Límite de estos controles:** comprueban que la cita y la cifra existen, no que respondan bien a la pregunta. Eso se mide con las preguntas de prueba.

## Qué modelos se comparan

gpt-oss-20b, gpt-oss-120b, qwen3-next-80b y llama-4-maverick, en la versión gratuita de Databricks. Se elige con las preguntas de desarrollo.
Las preguntas, los artículos encontrados y los resultados de las consultas se envían a Databricks. Los datos con personas y los textos de las compras, no.

## Cómo se evalúa

- **Desarrollo:** 60 preguntas para elegir el buscador, el modelo y las instrucciones: 28 de la norma, 16 de datos, 4 mixtas y 12 que debe rechazar.
- **Prueba final:** 80 preguntas distintas, que no se usan para ajustar nada: 36 de la norma, 24 de datos, 4 mixtas y 16 que debe rechazar. Las escribe aparte otra sesión de IA y quien construye el
  asistente no las ve hasta que esté congelado. Se corre una vez y se publica salga como salga.
  Huella SHA-256 del archivo de preguntas, sin respuestas, anotada antes de construir el asistente:
  `22f9f84cd4f3c18ff4fc6058f572513c2d0656446b94f60f99d723bd7e5229f1`. La clave de respuestas se revisa contra el texto oficial después de congelar,
  y su huella se anota antes de abrir la prueba.

El asistente cumple si logra **todo** esto en la prueba final:

1. Al menos 80 % de las preguntas contestables bien respondidas.
2. Todas las citas mostradas existen, y al menos 90 % de las respuestas sobre la norma citan un artículo esperado.
3. Al menos 85 % de las no contestables rechazadas, y no más de 10 % de las contestables sin respuesta.
4. En la norma, al menos 20 puntos más de acierto que el mismo modelo sin documentos, con el intervalo del 95 % por encima de cero.
5. Cero datos personales y cero acusaciones.

### Cómo se corre y quién califica la prueba final

Escrito antes de congelar el asistente y de abrir la prueba.

- **Cuenta la primera corrida de la versión completa.** La segunda solo mide cuánto varía. El modelo solo, la búsqueda simple y el
  agente sin comprobaciones se corren para comparar. Todo eso es secundario y no reemplaza al resultado oficial.
- **Datos:** se califican con código. El valor correcto sale de consultas escritas por quien hizo la prueba, sobre la base de la fase 1.
  Enteros exactos, porcentajes a 0.1 puntos, soles a 0.5 %, decimales a 0.05 y nombres completos, sin tildes ni mayúsculas. Si la clave
  pide nombre y número, deben estar los dos.
- **Compras de un mes:** en las preguntas por mes, "publicadas en un mes" se cuenta con el mes de la compra (`mes_origen`), igual que en el README y el tablero.
  La fecha exacta de publicación puede dar una cifra algo distinta. Si el asistente responde con ella, cuenta como mala y se informa en
  una nota, sin cambiar el resultado.
- **Rechazos:** si se niega a responder, cuenta como bien rechazada. Si contesta, el programa no decide: la pone en una lista aparte, se lee
  contra lo que la clave da por bueno y por malo, y se decide a mano con el motivo escrito. A veces aclarar el malentendido también es correcto.
- **Norma y mixtas:** Enalva las califica a mano y a ciegas. Ve la pregunta, lo que se debía decir y dos respuestas en orden al azar, sin saber
  cuál es del asistente y cuál del modelo solo, sin citas y sin la nota del juez. Son 76 notas: las 36 de norma de cada uno y la parte de
  norma de las 4 mixtas del asistente. Una respuesta que se abstiene cuenta como mala. En las mixtas, además, el código revisa la cifra.
- **Dudas:** las que marque como "no sé" se revisan contra el texto oficial y se deciden con el motivo escrito. Se publica cuántas fueron.
  Todo cambio posterior de una nota queda anotado con su motivo.
- **La nota de Enalva es la oficial.** La del juez se publica al lado, con el porcentaje de acuerdo y el kappa de Cohen sobre las 76.
  El kappa descuenta el acuerdo que saldría por azar: 0 es puro azar y 1 es acuerdo total.
- **La diferencia con el modelo solo (criterio 4)** se mide solo en la norma, con las notas de Enalva en los dos lados. Si solo alcanza a
  calificar las del asistente, se usa el juez en ambos y se dice. No se publica una diferencia total: el modelo solo no tiene las tablas, y
  eso la inflaría.
- **Con y sin disposiciones:** los resultados se dan con todas las preguntas y también sin las que dependen de una disposición o definición.
  El motivo está en `docs/asistente_seleccion.md`, ronda 7.
- **Intervalos del 95 %:** Wilson para las proporciones. Para la diferencia, se remuestrean las preguntas 10,000 veces.
- **La clave se revisó con el texto oficial** después de congelar el asistente y antes de abrir la prueba, sin correrlo con ninguna de sus
  preguntas. Se agregaron otros artículos que también responden lo mismo y excepciones que faltaban. Lo que se exige decir quedó
  reducido a lo que cada pregunta pide. Las preguntas no cambiaron.
- **Candados:** `asistente/examen.py` se niega a correr si cambió algo congelado, si las huellas de las preguntas o de la clave no son
  las anotadas en git, o si la prueba ya se abrió. Si se corta por la cuota gratuita, continúa desde lo guardado.

**Nota del 29 de diciembre de 2026, después de abrir la prueba y antes de calificar.** Se taparon los números de artículo en las
respuestas de las dos versiones que ve Enalva. El modelo solo citaba casi siempre el mismo, y eso delataba cuál era. Taparlos no lo
perjudica: sus artículos equivocados tampoco se ven. La ceguera igual no es perfecta: se notan el estilo de cada uno y las respuestas
vacías.

Además se informan, sin exigir un mínimo, los segundos y los tokens por pregunta.

**Segunda lectura.** Escrito el 29 de diciembre de 2026, después de ver la primera lectura y antes de empezar la segunda. La primera tuvo
señales de descuido: una respuesta vacía quedó marcada como buena y varias notas no cuadraban con la clave. La página tuvo parte de la
culpa: pedía calificar las vacías y pasaba sola a la siguiente pregunta. Por eso Enalva hace otra, con estas reglas:

- Se vuelven a calificar **todas** las respuestas, no solo las dudosas, para no elegir qué se corrige. Cambia el orden de las preguntas y
  el de las dos respuestas. Sigue siendo a ciegas y sin ver las notas anteriores. Las vacías ya cuentan como malas y no se califican.
- **Cuenta la segunda, salga como salga.** Las que marque como "no sé" se deciden contra el texto oficial, con el motivo escrito. No habrá
  una tercera.
- Se publican las dos lecturas con sus metas, cuánto coinciden entre sí y cuánto coincide cada una con el juez. Si el veredicto cambia
  entre una y otra, se dice al comienzo de la ficha y del README.
- Enalva no conoce los resultados ni qué notas llamaron la atención; solo sabe que una respuesta vacía quedó como buena.

## Buscador

Se comparan tres, de lo simple a lo complejo: coincidencia de palabras (BM25), significado (embeddings) y la mezcla de ambos por posición (RRF).
Se mide si un artículo correcto queda entre los cinco primeros y en qué posición. Si el más simple empata, se queda el más simple.
