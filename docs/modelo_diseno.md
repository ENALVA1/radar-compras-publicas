# Fase 2: diseño del modelo, antes de entrenar

Generado por `modelo/04_auditoria.py`. Se escribió antes de entrenar; el historial de cambios lo muestra.

**Pregunta:** ¿qué probabilidad tiene una convocatoria de quedar desierta, usando solo lo que se sabe el día que se publica?
Sirve para que quien convoca revise plazo, requisitos y precio antes de publicar. No juzga a nadie, y no se publican
predicciones ni listas por entidad.

## 1. Qué se predice

**Una fila es una convocatoria** (entidad y nomenclatura), porque una misma convocatoria puede tener varios registros: de julio
de 2025 a junio de 2026 hay 65,293 convocatorias, con 72,803 registros. Lo que se sabe al publicar sale
del primer registro; el resultado, del último registro resuelto. **Desierta** significa que al menos un ítem quedó sin proveedor.

| Resultado final | Convocatorias | % |
|---|---|---|
| con proveedor | 48,599 | 74.4 |
| desierta | 12,864 | 19.7 |
| abierta | 2,024 | 3.1 |
| anulada | 1,806 | 2.8 |

- **Las anuladas por completo quedan fuera:** nunca se supo si habría habido proveedor. Contarlas como "no desiertas" bajaría
  la tasa de 20.9 % a 20.3 %.
- De las 12,864 desiertas, 1,506 tenían varios ítems: algunas consiguieron proveedor para una parte.
- **Solo entran procedimientos en los que se compite.** Quedan fuera 10,644 registros de contratación directa, convenios,
  contratación internacional, régimen especial y adjudicación abreviada. Casi nunca quedan desiertos o tienen reglas propias:
  incluirlos haría ver mejor al modelo sin que acierte más en las compras que importan.

## 2. Cuándo se puede confiar en el resultado

Convocatorias de julio de 2025 a enero de 2026, vistas el 4 de octubre de 2026:

| Después de publicar | Resueltas, cortas % | Resueltas, largas % | Resueltas, todas % | Tasa entre las resueltas % |
|---|---|---|---|---|
| 15 días | 37.1 | 0.0 | 32.1 | 13.9 |
| 30 días | 70.9 | 0.1 | 61.5 | 17.9 |
| 45 días | 82.1 | 34.3 | 75.7 | 19.0 |
| 60 días | 87.7 | 53.9 | 83.2 | 19.7 |
| 90 días | 93.0 | 69.6 | 89.9 | 20.6 |
| 120 días | 95.2 | 78.4 | 93.0 | 21.1 |
| 180 días | 96.9 | 86.5 | 95.5 | 21.5 |
| 245 días | 97.5 | 90.4 | 96.6 | 21.6 |

"Largas" son licitación pública, concurso de servicios y consultoría. Hasta adjudicar pasan 18 días en las cortas y
50 en las largas (mediana).

**Se confía en la etiqueta desde los 90 días en las cortas.** En las largas falta esperar más: a los 90 días la tasa entre las
resueltas es 17.2 % y la final, 19.5 %. Un grupo pequeño sigue abierto muchos meses
después y no tiene resultado.

## 3. Qué se sabe el día de la publicación

La fuente solo guarda la última versión de cada proceso. Para saber qué se llena después, se compara qué porcentaje trae cada
campo en 2,212 registros abiertos publicados desde el 20 de septiembre y en 65,875 ya resueltos:

| Campo | Lleno: recientes / resueltos | Decisión |
|---|---|---|
| Monto | 19 % / 100 % | **Fuera.** Se publica después |
| Presupuesto | 0 % / 75 % | **Fuera.** Se llena al contratar |
| Número de participantes (`numberOfTenderers`) | 1 % / 99 % | **Fuera.** Se llena durante el proceso |
| Marca de información reservada | 84 % / 0 % | **Fuera.** Cambia al adjudicar y delata el estado |
| Fecha de fin de la convocatoria | 100 % / 100 % son iguales al inicio | **Fuera.** No mide ningún plazo |
| Documentos, adjudicaciones, contratos, estado | | **Fuera.** Ocurren después |
| Plazo de consultas | 84 % / 76 % | Entra con reserva |
| Grupo de catálogo (rubro) | 82 % / 80 % | Entra; "sin código" es una categoría más |
| Proyecto de inversión asociado | 48 % / 44 % | Se probó y se quitó |
| Departamento | 100 % / 100 % | Entra |
| Tipo de compra, procedimiento, número de convocatoria, ítems, tipo de entidad | Definidos al convocar | Entran |

