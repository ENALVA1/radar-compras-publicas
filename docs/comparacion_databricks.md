# DuckDB y Databricks: ¿dan lo mismo?

Generado por `src/10_comparar_databricks.py` con datos hasta el 4/10/2026.

**Diferencias encontradas: 0.** Las transformaciones se escribieron dos veces: en SQL para DuckDB y en PySpark y
SQL para Databricks. Las dos parten del mismo archivo original y aplican las mismas reglas, así que esto comprueba que
ambas versiones hacen lo mismo; no comprueba que las reglas sean las correctas.

## Totales

| Medida | DuckDB | Databricks | Meses que difieren |
|---|---|---|---|
| Procesos | 57,256 | 57,256 | 0 |
| Ítems | 65,455 | 65,455 | 0 |
| Adjudicaciones | 41,923 | 41,923 | 0 |
| Contratos | 32,436 | 32,436 | 0 |
| Monto convocado (S/) | 68,741,291,257.16 | 68,741,291,257.16 | 0 |
| Monto adjudicado vigente (S/) | 37,847,145,581.77 | 37,847,145,581.77 | 0 |
| Monto contratado (S/) | 26,439,734,360.59 | 26,439,734,360.59 | 0 |
| Tasa de desiertos sobre cerrados (%) | 16.12 | 16.12 | 0 |
| Adjudicado a consorcios (%) | 55.95 | 55.95 | 0 |

## Fila por fila

Totales iguales pueden esconder errores que se compensan. Por eso también se compara cada fila, con su entidad o ganador,
fecha, monto sin redondear y estado:

| Tabla | Filas en DuckDB | Filas en Databricks | Filas distintas |
|---|---|---|---|
| fct_proceso | 57,256 | 57,256 | 0 |
| fct_adjudicacion | 41,923 | 41,923 | 0 |

La primera versión de esta comparación redondeaba a céntimos y mostraba 5 adjudicaciones en dólares distintas por un
céntimo. El valor guardado era idéntico (por ejemplo, 10070.925); cada motor redondea distinto el medio céntimo.

## Repetir el job no duplica datos

| Ejecución (hora de Lima) | Meses cargados | Filas escritas | Filas en bronce |
|---|---|---|---|
| 28/12/2026 18:41 | 10 | 57256 | 57256 |
| 28/12/2026 18:45 | 0 | 0 | 57256 |
| 28/12/2026 19:04 | 0 | 0 | 57256 |
| 28/12/2026 19:07 | 0 | 0 | 57256 |

Una ejecución sin archivos nuevos carga 0 meses y la tabla conserva el mismo número de filas.

| Controles (hora de Lima) | Capa | Controles | Correctos |
|---|---|---|---|
| 28/12/2026 18:42 | plata | 100 | 100 |
| 28/12/2026 18:43 | oro | 71 | 71 |
| 28/12/2026 18:46 | plata | 100 | 100 |
| 28/12/2026 18:46 | oro | 71 | 71 |
| 28/12/2026 19:05 | plata | 100 | 99 |
| 28/12/2026 19:06 | plata | 100 | 99 |
| 28/12/2026 19:08 | plata | 100 | 100 |
| 28/12/2026 19:09 | oro | 71 | 71 |

## Un control detiene el job: falla provocada

El 28/12/2026 se subió **a propósito** un lote con un total falso: un proceso de más en mayo (7,636 en lugar de 7,635). Los
archivos de datos eran los mismos. El job se activó solo y pasó esto:

| Tarea | Resultado |
|---|---|
| bronce | Correcta: reconoció los archivos y cargó 0 meses |
| plata | Correcta: reconstruyó las tablas con los mismos datos |
| controles_plata | **Falló en sus dos intentos:** "procesos 2026-05: esperado 7636.0, obtenido 7635.0" |
| oro | No se ejecutó |
| controles_oro | No se ejecutó |

Las siete tablas del modelo en oro conservaron la misma versión de Delta. Por eso hay dos filas con 99 de 100 controles
correctos en la tabla anterior. Después se borró el lote de prueba y el job volvió a terminar bien.

