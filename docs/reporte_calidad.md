# Reporte de calidad de datos

Generado por `src/05_reporte.py`. Los números salen de la última corrida, salvo los valores de control de marzo.

**Resultado: 57 controles. 44 pasan, 13 son advertencias
y 0 son errores.**

- **Error:** clave duplicada, conteos que no cuadran entre capas, dato personal visible o incoherencia creada por nosotros.
  Detiene el pipeline y la base no se publica.
- **Advertencia:** incoherencia que ya venía en el archivo original, [comprobada regla por regla](origen_de_las_fallas.md).
  Se cuenta y se muestra. La tolerancia es cero en todas las reglas.

## Advertencias

| Regla | Incumplen | Revisadas | % |
|---|---|---|---|
| Todo ítem tiene código de catálogo CUBSO | 11,552 | 65,455 | 17.65 % |
| Todo proceso publica un monto mayor que cero | 6,618 | 57,256 | 11.56 % |
| Ningún contrato se firma antes de la convocatoria | 1,267 | 32,436 | 3.91 % |
| Ningún ítem figura en más de una adjudicación | 950 | 43,257 | 2.20 % |
| La suma de los ítems equivale al monto del proceso (±1) | 652 | 57,256 | 1.14 % |
| Todo contrato apunta a una adjudicación que existe | 153 | 32,436 | 0.47 % |
| Todo monto en otra moneda puede pasarse a soles | 139 | 57,256 | 0.24 % |
| Ninguna adjudicación es anterior a la convocatoria | 133 | 41,923 | 0.32 % |
| Ningún contrato firmado después de la recolección | 7 | 32,436 | 0.02 % |
| Todo ítem tiene estado | 5 | 65,455 | 0.01 % |
| Ningún contrato dura más de 10 años | 5 | 32,436 | 0.02 % |
| Montos adjudicados positivos y bajo 10 mil millones | 4 | 41,923 | 0.01 % |
| Todo proceso indica el tipo de procedimiento | 1 | 57,256 | 0.00 % |