**El monto es la trampa principal.** En los datos de hoy casi todas las resueltas lo tienen, pero el día de publicación no:

| Procedimiento | Recientes | Con monto, recientes % | Con monto, resueltas % |
|---|---|---|---|
| Licitación Pública Abreviada | 858 | 24.9 | 100.0 |
| Concurso Público Abreviado | 701 | 17.5 | 100.0 |
| Subasta Inversa Electrónica | 190 | 0.0 | 100.0 |
| Comparación de Precios | 151 | 0.0 | 100.0 |
| Licitación Pública | 133 | 27.1 | 100.0 |
| Concurso Público de Servicios | 95 | 1.1 | 100.0 |
| Concurso Público para Consultoría | 51 | 66.7 | 100.0 |

No se puede saber cuáles de las antiguas lo mostraban desde el inicio, así que no se usa en ninguna.

**El plazo de consultas** tiene la misma mediana en abiertas y resueltas (Concurso Público Abreviado: 5 y 5 días; Concurso Público de Servicios: 11 y 11 días; Concurso Público para Consultoría: 11 y 11 días; Licitación Pública: 11 y 11 días; Licitación Pública Abreviada: 5 y 5 días).
En el 1.5 % termina después de la primera respuesta publicada, señal de que pudo moverse. No existe en subasta
inversa ni en comparación de precios.

**¿El vacío delata el resultado?** Un campo puede venir igual de lleno en promedio y aun así depender de lo que pasó. Porcentaje
lleno en desiertas / con proveedor, publicadas de julio de 2025 a abril de 2026:

| Procedimiento | Resueltas | Rubro | Proyecto | Plazo de consultas |
|---|---|---|---|---|
| Licitación Pública Abreviada | 16,457 | 74 / 75 | 46 / 52 | 100 / 100 |
| Concurso Público Abreviado | 15,355 | 97 / 97 | 40 / 36 | 100 / 100 |
| Subasta Inversa Electrónica | 6,684 | 68 / 64 | 31 / 50 | 0 / 0 |
| Comparación de Precios | 4,717 | 59 / 59 | 49 / 51 | 0 / 0 |
| Licitación Pública | 2,871 | 78 / 77 | 41 / 50 | 100 / 100 |
| Concurso Público de Servicios | 2,331 | 91 / 94 | 13 / 8 | 100 / 100 |
| Adjudicación Simplificada | 932 | 86 / 84 | 38 / 39 | 100 / 100 |
| Concurso Público para Consultoría | 690 | 99 / 99 | 59 / 71 | 100 / 100 |

El rubro y el plazo casi no difieren. **El proyecto sí**, sobre todo en la subasta inversa. Para saber si se borra al quedar
desierta, se miraron compras convocadas dos veces, cuya primera convocatoria ya había quedado desierta:

| Compras | Pares | Con proyecto, primera % | Con proyecto, segunda % | Con rubro, primera % | Con rubro, segunda % |
|---|---|---|---|---|---|
| Todas | 4,676 | 43.1 | 46.0 | 81.0 | 80.7 |
| Subasta inversa | 525 | 36.4 | 40.0 | 64.8 | 64.8 |

La misma compra trae casi el mismo dato antes y después, así que la diferencia es en su mayor parte real: las compras para
proyectos quedan desiertas menos veces. Entró en la primera corrida para medir su aporte; sin él el modelo validó igual, así
que se quitó.

**Límite:** estas comparaciones muestran si un campo se llena o se borra después, no si su valor se corrige. Eso se verá en el
examen final, con dos copias de distintas fechas.

## 4. Variables candidatas

Entran en tres grupos, uno a uno, para ver cuánto aporta cada uno:

- **A. Lo que dice el aviso:** tipo de compra, procedimiento, número de convocatoria, ítems, rubro, departamento, tipo de entidad
  y plazo de consultas.
- **B. Historiales de los 180 días previos:** tasa de desiertas de la entidad, del rubro en el departamento, de la clase de bien o
  servicio en el país (8 dígitos del catálogo) y de la provincia; ganadores distintos y participantes promedio del rubro en
  el departamento. Además, cuántas convocatorias parecidas se publicaron en los 14 días previos y, si es la segunda o
  posterior, los días desde la anterior y cuántos participantes tuvo.
