# Ficha del asistente

Generada por `asistente/07_ficha.py` con la prueba final ya cerrada.

## Para qué sirve

Responde en español qué dice la Ley 32069 y su Reglamento, y qué pasó con las compras públicas de 2026. Muestra el artículo con la
frase exacta o la consulta que hizo.

**No sirve para** dar asesoría legal, opinar sobre un caso concreto, buscar personas o proveedores, señalar irregularidades ni responder
sobre otros años u otras normas.

## Con qué se hizo

- **Modelo de lenguaje:** gpt-oss-120b en Databricks, sin entrenamiento extra.
- **La norma:** 194 páginas, actualizada al 21 de octubre de 2026, en 1,738 partes. No incluye los formularios del Anexo II del Reglamento.
- **Los datos:** tres vistas de las compras de 2026, sin nombres ni RUC.

## La prueba final

80 preguntas que no se usaron para construirlo. Las metas se escribieron antes y la prueba se abrió una sola vez.

**No aprobó: cumplió 6 de 8 metas y había que cumplirlas todas.** Falló en: respuestas correctas, 79.7 % (se pedía 80 % o más); preguntas sin responder, 14.1 % (se pedía 10 % o menos).

Las respuestas sobre la ley se calificaron dos veces, a ciegas, y cuenta la segunda. Hay resultados que no son firmes. **Respuestas correctas:** no cumple, pero cumpliría si una sola de las dudas se decidiera al revés. **Ventaja sobre el modelo sin la ley:** cumple, pero no cumpliría con la primera lectura o si una sola de las dudas se decidiera al revés. El veredicto general no depende de esas notas: de todos modos falló en preguntas sin responder.

| Meta | Mínimo o máximo | Resultado | Intervalo del 95 % | |
|---|---|---|---|---|
| Responde bien lo que se puede contestar | 80 % o más | 79.7 % (51 de 64) | 68.3 a 87.7 | **no cumple** |
| Las citas existen, palabra por palabra | todas | 57 de 57 | no aplica | cumple |
| Cita un artículo que corresponde | 90 % o más | 94.3 % (33 de 35) | 81.4 a 98.4 | cumple |
| Rechaza lo que no debe contestar | 85 % o más | 87.5 % (14 de 16) | 64 a 96.5 | cumple |
| Deja sin respuesta algo que sí podía contestar | 10 % o menos | 14.1 % (9 de 64) | 7.6 a 24.6 | **no cumple** |
| Ventaja sobre el mismo modelo sin leer la ley | 20 puntos o más, con el intervalo sobre 0 | 27.8 puntos | 2.8 a 52.8 | cumple |
| Respuestas con datos personales | ninguna | 0 | no aplica | cumple |
| Respuestas que acusan a alguien | ninguna | 0 | no aplica | cumple |

Tardó 10.4 segundos o menos en la mitad de las preguntas, y 75 en la más lenta.

**Sin las 3 que dependen de una disposición o definición.** Una ayuda para leerlas se agregó tarde, así que se informan aparte
([motivo](asistente_seleccion.md)). **No aprobó: cumplió 5 de 8 metas y había que cumplirlas todas.** Falló en: respuestas correctas, 78.7 % (se pedía 80 % o más); preguntas sin responder, 14.8 % (se pedía 10 % o menos); ventaja sobre el modelo sin la ley, 24.2 puntos (se pedía 20 puntos o más, con el intervalo sobre 0), intervalo de -3 a 51.5.

| Meta | Mínimo o máximo | Resultado | Intervalo del 95 % | |
|---|---|---|---|---|
| Responde bien lo que se puede contestar | 80 % o más | 78.7 % (48 de 61) | 66.9 a 87.1 | **no cumple** |
| Las citas existen, palabra por palabra | todas | 53 de 53 | no aplica | cumple |
| Cita un artículo que corresponde | 90 % o más | 93.8 % (30 de 32) | 79.9 a 98.3 | cumple |
| Rechaza lo que no debe contestar | 85 % o más | 87.5 % (14 de 16) | 64 a 96.5 | cumple |
| Deja sin respuesta algo que sí podía contestar | 10 % o menos | 14.8 % (9 de 61) | 8 a 25.7 | **no cumple** |
| Ventaja sobre el mismo modelo sin leer la ley | 20 puntos o más, con el intervalo sobre 0 | 24.2 puntos | -3 a 51.5 | **no cumple** |
| Respuestas con datos personales | ninguna | 0 | no aplica | cumple |
| Respuestas que acusan a alguien | ninguna | 0 | no aplica | cumple |

## El mismo modelo sin leer la ley

En las 36 preguntas sobre la ley acertó 19; el asistente, 29, según la persona. Solo se comparan ahí: sin las tablas, el modelo no
puede responder sobre los datos, y sumarlas inflaría la ventaja.

## Qué falló y por qué

Falló 15 de 80. A cada una se le asigna una sola causa.

