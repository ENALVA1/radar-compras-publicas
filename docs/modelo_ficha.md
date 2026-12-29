# Ficha del modelo: riesgo de que una compra quede desierta

Generada por `modelo/12_ficha.py` con los resultados guardados.

## Para qué sirve

El día en que una entidad publica una compra, estima la probabilidad de que termine **desierta**: con al menos un ítem sin proveedor.
Sirve para decidir **qué compras revisar primero**, por ejemplo sus requisitos o su plazo.

**No sirve para** calificar a entidades o proveedores, detectar corrupción, explicar por qué una compra falla ni decidir sola.
**Tampoco se debe usar en compras largas** (licitación pública y concurso público que no son abreviados): en la prueba no pasó la regla fijada de antemano.

## Con qué se hizo

- **Datos:** convocatorias públicas del OECE desde 2025, con copia del 4 de octubre de 2026. El modelo de la prueba aprendió de
  34,330 compras publicadas de julio de 2025 a enero de 2026; el del examen final, de 49,907, hasta abril.
- **Qué mira:** lo que dice el aviso (procedimiento, rubro, número de ítems, si es la primera convocatoria), qué pasó con compras parecidas
  en los 180 días previos y el texto del objeto. Lo que más pesa es el número de convocatoria y el de ítems.
- **Qué no mira:** el monto, porque suele publicarse cuando la compra avanza y delataría el resultado. Tampoco el nombre ni el código de la entidad,
  aunque sí su tipo y sus resultados anteriores.
- **Tipo de modelo:** 400 árboles de decisión pequeños que se suman (LightGBM). [Un ejemplo inventado](modelo_ejemplo.md) muestra sus razones.

## Cómo le fue

![De cada 100 compras marcadas, cuántas quedaron desiertas con el modelo, con una regla simple y al azar, en la prueba y en el examen](modelo_precision.svg)

En las tablas, el modelo, las reglas y el azar dicen cuántas quedaron desiertas **de cada 100 marcadas**. La regla con la que se compara
se eligió antes, con los meses anteriores. La de al lado es la que más acertó de las once en cada fila: solo se conoce después.

## La prueba

Las condiciones se escribieron antes de entrenar. El modelo se congeló y la prueba de mayo y junio de 2026 se abrió **una sola vez**.

| Compras | Cuántas | Modelo | Regla elegida antes | Mejor regla, vista después | Al azar | Observadas / esperadas |
|---|---|---|---|---|---|---|
| **Todas** | 11,015 | **42.9** (39.1 a 46.7) | 35.7 | 35.7 | 20.9 | 0.95 |
| **Solo un ítem** | 10,378 | **33.9** (30.2 a 37.7) | 26.1 | 29.9 | 19.5 | 0.94 |
| Cortas | 9,941 | **43.1** (39.4 a 46.7) | 36.6 | 36.6 | 21.1 | 0.96 |
| Largas | 1,074 | **40.0** (27.0 a 52.5) | 24.3 | 40.4 | 18.2 | 0.85 |

**Lo bueno:** cumplió las cuatro condiciones. Encuentra 7.3 desiertas más por cada 100 marcadas que la regla simple
(3.2 a 11.2) y también ordena mejor toda la lista (PR-AUC de 0.366 frente a 0.306).

**Lo malo:**

- **Largas:** hubo reglas simples que marcaron igual de bien (40.4 frente a 40.0) y ordenaron mejor (PR-AUC de 0.301 frente a 0.288).
- **Exageró algo el riesgo:** hubo 95 desiertas por cada 100 que esperaba.
- **Un solo ítem:** otra regla, distinta de la elegida de antemano, llegó a 29.9 %. Frente a esa, la ventaja sería de 4.0 puntos.
- **662 compras seguían abiertas.** Según cómo terminen, ese 95 quedaría entre 89 y 115, fuera de lo permitido (90 a 110) en ambos extremos.

## Examen final