- **C. Texto:** la descripción de la compra. Se usa solo en la laptop; no se publican sus palabras.

Las tasas con pocos casos se acercan a la general: (desiertas + 20 × tasa general) / (casos + 20). Luego se les resta la tasa
general de ese día. Eso último se decidió después de ver la validación y antes de abrir la prueba. El identificador de la entidad no
entra. La lista de variables está fijada en el código, y una prueba falla si aparece otra.

**Los historiales solo usan resultados que ya eran públicos.** La fecha es la del último aviso de resultado. Si falta, o si
primero se adjudicó y luego quedó desierta, se usa la última actualización, que nunca es anterior: pasa en el
37 % de las desiertas y en el 0 % de las que tienen proveedor. Por eso las desiertas entran al historial algo más tarde, y sus
tasas salen un poco bajas. Para comprobar que no hay fuga se
invirtieron todos los resultados posteriores a tres fechas y sus participantes, y se recalculó todo: los historiales de las 879
convocatorias publicadas esos días no cambiaron. `tests/test_modelo.py` lo repite con datos inventados.

En entrenamiento, el 73 % tiene al menos 10 casos previos de su entidad; el 90 %, de su rubro y zona;
el 63 %, de su clase; y el 100 %, de su provincia.

## 5. Datos de 2025 y desde cuándo entrenar

El registro reparte los procesos por el año de su **última actualización**. De 79,105 procesos publicados en 2025, el
25 % está en el archivo de 2026. Usar uno solo daría una muestra sesgada; juntos no repiten ninguno.

La Ley 32069 empezó a aplicarse el 22 de abril de 2025 y cambió los procedimientos y la tasa:

| Mes | Convocatorias | Con procedimientos anteriores % | Tasa de desiertas % |
|---|---|---|---|
| 2025-02 | 3,862 | 62.4 | 11.4 |
| 2025-03 | 6,295 | 69.4 | 14.9 |
| 2025-04 | 7,773 | 73.8 | 14.7 |
| 2025-05 | 2,809 | 31.2 | 23.5 |
| 2025-06 | 4,613 | 11.5 | 22.8 |
| 2025-07 | 5,462 | 5.5 | 21.8 |
| 2025-08 | 5,876 | 3.8 | 22.7 |
| 2025-09 | 6,241 | 2.6 | 21.4 |
| 2025-10 | 6,677 | 1.8 | 20.6 |
| 2025-11 | 5,657 | 1.3 | 20.4 |

No es solo por los nombres nuevos: la comparación de precios se llama igual y pasó de 1.4 % (enero a abril) a
19.7 % (mayo y junio). **Se entrena desde el 1 de julio de 2025**: ya domina la nueva ley y los historiales tienen
sus 180 días completos. Los de los primeros meses aún incluyen resultados de la ley anterior.

## 6. Particiones en el tiempo

| Parte | Publicadas | Convocatorias | Con resultado | Aún abiertas % |
|---|---|---|---|---|
| Entrenamiento | 2025-07-01 a 2025-11-30 | 29,913 | 28,400 | 2.2 |
| Validación | 2026-03-01 a 2026-04-30 | 12,528 | 11,915 | 2.6 |
| Prueba | 2026-05-01 a 2026-06-30 | 11,926 | 11,015 | 5.6 |

- Entre entrenamiento y validación hay 90 días. Además, 752 resultados que se conocieron después de empezar la validación
  no se usan para aprender. Quedan 27,648 filas.
- Para la prueba se repite el esquema: se entrena hasta el 31 de enero de 2026. La prueba se mira **una sola vez**.
- En la prueba sigue abierto el 3.7 % de las cortas y el 19.6 % de las largas. Por eso las largas se informarán
  también aparte.
- El mes no entra como variable. Julio no se usa para comparar, y de agosto a octubre solo se miró si los campos venían llenos.

## 7. Examen final

Se predice con el modelo ya congelado y se compara con lo que muestre el portal en diciembre. Hay dos resultados:

1. **Principal, la cohorte completa:** las 11,215 convocatorias publicadas del 1 de agosto al 2 de octubre, resueltas o no.
   Es lo que el modelo promete: predecir el día de la publicación. Usar solo las que tardan daría otra tasa.