Límite: el control protege a oro, no a plata, que ya se había reconstruido cuando se detectó la falla.

## Detalle por mes

| Medida | Mes | DuckDB | Databricks | Resultado |
|---|---|---|---|---|
| Procesos | 2026-01 | 1,009 | 1,009 | igual |
| Procesos | 2026-02 | 4,907 | 4,907 | igual |
| Procesos | 2026-03 | 8,265 | 8,265 | igual |
| Procesos | 2026-04 | 8,069 | 8,069 | igual |
| Procesos | 2026-05 | 7,635 | 7,635 | igual |
| Procesos | 2026-06 | 7,323 | 7,323 | igual |
| Procesos | 2026-07 | 6,584 | 6,584 | igual |
| Procesos | 2026-08 | 6,606 | 6,606 | igual |
| Procesos | 2026-09 | 6,342 | 6,342 | igual |
| Procesos | 2026-10 | 516 | 516 | igual |
| Ítems | 2026-01 | 1,861 | 1,861 | igual |
| Ítems | 2026-02 | 5,487 | 5,487 | igual |
| Ítems | 2026-03 | 9,388 | 9,388 | igual |
| Ítems | 2026-04 | 9,101 | 9,101 | igual |
| Ítems | 2026-05 | 8,851 | 8,851 | igual |
| Ítems | 2026-06 | 8,491 | 8,491 | igual |
| Ítems | 2026-07 | 7,494 | 7,494 | igual |
| Ítems | 2026-08 | 7,292 | 7,292 | igual |
| Ítems | 2026-09 | 6,937 | 6,937 | igual |
| Ítems | 2026-10 | 553 | 553 | igual |
| Adjudicaciones | 2026-01 | 852 | 852 | igual |
| Adjudicaciones | 2026-02 | 4,405 | 4,405 | igual |
| Adjudicaciones | 2026-03 | 6,931 | 6,931 | igual |
| Adjudicaciones | 2026-04 | 6,705 | 6,705 | igual |
| Adjudicaciones | 2026-05 | 6,234 | 6,234 | igual |
| Adjudicaciones | 2026-06 | 5,907 | 5,907 | igual |
| Adjudicaciones | 2026-07 | 4,790 | 4,790 | igual |
| Adjudicaciones | 2026-08 | 4,346 | 4,346 | igual |
| Adjudicaciones | 2026-09 | 1,737 | 1,737 | igual |
| Adjudicaciones | 2026-10 | 16 | 16 | igual |
| Contratos | 2026-01 | 758 | 758 | igual |
| Contratos | 2026-02 | 3,926 | 3,926 | igual |
| Contratos | 2026-03 | 6,103 | 6,103 | igual |
| Contratos | 2026-04 | 5,852 | 5,852 | igual |
| Contratos | 2026-05 | 5,113 | 5,113 | igual |
| Contratos | 2026-06 | 4,831 | 4,831 | igual |
| Contratos | 2026-07 | 3,405 | 3,405 | igual |
| Contratos | 2026-08 | 2,092 | 2,092 | igual |
| Contratos | 2026-09 | 353 | 353 | igual |
| Contratos | 2026-10 | 3 | 3 | igual |
| Monto convocado (S/) | 2026-01 | 1,756,394,887.56 | 1,756,394,887.56 | igual |
| Monto convocado (S/) | 2026-02 | 7,054,346,395.36 | 7,054,346,395.36 | igual |
| Monto convocado (S/) | 2026-03 | 10,064,886,863.74 | 10,064,886,863.74 | igual |
| Monto convocado (S/) | 2026-04 | 9,081,763,323.30 | 9,081,763,323.30 | igual |
| Monto convocado (S/) | 2026-05 | 9,211,449,079.70 | 9,211,449,079.70 | igual |
| Monto convocado (S/) | 2026-06 | 7,787,775,895.34 | 7,787,775,895.34 | igual |
| Monto convocado (S/) | 2026-07 | 9,077,687,102.98 | 9,077,687,102.98 | igual |
| Monto convocado (S/) | 2026-08 | 6,704,050,086.78 | 6,704,050,086.78 | igual |
| Monto convocado (S/) | 2026-09 | 6,691,526,660.62 | 6,691,526,660.62 | igual |
| Monto convocado (S/) | 2026-10 | 1,311,410,961.78 | 1,311,410,961.78 | igual |
| Monto adjudicado vigente (S/) | 2026-01 | 997,852,005.57 | 997,852,005.57 | igual |
| Monto adjudicado vigente (S/) | 2026-02 | 4,916,730,080.95 | 4,916,730,080.95 | igual |
| Monto adjudicado vigente (S/) | 2026-03 | 6,196,866,563.82 | 6,196,866,563.82 | igual |
| Monto adjudicado vigente (S/) | 2026-04 | 5,301,105,111.85 | 5,301,105,111.85 | igual |
| Monto adjudicado vigente (S/) | 2026-05 | 5,957,502,139.20 | 5,957,502,139.20 | igual |
| Monto adjudicado vigente (S/) | 2026-06 | 4,750,316,304.78 | 4,750,316,304.78 | igual |
| Monto adjudicado vigente (S/) | 2026-07 | 4,588,972,264.07 | 4,588,972,264.07 | igual |
| Monto adjudicado vigente (S/) | 2026-08 | 3,106,150,223.56 | 3,106,150,223.56 | igual |
| Monto adjudicado vigente (S/) | 2026-09 | 1,640,860,843.27 | 1,640,860,843.27 | igual |
| Monto adjudicado vigente (S/) | 2026-10 | 390,790,044.69 | 390,790,044.69 | igual |
| Monto contratado (S/) | 2026-01 | 952,101,316.72 | 952,101,316.72 | igual |
| Monto contratado (S/) | 2026-02 | 3,922,536,105.18 | 3,922,536,105.18 | igual |
| Monto contratado (S/) | 2026-03 | 5,458,265,564.79 | 5,458,265,564.79 | igual |
| Monto contratado (S/) | 2026-04 | 3,943,943,215.32 | 3,943,943,215.32 | igual |
| Monto contratado (S/) | 2026-05 | 4,790,404,788.85 | 4,790,404,788.85 | igual |
| Monto contratado (S/) | 2026-06 | 3,366,778,141.04 | 3,366,778,141.04 | igual |
| Monto contratado (S/) | 2026-07 | 2,405,823,671.36 | 2,405,823,671.36 | igual |
| Monto contratado (S/) | 2026-08 | 950,170,212.03 | 950,170,212.03 | igual |
| Monto contratado (S/) | 2026-09 | 649,662,432.36 | 649,662,432.36 | igual |
| Monto contratado (S/) | 2026-10 | 48,912.94 | 48,912.94 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-01 | 11.37 | 11.37 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-02 | 11.86 | 11.86 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-03 | 15.43 | 15.43 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-04 | 16.27 | 16.27 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-05 | 17.12 | 17.12 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-06 | 17.26 | 17.26 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-07 | 18.10 | 18.10 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-08 | 17.07 | 17.07 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-09 | 15.09 | 15.09 | igual |
| Tasa de desiertos sobre cerrados (%) | 2026-10 | 0.00 | 0.00 | igual |
| Adjudicado a consorcios (%) | 2026-01 | 51.56 | 51.56 | igual |
| Adjudicado a consorcios (%) | 2026-02 | 48.70 | 48.70 | igual |
| Adjudicado a consorcios (%) | 2026-03 | 53.86 | 53.86 | igual |
| Adjudicado a consorcios (%) | 2026-04 | 51.75 | 51.75 | igual |
| Adjudicado a consorcios (%) | 2026-05 | 57.06 | 57.06 | igual |
| Adjudicado a consorcios (%) | 2026-06 | 55.12 | 55.12 | igual |
| Adjudicado a consorcios (%) | 2026-07 | 69.19 | 69.19 | igual |
| Adjudicado a consorcios (%) | 2026-08 | 60.13 | 60.13 | igual |
| Adjudicado a consorcios (%) | 2026-09 | 68.66 | 68.66 | igual |
| Adjudicado a consorcios (%) | 2026-10 | 0.03 | 0.03 | igual |
