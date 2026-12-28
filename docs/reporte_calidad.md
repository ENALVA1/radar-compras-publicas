# Reporte de calidad de datos

Generado por `src/04_reporte.py`. Los números salen de la última corrida; ninguno está escrito a mano,
salvo los valores de control.

**Resultado: 47 de 59 pruebas pasan y 12 fallan.** De las que fallan, 12 señalan
incoherencias en los datos publicados y 0 son errores de este código. La tolerancia es cero en todas:
las fallas del origen se dejan en rojo a propósito.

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

- **Octubre está incompleto**: la recolección es del 4 de octubre. Faltan noviembre y diciembre.
- **Los últimos meses no son comparables con los primeros**: muchos procesos de agosto y septiembre seguían abiertos,
  así que tienen menos desiertos y contratos porque aún no terminaban, no porque hayan ido mejor.

## Comparación con los valores de control (marzo 2026)

| Medida | Portal, 28 dic | Este proyecto, 4 oct | Diferencia | % |
|---|---|---|---|---|
| Procesos | 8,273 | 8,265 | -8 | -0.10 % |
| Ítems | 9,281 | 9,388 | +107 | +1.15 % |
| Procesos con ítem DESIERTO | 1,197 | 1,203 | +6 | +0.50 % |

Son dos fotos del mismo mes con casi tres meses de distancia, así que no tienen por qué coincidir.
La causa exacta de cada diferencia no se comprobó: haría falta el archivo de marzo del portal.

## Pruebas que fallan

| Regla | Filas que incumplen | Revisadas | % | Grupo |
|---|---|---|---|---|
| Todo ítem tiene código de catálogo CUBSO | 11,552 | 65,455 | 17.65 % | origen |
| Todo proceso publica un monto mayor que cero | 6,618 | 57,256 | 11.56 % | origen |
| Ningún contrato se firma antes de la convocatoria | 1,267 | 32,436 | 3.91 % | origen |
| La suma de los ítems equivale al monto del proceso (±1) | 652 | 57,256 | 1.14 % | origen |
| plata.contratos (ocid, id_adjudicacion) existe en plata.adjudicaciones | 153 | 32,436 | 0.47 % | origen |
| Todo monto en otra moneda puede pasarse a soles | 139 | 57,256 | 0.24 % | origen |
| Ninguna adjudicación es anterior a la convocatoria | 133 | 41,923 | 0.32 % | origen |
| Ningún contrato firmado después de la recolección (4 oct 2026) | 7 | 32,436 | 0.02 % | origen |
| Todo ítem tiene estado | 5 | 65,455 | 0.01 % | origen |
| Ningún contrato dura más de 10 años | 5 | 32,436 | 0.02 % | origen |
| Montos adjudicados positivos y bajo 10 mil millones | 4 | 41,923 | 0.01 % | origen |
| Todo proceso indica el tipo de procedimiento | 1 | 57,256 | 0.00 % | origen |

## Todas las pruebas