2. **Segundo, el más limpio:** las 5,667 de ese grupo que seguían abiertas en la copia del 4 de octubre. Nadie podía
   conocer su desenlace al predecir. Sus resultados no representan a todas, porque faltan las que se resolvieron rápido.

- **Se informará cuántas siguen abiertas o se anularon en diciembre**, porque no se pueden evaluar.
- **Nada publicado desde el 1 de agosto se usa para entrenar, validar, calibrar o elegir**, ni aporta resultados a los
  historiales de las filas usadas para eso. El modelo que da el examen solo aprende de resultados conocidos hasta el 31 de julio.
- El historial de una convocatoria del examen sí puede usar resultados de agosto o septiembre, si ya eran públicos antes de su
  publicación. Es lo mismo que se sabría en la práctica.
- **La copia del 4 de octubre ya contiene parte de los resultados de la cohorte.** No se miran hasta congelar el modelo. Las tasas
  generales de esos meses ya se conocían por la fase 1.
- Otras 2,615 convocatorias anteriores a agosto seguían abiertas. Se informan aparte: llevan meses detenidas.

- **Se aplican las condiciones de la sección 9**, con agosto y septiembre en lugar de mayo y junio (lo publicado el 1 y 2 de octubre
  cuenta en el total). El resultado se publica, sea cual sea.
- **Se medirá si los datos del aviso cambian después de publicarse:** para las 5,667 abiertas se compararán las variables en
  las dos copias y se dirá qué porcentaje cambió en cada una.
- Al recibir los archivos de diciembre se anotará su SHA-256 antes de abrirlos.

**Cómo se hace** (`modelo/09_examen.py`, escrito antes de tener los archivos). El ajuste es el mismo; se vuelve a entrenar con lo publicado
del 1 de julio de 2025 al 30 de abril de 2026 y conocido antes del 1 de agosto, igual que las reglas. Se predicen todas las de la
cohorte sin filtrar por su estado, y el riesgo de cada una queda guardado en la laptop. Aquí se publica solo la huella de ese archivo
(`modelo/examen_congelado.json`). Cambiar una predicción, una lista, un archivo del portal o el código impide abrir el examen. También
se detiene si aparece menos del 95 % de la cohorte: primero habría que saber por qué. Las que sigan abiertas, se anularan o no aparezcan
quedan fuera del resultado principal, y se dan los dos extremos con ellas.

**Dos precisiones, escritas antes de recibir los archivos:**

- **En las 5,667 abiertas no se exige calibración.** Seguir abierta el 4 de octubre ya es información que el modelo no tenía al
  publicarse la compra. Ahí solo cuenta si ordena bien.
- **El monto.** Después de abrir el examen se dirá qué porcentaje de esas 5,667 tenía monto en la copia de octubre y qué porcentaje
  en la de diciembre. Es la forma directa de ver la trampa descrita en la sección 3: el dato aparece cuando la compra avanza.

Las listas están solo en la laptop, sin estados ni resultados. Su SHA-256 demuestra que no cambian:
cohorte `b086621276008221d9891dba3526fb97` `845bfd3b1e804b945b060c31a6d6a9b0`; abiertas `df2d408758b19bce9a034520fe7c8a89` `8dba4549f23b8ce25b6e86359079729b`.

## 8. La regla simple que hay que superar

Cada regla asigna a una convocatoria la tasa que tuvo su grupo en entrenamiento, o en los 180 días previos si usa historial.
Los ítems van en tres tramos: 1, de 2 a 4, y 5 o más. Si un grupo de tres claves tiene menos de 30 casos, se usa una tabla más
general: la de ítems en las reglas que los miran, y la de rubro en las otras.

**Las tres reglas con ítems se agregaron después**, al descubrir en validación que ese dato pesa mucho y se conoce el día de la
publicación. Compararse con reglas que lo ignoran favorecía al modelo. Se hizo antes de abrir la prueba y solo hace más difícil aprobar.

Resultados en validación (11,915 convocatorias de 1,849 entidades; 19.8 % desiertas):

