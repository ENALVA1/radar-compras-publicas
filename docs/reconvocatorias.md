# ¿Cuántas veces se cuenta la misma compra?

Generado por `src/09_reconvocatorias.py`.

La nomenclatura de un proceso termina en su número de convocatoria. Si una compra queda desierta y se convoca otra vez,
aparece como **otro proceso**, con el mismo nombre y el número siguiente. Por eso la tasa de desiertos del proyecto es **por
convocatoria, no por compra**.

## Qué cambia

- **7,236 de 57,256 procesos** son segunda convocatoria o posterior.
- Las siguientes convocatorias quedan desiertas con más frecuencia que la primera:

| Convocatoria | Total | Cerradas | Tasa de desiertos % |
|---|---|---|---|
| 1 | 45,894 | 39,394 | 15.0 |
| 2 | 5,657 | 4,901 | 28.8 |
| 3 | 912 | 760 | 29.1 |
| 4 o más | 222 | 178 | 37.6 |

- **Vista por compra, la tasa baja mucho.** Se pueden seguir 45,894 compras desde su primera convocatoria. En ese primer
  intento quedó desierto el 15.0 %. Tomando la última convocatoria conocida, sigue desierto el 5.7 %
  (38,699 compras con esa última convocatoria cerrada).
- De 5,927 compras desiertas en el primer intento, 4,124 ya se volvieron a convocar y 2,989
  terminaron sin ítems desiertos. Las recientes han tenido menos tiempo, así que ambos números quedan cortos.

## ¿Altera el hallazgo de los combustibles?

La diferencia se mantiene en los dos casos, así que no se debe a que se convoquen más veces:

| Grupo | Convocatoria | Ítems cerrados | Tasa por ítem % |
|---|---|---|---|
| Combustibles y lubricantes | Primera | 2,002 | 30.4 |
| Combustibles y lubricantes | Segunda o posterior | 588 | 45.7 |
| Los demás con código | Primera | 33,759 | 12.9 |
| Los demás con código | Segunda o posterior | 4,597 | 26.5 |

## Registros repetidos de una misma convocatoria

Además, una convocatoria anulada o retrotraída puede volver a registrarse con otro código y **la misma nomenclatura**. Los
57,256 procesos corresponden a 52,685 convocatorias distintas con número.

- **El monto convocado está inflado.** De S/ 68,741 millones, S/ 9,403 millones repiten entidad,
  nomenclatura, descripción y monto de otro registro. No debe leerse como gasto ni como demanda total.
- **El monto adjudicado casi no se ve afectado:** solo S/ 1.8 millones coinciden también en ganador,
  fecha y monto.
- 1,052 procesos sin monto tienen otro registro de la misma convocatoria que sí lo publica.
- Contando cada convocatoria una sola vez, la tasa de desiertos pasa de 16.1 % a 16.8 %.

## Límites

- La relación se deduce del nombre; la fuente no publica un campo que una las convocatorias.
- No se pueden seguir las compras cuya primera convocatoria fue en 2025, ni las que cambiaron de nombre o de procedimiento.
- De los registros repetidos se toma el cerrado y, si hay varios, el actualizado al final. Es una decisión nuestra.