**Montos en cero: 6,618 procesos, y la reserva explica casi todos, no todos.** La
[política de publicación del OECE](https://contratacionesabiertas.oece.gob.pe/downloads/politica_publicacion.pdf)
(sección "Exclusiones y Omisiones") indica que esos campos valen cero hasta la buena pro, y cita el numeral 53.4 del
artículo 53 del Reglamento de la Ley 32069: no es obligatorio dar a conocer la cuantía durante la selección, salvo que
sirva de referencia para presentar ofertas. La cita se tomó de la política, no del texto del Reglamento.

- **6,528** no tienen adjudicación y mantienen algún ítem convocado: es lo que se espera con la reserva.
- **90** ya tienen al menos una adjudicación y siguen en cero. La reserva no basta para explicarlos y no se
  conoce la causa.

## Archivos cargados

| Archivo | Bytes | SHA-256 | Modificado en origen | Descargado (UTC) |
|---|---|---|---|---|
| oece_registro_2026.jsonl.gz | 155,156,276 | `fc4a7a9b299e342d…` | Sun, 04 Oct 2026 13:58:49 GMT | 2026-12-28T22:46:41+00:00 |

El archivo "2026" agrupa por fecha de actualización, no de convocatoria: trae 134,917 procesos, de los que
57,256 se convocaron en 2026. Bronce los conserva todos; plata y oro usan solo los de 2026.

## Conteos por mes y capa

| Mes | Bronce: procesos | Plata: procesos | Oro: procesos | Ítems | Adjudicaciones | Contratos | Procesos con DESIERTO | Procesos sin monto |
|---|---|---|---|---|---|---|---|---|
| 2026-01 | 1,009 | 1,009 | 1,009 | 1,861 | 852 | 758 | 107 | 22 |
| 2026-02 | 4,907 | 4,907 | 4,907 | 5,487 | 4,405 | 3,926 | 554 | 93 |
| 2026-03 | 8,265 | 8,265 | 8,265 | 9,388 | 6,931 | 6,103 | 1,203 | 193 |
| 2026-04 | 8,069 | 8,069 | 8,069 | 9,101 | 6,705 | 5,852 | 1,232 | 229 |
| 2026-05 | 7,635 | 7,635 | 7,635 | 8,851 | 6,234 | 5,113 | 1,212 | 249 |
| 2026-06 | 7,323 | 7,323 | 7,323 | 8,491 | 5,907 | 4,831 | 1,152 | 359 |
| 2026-07 | 6,584 | 6,584 | 6,584 | 7,494 | 4,790 | 3,405 | 1,058 | 498 |
| 2026-08 | 6,606 | 6,606 | 6,606 | 7,292 | 4,346 | 2,092 | 868 | 1,117 |
| 2026-09 | 6,342 | 6,342 | 6,342 | 6,937 | 1,737 | 353 | 334 | 3,450 |
| 2026-10 | 516 | 516 | 516 | 553 | 16 | 3 | 3 | 408 |
| **Total** | 57,256 | 57,256 | 57,256 | 65,455 | 41,923 | 32,436 | 7,723 | 6,618 |

- **Octubre está incompleto**: la copia de los datos es del 4 de octubre de 2026
  y el último proceso que contiene se publicó el 2 de octubre.
  Meses sin datos: noviembre, diciembre.
- **Los últimos meses no son comparables con los primeros**: en 2026-09, el 68 % de los procesos
  tenía ítems abiertos, frente al 4 % en 2026-01.
  Tener menos desiertos o contratos no indica que hayan ido mejor.

## Comparación con los valores de control (marzo 2026)

| Medida | Portal, 28 dic | Este proyecto, 4 oct | Diferencia | % |
|---|---|---|---|---|
| Procesos | 8,273 | 8,265 | -8 | -0.10 % |
| Ítems | 9,281 | 9,388 | +107 | +1.15 % |
| Procesos con ítem DESIERTO | 1,197 | 1,203 | +6 | +0.50 % |

Llama la atención que la foto antigua tenga más ítems. Lo que se pudo comprobar:

- **No son repetidos.** No hay procesos duplicados ni ítems duplicados dentro de un proceso. 9 identificadores de ítem
  aparecen en dos procesos distintos; quitarlos no explica la diferencia.
- **La regla del mes pesa más que la diferencia.** Contando solo procesos con fecha de convocatoria en marzo serían
  8,784 ítems; con la regla del portal son 9,388. Un criterio algo distinto bastaría para explicarla.
- **La causa exacta no se sabe.** Haría falta comparar proceso por proceso con el archivo de marzo del portal.

## Quién gana

Solo adjudicaciones **vigentes**: todos sus ítems están contratados, consentidos o adjudicados. El portal conserva también
las de ítems que después se anularon, quedaron desiertos o están en apelación; sumarlas inflaría el total.

| Tipo | Códigos distintos | Adjudicaciones | Millones de soles |
|---|---|---|---|
| empresa | 9,732 | 23,206 | 14,728 |
| consorcio | 8,509 | 8,509 | 21,177 |
| persona_natural | 4,946 | 6,705 | 1,079 |
| otro | 643 | 852 | 738 |
| no_publicado | 1 | 45 | 125 |

**No compares los códigos distintos de consorcios con los de empresas.** El RUC de una empresa es siempre el mismo; el código
de un consorcio parece asignarse de nuevo en cada participación:

- Contando todas las adjudicaciones, de 9,339 códigos de consorcio,
  0 ganan más de una vez.
  De 10,058 empresas, lo hacen 4,450.
- 1,017 nombres de consorcio, ya normalizados, aparecen con más de un código (3,283 códigos en total).
  Un mismo nombre tampoco prueba que sea el mismo consorcio.

Con estos datos **no se sabe cuántas veces gana un mismo consorcio ni qué empresas lo integran**.

### ¿Cuánto del dinero va a consorcios?

| Cómo se cuenta | Adjudicaciones | Millones de soles | % a consorcios | Peso de las 10 mayores | % a consorcios sin las 10 mayores |
|---|---|---|---|---|---|
| Todas las adjudicaciones publicadas | 41,923 | 41,812 | 57.5 % | 8.7 % | 55.6 % |
| **Solo vigentes** (la que usamos) | 39,317 | 37,847 | 56.0 % | 9.2 % | 54.6 % |
| Vigentes, sin ítems repetidos | 37,832 | 36,709 | 56.7 % | 9.5 % | 55.4 % |
| Monto de contratos firmados | 31,784 | 26,415 | 58.1 % | 11.5 % | 54.0 % |
| Vigentes, solo obras | 4,883 | 19,263 | 87.1 % | 16.4 % | 86.7 % |
| Vigentes, sin obras | 34,434 | 18,584 | 23.7 % | 10.8 % | 25.2 % |

La conclusión "más de la mitad del dinero" se mantiene en todos los recuentos generales, pero **se debe a las obras**. Fuera
de las obras, los consorcios reciben una parte mucho menor. Ninguna adjudicación tiene más de un proveedor, así que nada se
cuenta dos veces por ese motivo. Todo está en soles; quedan fuera 43 montos sin tipo de
cambio publicado. Es una descripción de la copia del 4 de octubre de 2026,
no una prueba de que asociarse aumente la probabilidad de ganar.

## Todos los controles

| Resultado | Clase | Control | Incumplen | Revisadas |
|---|---|---|---|---|
| ✅ pasa | integridad | Clave única y sin nulos: plata.procesos (ocid) | 0 | 57,256 |
| ✅ pasa | integridad | Clave única y sin nulos: plata.items (ocid, id_item) | 0 | 65,455 |
| ✅ pasa | integridad | Clave única y sin nulos: plata.entidades (id_entidad) | 0 | 2,659 |
| ✅ pasa | integridad | Clave única y sin nulos: plata.proveedores (id_proveedor) | 0 | 25,118 |
| ✅ pasa | integridad | Clave única y sin nulos: plata.adjudicaciones (ocid, id_adjudicacion) | 0 | 41,923 |
| ✅ pasa | integridad | Clave única y sin nulos: plata.adjudicacion_proveedor (ocid, id_adjudicacion, id_proveedor) | 0 | 41,874 |
| ✅ pasa | integridad | Clave única y sin nulos: plata.adjudicacion_items (ocid, id_adjudicacion, id_item) | 0 | 44,308 |
| ✅ pasa | integridad | Clave única y sin nulos: plata.contratos (ocid, id_contrato) | 0 | 32,436 |
| ✅ pasa | integridad | Clave única y sin nulos: oro.dim_fecha (fecha) | 0 | 730 |
| ✅ pasa | integridad | Clave única y sin nulos: oro.dim_entidad (id_entidad) | 0 | 2,659 |
| ✅ pasa | integridad | Clave única y sin nulos: oro.dim_proveedor (id_proveedor) | 0 | 25,119 |
| ✅ pasa | integridad | Clave única y sin nulos: oro.dim_procedimiento (id_procedimiento) | 0 | 50 |
| ✅ pasa | integridad | Clave única y sin nulos: oro.fct_proceso (ocid) | 0 | 57,256 |
| ✅ pasa | integridad | Clave única y sin nulos: oro.fct_item (ocid, id_item) | 0 | 65,455 |
| ✅ pasa | integridad | Clave única y sin nulos: oro.fct_adjudicacion (ocid, id_adjudicacion) | 0 | 41,923 |
| ✅ pasa | integridad | plata.procesos (id_entidad) existe en plata.entidades | 0 | 57,256 |
| ✅ pasa | integridad | plata.items (ocid) existe en plata.procesos | 0 | 65,455 |
| ✅ pasa | integridad | plata.adjudicaciones (ocid) existe en plata.procesos | 0 | 41,923 |
| ✅ pasa | integridad | plata.adjudicacion_proveedor (ocid, id_adjudicacion) existe en plata.adjudicaciones | 0 | 41,874 |
| ✅ pasa | integridad | plata.adjudicacion_proveedor (id_proveedor) existe en plata.proveedores | 0 | 41,874 |
| ✅ pasa | integridad | oro.fct_proceso (id_entidad) existe en oro.dim_entidad | 0 | 57,256 |
| ✅ pasa | integridad | oro.fct_proceso (id_procedimiento) existe en oro.dim_procedimiento | 0 | 57,256 |
| ✅ pasa | integridad | oro.fct_proceso (fecha_publicacion) existe en oro.dim_fecha | 0 | 57,256 |
| ✅ pasa | integridad | oro.fct_item (ocid) existe en oro.fct_proceso | 0 | 65,455 |
| ✅ pasa | integridad | oro.fct_adjudicacion (id_proveedor) existe en oro.dim_proveedor | 0 | 41,923 |
| ✅ pasa | integridad | oro.fct_adjudicacion (fecha_adjudicacion) existe en oro.dim_fecha | 0 | 41,923 |
| ✅ pasa | integridad | es_consorcio coincide con el tipo y nunca lleva RUC | 0 | 25,118 |
| ✅ pasa | integridad | Solo procesos convocados en 2026 | 0 | 57,256 |
| ✅ pasa | integridad | Bronce y plata.procesos: mismos registros en cada mes | 0 | 57,256 |
| ✅ pasa | integridad | Bronce y plata.items: mismos registros en cada mes | 0 | 65,455 |
| ✅ pasa | integridad | Bronce y plata.adjudicaciones: mismos registros en cada mes | 0 | 41,923 |
| ✅ pasa | integridad | Bronce y plata.contratos: mismos registros en cada mes | 0 | 32,436 |
| ✅ pasa | integridad | plata.procesos y oro.fct_proceso: mismas filas y mismo dinero | 0 | 57,256 |
| ✅ pasa | integridad | plata.items y oro.fct_item: mismas filas y mismo dinero | 0 | 65,455 |
| ✅ pasa | integridad | plata.adjudicaciones y oro.fct_adjudicacion: mismas filas y mismo dinero | 0 | 41,923 |
| ✅ pasa | integridad | Personas naturales y otros códigos sin nombre ni RUC | 0 | 25,118 |
| ✅ pasa | integridad | Ningún RUC ni DNI de persona natural en plata u oro | 0 | 183,870 |
| ✅ pasa | integridad | Ningún nombre completo de persona participante en los textos | 0 | 179,447 |
| ⚠️ advertencia | fuente | Todo ítem tiene código de catálogo CUBSO | 11,552 | 65,455 |
| ⚠️ advertencia | fuente | Todo proceso publica un monto mayor que cero | 6,618 | 57,256 |
| ⚠️ advertencia | fuente | Ningún contrato se firma antes de la convocatoria | 1,267 | 32,436 |
| ⚠️ advertencia | fuente | Ningún ítem figura en más de una adjudicación | 950 | 43,257 |
| ⚠️ advertencia | fuente | La suma de los ítems equivale al monto del proceso (±1) | 652 | 57,256 |
| ⚠️ advertencia | fuente | Todo contrato apunta a una adjudicación que existe | 153 | 32,436 |
| ⚠️ advertencia | fuente | Todo monto en otra moneda puede pasarse a soles | 139 | 57,256 |
| ⚠️ advertencia | fuente | Ninguna adjudicación es anterior a la convocatoria | 133 | 41,923 |
| ⚠️ advertencia | fuente | Ningún contrato firmado después de la recolección | 7 | 32,436 |
| ⚠️ advertencia | fuente | Todo ítem tiene estado | 5 | 65,455 |
| ⚠️ advertencia | fuente | Ningún contrato dura más de 10 años | 5 | 32,436 |
| ⚠️ advertencia | fuente | Montos adjudicados positivos y bajo 10 mil millones | 4 | 41,923 |
| ⚠️ advertencia | fuente | Todo proceso indica el tipo de procedimiento | 1 | 57,256 |
| ✅ pasa | fuente | Montos de proceso entre 0 y 10 mil millones de soles | 0 | 57,256 |
| ✅ pasa | fuente | Montos contratados positivos y bajo 10 mil millones | 0 | 32,436 |
| ✅ pasa | fuente | La convocatoria no termina antes de empezar | 0 | 57,256 |
| ✅ pasa | fuente | El contrato no termina antes de empezar | 0 | 32,436 |
| ✅ pasa | fuente | Todo ítem adjudicado existe en su proceso | 0 | 44,308 |
| ✅ pasa | fuente | Dígito verificador correcto en los RUC de empresas | 0 | 10,058 |

## Filas por tabla

| Tabla | Filas |
|---|---|
| plata.adjudicacion_items | 44,308 |
| plata.adjudicacion_proveedor | 41,874 |
| plata.adjudicaciones | 41,923 |
| plata.contratos | 32,436 |
| plata.entidades | 2,659 |
| plata.items | 65,455 |
| plata.procesos | 57,256 |
| plata.proveedores | 25,118 |
| oro.dim_entidad | 2,659 |
| oro.dim_fecha | 730 |
| oro.dim_procedimiento | 50 |
| oro.dim_proveedor | 25,119 |
| oro.fct_adjudicacion | 41,923 |
| oro.fct_item | 65,455 |
| oro.fct_proceso | 57,256 |