| Resultado | Grupo | Prueba | Incumplen | Revisadas |
|---|---|---|---|---|
| ✅ pasa | tuberia | Clave única y sin nulos: plata.procesos (ocid) | 0 | 57,256 |
| ✅ pasa | tuberia | Clave única y sin nulos: plata.items (ocid, id_item) | 0 | 65,455 |
| ✅ pasa | tuberia | Clave única y sin nulos: plata.entidades (id_entidad) | 0 | 2,659 |
| ✅ pasa | tuberia | Clave única y sin nulos: plata.proveedores (id_proveedor) | 0 | 25,118 |
| ✅ pasa | tuberia | Clave única y sin nulos: plata.adjudicaciones (ocid, id_adjudicacion) | 0 | 41,923 |
| ✅ pasa | tuberia | Clave única y sin nulos: plata.adjudicacion_proveedor (ocid, id_adjudicacion, id_proveedor) | 0 | 41,874 |
| ✅ pasa | tuberia | Clave única y sin nulos: plata.adjudicacion_items (ocid, id_adjudicacion, id_item) | 0 | 44,308 |
| ✅ pasa | tuberia | Clave única y sin nulos: plata.contratos (ocid, id_contrato) | 0 | 32,436 |
| ✅ pasa | tuberia | Clave única y sin nulos: oro.dim_fecha (fecha) | 0 | 730 |
| ✅ pasa | tuberia | Clave única y sin nulos: oro.dim_entidad (id_entidad) | 0 | 2,659 |
| ✅ pasa | tuberia | Clave única y sin nulos: oro.dim_proveedor (id_proveedor) | 0 | 25,119 |
| ✅ pasa | tuberia | Clave única y sin nulos: oro.dim_procedimiento (id_procedimiento) | 0 | 50 |
| ✅ pasa | tuberia | Clave única y sin nulos: oro.fct_proceso (ocid) | 0 | 57,256 |
| ✅ pasa | tuberia | Clave única y sin nulos: oro.fct_item (ocid, id_item) | 0 | 65,455 |
| ✅ pasa | tuberia | Clave única y sin nulos: oro.fct_adjudicacion (ocid, id_adjudicacion) | 0 | 41,923 |
| ✅ pasa | tuberia | plata.procesos (id_entidad) existe en plata.entidades | 0 | 57,256 |
| ✅ pasa | tuberia | plata.items (ocid) existe en plata.procesos | 0 | 65,455 |
| ✅ pasa | tuberia | plata.adjudicaciones (ocid) existe en plata.procesos | 0 | 41,923 |
| ✅ pasa | tuberia | plata.adjudicacion_proveedor (ocid, id_adjudicacion) existe en plata.adjudicaciones | 0 | 41,874 |
| ✅ pasa | tuberia | plata.adjudicacion_proveedor (id_proveedor) existe en plata.proveedores | 0 | 41,874 |
| ✅ pasa | origen | plata.adjudicacion_items (ocid, id_item) existe en plata.items | 0 | 44,308 |
| ❌ falla | origen | plata.contratos (ocid, id_adjudicacion) existe en plata.adjudicaciones | 153 | 32,436 |
| ✅ pasa | tuberia | oro.fct_proceso (id_entidad) existe en oro.dim_entidad | 0 | 57,256 |
| ✅ pasa | tuberia | oro.fct_proceso (id_procedimiento) existe en oro.dim_procedimiento | 0 | 57,256 |
| ✅ pasa | tuberia | oro.fct_proceso (fecha_publicacion) existe en oro.dim_fecha | 0 | 57,256 |
| ✅ pasa | tuberia | oro.fct_item (ocid) existe en oro.fct_proceso | 0 | 65,455 |
| ✅ pasa | tuberia | oro.fct_adjudicacion (id_proveedor) existe en oro.dim_proveedor | 0 | 41,923 |
| ✅ pasa | tuberia | oro.fct_adjudicacion (fecha_adjudicacion) existe en oro.dim_fecha | 0 | 41,923 |
| ❌ falla | origen | Todo ítem tiene estado | 5 | 65,455 |
| ❌ falla | origen | Todo ítem tiene código de catálogo CUBSO | 11,552 | 65,455 |
| ❌ falla | origen | Todo proceso indica el tipo de procedimiento | 1 | 57,256 |
| ❌ falla | origen | Todo proceso publica un monto mayor que cero | 6,618 | 57,256 |
| ❌ falla | origen | Todo monto en otra moneda puede pasarse a soles | 139 | 57,256 |
| ✅ pasa | origen | Montos de proceso entre 0 y 10 mil millones de soles | 0 | 57,256 |
| ❌ falla | origen | Montos adjudicados positivos y bajo 10 mil millones | 4 | 41,923 |
| ✅ pasa | origen | Montos contratados positivos y bajo 10 mil millones | 0 | 32,436 |
| ✅ pasa | origen | La convocatoria no termina antes de empezar | 0 | 57,256 |
| ✅ pasa | origen | El contrato no termina antes de empezar | 0 | 32,436 |
| ❌ falla | origen | Ningún contrato firmado después de la recolección (4 oct 2026) | 7 | 32,436 |
| ❌ falla | origen | Ningún contrato dura más de 10 años | 5 | 32,436 |
| ✅ pasa | tuberia | es_consorcio coincide con el tipo y nunca lleva RUC | 0 | 25,118 |
| ✅ pasa | tuberia | Personas naturales y otros códigos sin nombre ni RUC | 0 | 25,118 |
| ✅ pasa | tuberia | Solo procesos convocados en 2026 | 0 | 57,256 |
| ❌ falla | origen | Ninguna adjudicación es anterior a la convocatoria | 133 | 41,923 |
| ❌ falla | origen | Ningún contrato se firma antes de la convocatoria | 1,267 | 32,436 |
| ❌ falla | origen | La suma de los ítems equivale al monto del proceso (±1) | 652 | 57,256 |
| ✅ pasa | origen | Dígito verificador correcto en los RUC de empresas | 0 | 10,058 |
| ✅ pasa | tuberia | Bronce y plata.procesos tienen los mismos registros en cada mes | 0 | 57,256 |
| ✅ pasa | tuberia | Bronce y plata.items tienen los mismos registros en cada mes | 0 | 65,455 |
| ✅ pasa | tuberia | Bronce y plata.adjudicaciones tienen los mismos registros en cada mes | 0 | 41,923 |
| ✅ pasa | tuberia | Bronce y plata.contratos tienen los mismos registros en cada mes | 0 | 32,436 |
| ✅ pasa | tuberia | plata.procesos y oro.fct_proceso: mismas filas y mismo dinero | 0 | 57,256 |
| ✅ pasa | tuberia | plata.items y oro.fct_item: mismas filas y mismo dinero | 0 | 65,455 |
| ✅ pasa | tuberia | plata.adjudicaciones y oro.fct_adjudicacion: mismas filas y mismo dinero | 0 | 41,923 |
| ✅ pasa | tuberia | Ningún RUC ni DNI de persona natural en plata u oro | 0 | 183,870 |
| ✅ pasa | tuberia | Ningún nombre completo de persona natural en los textos de plata u oro | 0 | 179,447 |
| ✅ pasa | codigo | El lector de los zip del portal acepta un hash correcto | 0 | 1 |
| ✅ pasa | codigo | El lector de los zip del portal rechaza un hash incorrecto | 0 | 1 |
| ✅ pasa | codigo | Seudónimos estables, dependientes de la clave y sin el número original | 0 | 1 |

## Quién gana

| Tipo | Ganadores distintos | Adjudicaciones | Millones de soles |
|---|---|---|---|
| empresa | 10,058 | 24,639 | 15,681 |
| consorcio | 9,339 | 9,339 | 24,026 |
| persona_natural | 5,073 | 7,037 | 1,200 |
| otro | 648 | 859 | 778 |
| no_publicado | 1 | 49 | 127 |

Montos no convertibles a soles quedan fuera de la suma. "Otro" son códigos que no son RUC peruanos válidos.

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