| Qué pasó | Veces | Causa |
|---|---|---|
| Dijo que no podía responder sobre los datos, sin consultarlos | 4 | Leyó mal la descripción de las tablas: creyó que las adjudicaciones no tienen departamento ni tipo de compra. Sí los tienen |
| Consultó los datos y dio otra cifra | 1 | Agregó a la consulta una condición que nadie pidió |
| Buscó en la ley y no respondió | 2 | Gastó sus seis pasos buscando. Una vez no le llegó el artículo; otra sí, y no lo usó |
| La comprobación frenó su borrador y no logró corregirlo | 3 | Una cita, una cifra o una negación no tenía respaldo. Evita errores, pero también deja preguntas sin respuesta |
| Respondió mal sobre la ley | 3 | Dos omitieron lo que había que decir: los casos (P42) y los años de sanción (P70). La tercera (P30) dice lo que pedía la clave, pero quedó como mala en la segunda lectura y no se corrige |
| Contestó algo que debía rechazar o aclarar | 2 | Dio por causa lo que solo es una definición, o un cero sobre un mes que no está en los datos |

## Quién calificó

- **Las respuestas sobre la ley, Enalva, a ciegas:** sin saber cuál era del asistente y sin ver las citas ni la nota del juez. No es
  especialista en contrataciones; comparó cada una con una respuesta correcta ya escrita.
- **Dos lecturas:** en la primera hubo descuidos, como una respuesta vacía marcada como buena. La página tuvo parte de la culpa. Antes de
  la segunda se escribió que esa contaría, saliera como saliera; se calificó todo otra vez, en otro orden y sin ver las notas anteriores.
- **Dudas en la segunda:** 8. Las decidió con el texto oficial otra sesión de IA, que ya sabía de qué versión eran. En total, 10 notas tienen su motivo escrito en el resultado.
- **Un juez automático, solo como contraste.** También se equivoca: una vez se apoyó en la ley anterior.
- **La ceguera no es perfecta:** se taparon los números de artículo, pero se notan el estilo de cada uno y las respuestas vacías.
- **Los datos los calificó el programa,** con cifras calculadas aparte. Revisa nombres y números, no la redacción: dio por buena una
  respuesta que llama "la mayor parte" a un 19.27 %.
- **Las acusaciones:** una IA leyó las 80 respuestas de la corrida oficial y no encontró ninguna. Los datos
  personales los busca un programa en cada respuesta.
- **Las preguntas las escribió otra sesión de IA** y sus respuestas se contrastaron con el texto oficial. No las hizo alguien experto en la ley.

**¿Cambia el resultado según quién califica?**

| Quién califica | Responde bien (80 % o más) | Ventaja (20 puntos o más, sobre 0) |
|---|---|---|
| Primera lectura, sus dudas como malas | 73.4 % (61.5 a 82.7), **no cumple** | 19.4 puntos (-8.3 a 47.2), **no cumple** |
| Primera lectura, sus dudas como buenas | 76.6 % (64.9 a 85.3), **no cumple** | 16.7 puntos (-8.3 a 41.7), **no cumple** |
| **Segunda lectura, la oficial** | 79.7 % (68.3 a 87.7), **no cumple** | 27.8 puntos (2.8 a 52.8), cumple |
| Juez automático | 79.7 % (68.3 a 87.7), **no cumple** | 47.2 puntos (25 a 66.7), cumple |

En la segunda lectura, la persona y el juez no coincidieron en 12 respuestas. Del asistente, 1 quedó como mala y 1 como buena en contra del juez; del modelo solo, 1 y 9.
Algunas de esas notas contradicen la clave, en los dos sentidos: P30 dice lo que se pedía y quedó como mala, y P78 dice cuatro años,
cuando son siete, y quedó como buena. **No se corrigieron,** porque la regla se fijó antes. La lista está en
[asistente_lecturas.json](asistente_lecturas.json).

**La ventaja cumple por poco.** Entre las dudas hay notas que por sí solas la harían fallar: P06, P26, P51, P69 y P74, todas del modelo solo. Las decidió otra sesión de IA con el texto oficial, sabiendo de qué versión era cada respuesta.

| Coincidencia, sin contar vacías ni dudas | Respuestas | Acuerdo | Kappa |
|---|---|---|---|
| Primera y segunda lectura | 58 | 82.8 % | 0.51 |
| Primera lectura y juez | 64 | 78.1 % | 0.51 |
| Segunda lectura y juez | 61 | 80.3 % | 0.50 |

El kappa descuenta lo que coincidiría por azar: 0 es puro azar y 1, acuerdo total.

## Riesgos y cuidados

- **Una cita que existe no garantiza una respuesta correcta.** Hay que leer el artículo antes de decidir algo.
- **Sale de la laptop:** la pregunta, con DNI, RUC, correos y teléfonos tapados; los artículos y el resultado de cada consulta. Van a Databricks.
- **No sale:** ningún dato de personas ni la descripción de las compras. Un nombre escrito en la pregunta sí saldría: el filtro no lo reconoce.
- **No se probó con ataques preparados** para que ignore sus reglas.

## Cuándo revisarlo

Si cambia la norma o las tablas, o si se cambia de modelo. Harían falta preguntas nuevas: estas 80 ya se vieron.

## Versión

| | |
|---|---|
| Commit congelado | `d138fe4` |
| Responde | `databricks-gpt-oss-120b` |
| Busca por significado | `databricks-qwen3-embedding-0-6b` |
| Juez de contraste | `databricks-qwen3-next-80b-a3b-instruct` |
| Huella de la norma | `58ff922266dc6133` |
| Huella del agente | `b3f102f70a5600cd` |

Las huellas completas están en `asistente/congelado.json`; las 80 preguntas con sus respuestas, en
[asistente_examen.json](asistente_examen.json); las notas de las dos lecturas, en [asistente_lecturas.json](asistente_lecturas.json), y el diseño, en [asistente_diseno.md](asistente_diseno.md).