| Regla | Desiertas en el 10 % de mayor riesgo % | PR-AUC | Gini | Observadas / esperadas |
|---|---|---|---|---|
| Primera o posterior | 32.7 | 0.224 | 0.10 | 0.97 |
| Procedimiento y primera o posterior | 34.2 | 0.234 | 0.09 | 0.98 |
| Tipo de entidad y primera o posterior | 33.9 | 0.252 | 0.14 | 0.98 |
| Rubro y primera o posterior | 32.0 | 0.263 | 0.21 | 0.99 |
| Rubro, tipo de entidad y primera o posterior | 31.2 | 0.269 | 0.22 | 1.00 |
| Rubro, procedimiento y primera o posterior | 32.4 | 0.264 | 0.20 | 0.99 |
| Ítems y primera o posterior | 35.8 | 0.262 | 0.14 | 0.96 |
| Rubro, ítems y primera o posterior | 35.8 | 0.300 | 0.23 | 0.99 |
| Procedimiento, ítems y primera o posterior | 36.7 | 0.272 | 0.12 | 0.96 |
| Tasa previa de la entidad | 28.1 | 0.237 | 0.14 | 0.88 |
| Tasa previa del rubro en la zona | 27.7 | 0.244 | 0.15 | 0.97 |

**El modelo debe superar a la mejor regla de cada métrica.** En PR-AUC es la de **rubro, ítems y primera o posterior**. En
precisión es la de **procedimiento, ítems y primera o posterior**, con 36.7 % (33.1 a 40.0). La primera, con intervalos del
95 % por entidad, obtiene:

- **Precisión en el 10 % de mayor riesgo:** 35.8 % (32.7 a 38.9). Al azar sería 19.8 %.
- **PR-AUC:** 0.300 (0.282 a 0.318). Al azar sería 0.198.
- **Gini:** 0.23 (0.20 a 0.27). Cero es ordenar al azar y uno, ordenar perfecto.
- **Calibración:** hubo 0.99 desiertas por cada una esperada. Por grupos, de menor a mayor riesgo:

| Grupo | Convocatorias | Tasa esperada % | Tasa observada % |
|---|---|---|---|
| 1 | 2,383 | 13.8 | 14.6 |
| 2 | 2,383 | 15.7 | 12.2 |
| 3 | 2,383 | 18.0 | 19.9 |
| 4 | 2,383 | 20.6 | 21.1 |
| 5 | 2,383 | 32.0 | 31.1 |

**Lectura honesta:** la regla ordena mejor que el azar, pero por poco. El modelo puede terminar siendo solo modesto.

## 9. Criterio de éxito, escrito antes de entrenar

Se usará un modelo solo si en la prueba cumple **las cuatro condiciones** frente a las reglas, aprendidas con los mismos datos:

1. **Precisión en el 10 % de mayor riesgo:** al menos 5 puntos más que la regla de procedimiento, ítems y primera o posterior, y el intervalo del
   95 % de la diferencia queda sobre cero.
2. **PR-AUC:** mejor que la regla de rubro, ítems y primera o posterior; el intervalo del 95 % de la diferencia queda sobre cero.
3. **Calibración:** entre 0.90 y 1.10 desiertas observadas por cada una esperada.
4. **Estabilidad:** supera a la misma regla de la condición 1 en precisión tanto en mayo como en junio.

**Compras largas** (escrito después de la validación y antes de abrir la prueba). Se informan aparte de las cortas. Si en la prueba su
calibración queda fuera de 0.80 a 1.20, o el modelo no supera ahí a la mejor regla en PR-AUC, la ficha dirá que no se use en ellas.

**Las que sigan abiertas** no entran en el resultado principal. Se darán también los dos extremos, como si todas terminaran desiertas y
como si ninguna, para mostrar cuánto podría moverse.

**Varios ítems.** Basta que uno falle para contar como desierta. Por eso el resultado de las compras de un solo ítem se publicará siempre
junto al principal, frente a las mejores reglas de ese grupo: en precisión, rubro, procedimiento y primera o posterior (29.7 %);
en PR-AUC, rubro, tipo de entidad y primera o posterior (0.246).

**Candado.** `modelo/08_prueba.py` guarda las huellas del código, los datos y los riesgos antes de mirar resultados. Si algo cambia, se
niega a abrir la prueba, y escribe el resultado una sola vez.

Los intervalos remuestrean entidades completas y comparan modelo y reglas en las mismas convocatorias. Los 5 puntos son una decisión
práctica: de cada 100 convocatorias marcadas, 5 desiertas más encontradas. **Si no se cumple, se publica que la regla basta.**