Las predicciones de 11,215 compras publicadas del 1 de agosto al 2 de octubre se guardaron, y su huella se publicó, antes de recibir los datos
de diciembre. **Cumplió las cuatro condiciones** en las 10,118 que ya tenían resultado.

| Compras | Cuántas | Modelo | Regla elegida antes | Mejor regla, vista después | Al azar | Observadas / esperadas |
|---|---|---|---|---|---|---|
| **Todas** | 10,118 | **46.9** (42.0 a 52.8) | 35.0 | 40.9 | 20.4 | 1.00 |
| **Solo un ítem** | 9,730 | **40.6** (36.0 a 45.9) | 32.7 | 33.0 | 19.4 | 1.00 |
| Cortas | 9,162 | **47.6** (42.4 a 53.5) | 35.7 | 42.2 | 20.8 | 1.02 |
| Largas | 956 | **38.3** (25.5 a 50.8) | 28.0 | 28.2 | 16.0 | 0.85 |
| Las que seguían abiertas el 4 de octubre | 4,715 | **45.5** (39.5 a 51.4) | 32.2 | 37.2 | 20.0 | 0.97 |

- **Ventaja:** 11.9 desiertas más por cada 100 marcadas que la regla elegida antes (8.3 a 15.4). Frente a la mejor regla vista después
  serían 6.1.
- **Las que seguían abiertas** son la comprobación más limpia: nadie podía conocer su final al predecir. Ahí no se exige calibración, porque
  seguir abierta ya es información que el modelo no tenía.
- **Largas:** esta vez sí pasó la regla de uso, pero en la prueba no. Se mantiene el consejo de no usarlo en ellas.
- **1,097 compras no tienen resultado:** 737 siguen abiertas, 321 se anularon y 39 no aparecen. Algunas anuladas pudieron volver a
  registrarse en noviembre o diciembre, meses que no se revisaron. Según cómo terminaran todas, la ventaja quedaría entre
  10.1 y 12.2, pero observadas / esperadas iría de 0.896 a 1.372, fuera de lo permitido en ambos extremos.
- **La trampa del monto:** de 5,643 compras abiertas en octubre, tenía monto el 22.0 % en esa copia y el 91.2 % en la de diciembre. El
  dato aparece cuando la compra avanza; por eso el modelo no lo usa.

## Otros límites

- **Varios ítems:** basta que uno falle para contar como desierta. Parte de la ventaja viene de esa definición; por eso se informa siempre
  también el resultado con un solo ítem.
- **Copias de los datos:** no se ve cómo estaba cada aviso el día en que se publicó. Entre el 4 de octubre y el 28 de
  diciembre casi nada cambió: el dato que más cambió, de los que usa el modelo, lo hizo en el 0.14 % de las compras.
- **Menos de la mitad de las marcadas queda desierta:** la mayoría de los avisos de riesgo son falsas alarmas.

## Riesgos y cuidados

- No se publican predicciones ni listas por entidad: un riesgo alto no es una falta de nadie.
- No usa nombres ni identidades de personas: de los ganadores anteriores solo cuenta cuántos distintos hubo. El texto de las compras no sale de la laptop.
- **Una persona decide.** Usarlo para descartar compras o sancionar sería un mal uso.
- Si las entidades cambian sus avisos para bajar el riesgo, por ejemplo separando ítems, el modelo dejaría de medir lo mismo.

## Cuándo revisarlo o retirarlo

Las reglas están en el [seguimiento mensual](modelo_seguimiento.md): revisar los datos si cambian mucho, recalibrar si falla el nivel del riesgo dos
meses seguidos y dejar de usarlo si una regla simple acierta más.

## Versión

| | Aprendió hasta | Huella del modelo |
|---|---|---|
| Prueba | 2026-01-31 | `0904 15e1 6f5e 0145` |
| Examen final | 2026-04-30 | `5b56 bdd0 5756 c6a5` |

Son los primeros 16 caracteres. Las huellas completas están en `modelo/congelado.json` y `modelo/examen_congelado.json`; el diseño, en
[modelo_diseno.md](modelo_diseno.md).
