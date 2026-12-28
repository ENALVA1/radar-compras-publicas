# ¿De quién es el error: de la fuente o nuestro?

Generado por `src/05_reporte.py`. Cada regla se contó dos veces por caminos separados:

1. **En el archivo original**, con `src/origen.py`: Python puro sobre el archivo descargado, sin DuckDB, SQL ni bronce.
2. **En nuestras tablas**, con `src/04_controles.py`: SQL sobre plata.

Si los números coinciden, la incoherencia ya venía publicada. Si no, el error sería nuestro y el pipeline se detiene.

| Regla | En el original | En nuestras tablas | Conclusión |
|---|---|---|---|
| Todo ítem tiene código de catálogo CUBSO | 11,552 | 11,552 | Viene de la fuente |
| Todo proceso publica un monto mayor que cero | 6,618 | 6,618 | Viene de la fuente |
| Ningún contrato se firma antes de la convocatoria | 1,267 | 1,267 | Viene de la fuente |
| Ningún ítem figura en más de una adjudicación | 950 | 950 | Viene de la fuente |
| La suma de los ítems equivale al monto del proceso (±1) | 652 | 652 | Viene de la fuente |
| Todo contrato apunta a una adjudicación que existe | 153 | 153 | Viene de la fuente |
| Todo monto en otra moneda puede pasarse a soles | 139 | 139 | Viene de la fuente |
| Ninguna adjudicación es anterior a la convocatoria | 133 | 133 | Viene de la fuente |
| Ningún contrato firmado después de la recolección | 7 | 7 | Viene de la fuente |
| Todo ítem tiene estado | 5 | 5 | Viene de la fuente |
| Ningún contrato dura más de 10 años | 5 | 5 | Viene de la fuente |
| Montos adjudicados positivos y bajo 10 mil millones | 4 | 4 | Viene de la fuente |
| Todo proceso indica el tipo de procedimiento | 1 | 1 | Viene de la fuente |
| Montos de proceso entre 0 y 10 mil millones de soles | 0 | 0 | Sin casos |
| Montos contratados positivos y bajo 10 mil millones | 0 | 0 | Sin casos |
| La convocatoria no termina antes de empezar | 0 | 0 | Sin casos |
| El contrato no termina antes de empezar | 0 | 0 | Sin casos |
| Todo ítem adjudicado existe en su proceso | 0 | 0 | Sin casos |
| Dígito verificador correcto en los RUC de empresas | 0 | 0 | Sin casos |

**Límite de esta comprobación:** demuestra que no introdujimos la incoherencia al transformar. No dice por qué existe en el
SEACE, ni descarta un cambio hecho por Open Contracting Partnership al republicar el archivo.
