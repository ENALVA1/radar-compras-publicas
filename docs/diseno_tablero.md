# Diseño del tablero

Generado por `src/07_exportar_tablero.py`. El tablero está en `powerbi/`, en formato de texto. Los valores de
control salen de DuckDB sobre las mismas tablas que leerá Power BI: si una tarjeta no los muestra, algo está mal.

Datos hasta el 4/10/2026. El último mes está incompleto.

## Qué es un proceso cerrado

Un proceso está **cerrado** cuando ninguno de sus ítems sigue abierto. Un ítem está abierto si está convocado, suspendido,
en apelación, devuelto a una etapa anterior, a la espera de que se registre un efecto, o sin estado.

Importa porque un proceso recién convocado todavía no pudo quedar desierto. Incluirlo en el total baja la tasa sin que nada
haya mejorado. Es como calcular un promedio antes de que la simulación llegue al equilibrio.

| Mes | Procesos | Tasa simple % | Cerrados | Tasa sobre cerrados % |
|---|---|---|---|---|
| 2026-01 | 1,009 | 10.6 | 941 | 11.4 |
| 2026-02 | 4,907 | 11.3 | 4,653 | 11.9 |
| 2026-03 | 8,265 | 14.6 | 7,759 | 15.4 |
| 2026-04 | 8,069 | 15.3 | 7,516 | 16.3 |
| 2026-05 | 7,635 | 15.9 | 7,023 | 17.1 |
| 2026-06 | 7,323 | 15.7 | 6,621 | 17.3 |
| 2026-07 | 6,584 | 16.1 | 5,790 | 18.1 |
| 2026-08 | 6,606 | 13.1 | 5,008 | 17.1 |
| 2026-09 | 6,342 | 5.3 | 2,008 | 15.1 |
| 2026-10 | 516 | 0.6 | 13 | 0.0 |

**Total: 13.5 % simple y 16.1 % sobre cerrados** (47,332 de 57,256 procesos).

**La tasa sobre cerrados corrige una parte del sesgo, no todo.** Los cerrados de los meses recientes no son una muestra al
azar: los que terminan antes aparecen primero. Si los desiertos se resuelven más rápido o más lento que las adjudicaciones,
la tasa reciente queda desviada. No conviene leer tendencias en los dos o tres últimos meses.

La definición es una decisión nuestra. Con otras dos, el resultado cambia poco:

| Definición | Procesos cerrados | Tasa de desiertos % |
|---|---|---|
| **La que usamos** | 47,332 | 16.1 |
| Más amplia: solo cuentan como abiertos los convocados, suspendidos o sin estado | 48,694 | 15.7 |
| Más estricta: también quedan abiertos los adjudicados sin consentir | 45,641 | 16.7 |

"Desierto" aquí significa que **al menos un ítem** del proceso quedó sin proveedor.

## Tablas y relaciones

| Tabla | Una fila es | Filas |
|---|---|---|
| dim_mes | un mes de convocatoria | 10 |
| dim_entidad | una entidad compradora | 2,659 |
| dim_procedimiento | un procedimiento, método y tipo de compra | 50 |
| hecho_proceso | un proceso | 57,256 |
| resumen_adjudicacion | mes, procedimiento y tipo de ganador (vigentes) | 648 |
| resumen_grupo | mes, procedimiento y grupo de catálogo (cerrados) | 1,747 |
| calidad_controles | un control de calidad | 57 |

Relaciones de uno a muchos, con filtro en un solo sentido, desde cada dimensión hacia las tablas que tienen su columna:
`mes`, `id_procedimiento` e `id_entidad`. **La entidad y el departamento solo filtran `hecho_proceso`**; no deben ponerse
como filtro en la página 2. `calidad_controles` queda suelta.

**No hay ganadores individuales.** Las adjudicaciones llegan sumadas; las personas naturales y el tipo "Otro" son una sola
categoría cada uno, sin nombre ni código.

## Medidas DAX

Están en [Medidas.tmdl](../powerbi/radar.SemanticModel/definition/tables/Medidas.tmdl), con su descripción. Los títulos y las
notas que llevan cifras también son medidas, para que se actualicen con los datos.

Con menos de 30 casos cerrados, la tasa queda en blanco: un solo caso la movería demasiado.

## Página 1. ¿En qué y dónde compra el Estado?

| Gráfico | Campos | Medida | Valor de control | Qué se aprende |
|---|---|---|---|---|
| Tarjetas | | `Procesos`, `Monto convocado`, `Entidades`, `% sin monto` | 57,256; S/ 68,741.3 millones; 2,659; 11.6 % | El tamaño de lo analizado y cuánto falta |
| Barras: monto por tipo de compra | `tipo_compra` | `Monto convocado`, `Procesos` | ver tabla | Pocas obras concentran la mayor parte del monto |
| Barras: monto por departamento | `departamento` | `Monto convocado` | ver tabla | Dónde está la entidad que compra, no dónde se ejecuta |
| Columnas: procesos por mes | `dim_mes[etiqueta]` | `Procesos` | 2026-03: 8,265 | Ritmo del año; el último mes está incompleto |

| Tipo de compra | Procesos | Millones de soles |
|---|---|---|
| Obras | 8,228 | 41,390.0 |
| Servicios | 24,506 | 16,199.0 |
| Bienes | 24,522 | 11,152.3 |

| Departamento (5 mayores) | Procesos | Millones de soles |
|---|---|---|
| Lima | 15,701 | 23,106.9 |
| Cusco | 4,839 | 3,957.7 |
| Áncash | 3,648 | 3,809.7 |
| Piura | 1,690 | 3,796.2 |
| Junín | 2,472 | 3,557.3 |

**El monto convocado está inflado:** S/ 9,403.0 millones repiten la entidad, el nombre, la descripción y el monto de
otro registro ([detalle](reconvocatorias.md)). La página lo advierte en una nota.

## Página 2. ¿Quién gana?

| Gráfico | Campos | Medida | Valor de control | Qué se aprende |
|---|---|---|---|---|
| Tarjetas | | `Adjudicaciones`, `Monto adjudicado` | 39,317; S/ 37,847.1 millones | Solo adjudicaciones vigentes |
| Dos barras al 100 %, juntas | `tipo_ganador` | `% de adjudicaciones`, `% del monto` | ver tabla | Ganar muchas veces no es lo mismo que recibir más dinero |
| Barras al 100 % por tipo de compra | `tipo_compra`, `tipo_ganador` | `% del monto` | ver tabla | Los consorcios dominan en obras, no en bienes |

| Tipo de ganador | Adjudicaciones | % de adjudicaciones | Millones de soles | % del monto |
|---|---|---|---|---|
| Consorcio | 8,509 | 21.6 | 21,177.0 | 56.0 |
| Empresa | 23,206 | 59.0 | 14,728.3 | 38.9 |
| Persona natural | 6,705 | 17.1 | 1,079.1 | 2.9 |
| Otro | 852 | 2.2 | 738.1 | 2.0 |
| No publicado | 45 | 0.1 | 124.6 | 0.3 |

| Tipo de compra | Tipo de ganador | Adjudicaciones | % del monto |
|---|---|---|---|
| Bienes | Empresa | 14,266 | 79.3 |
| Bienes | Consorcio | 505 | 8.0 |
| Bienes | Persona natural | 2,648 | 6.5 |
| Bienes | Otro | 139 | 5.5 |
| Bienes | No publicado | 33 | 0.7 |
| Obras | Consorcio | 4,080 | 87.1 |
| Obras | Empresa | 787 | 12.7 |
| Obras | Persona natural | 16 | 0.2 |
| Servicios | Empresa | 8,153 | 56.2 |
| Servicios | Consorcio | 3,924 | 35.5 |
| Servicios | Persona natural | 4,041 | 4.8 |
| Servicios | Otro | 713 | 2.8 |
| Servicios | No publicado | 12 | 0.6 |

Nota visible: "Un consorcio recibe un código nuevo en cada participación. No se puede saber cuántas veces gana el mismo".

## Página 3. ¿Qué compras se quedan sin proveedor?

| Gráfico | Campos | Medida | Valor de control | Qué se aprende |
|---|---|---|---|---|
| Tarjetas | | `Tasa de desiertos`, `Procesos cerrados` | 16.1 %; 47,332 | La cifra principal, sobre cerrados |
| Dos líneas por mes | `dim_mes[etiqueta]` | `Tasa simple`, `Tasa de desiertos` | 2026-09: 5.3 % y 15.1 % | Por qué la tasa sobre todos los procesos cae al final |
| Barras: tasa por grupo | `resumen_grupo[grupo]` | `Tasa por item`, `Items cerrados` | total 15.8 %; ver tabla | Qué cuesta más comprar |
| Barras: tasa por departamento | `departamento` | `Tasa de desiertos`, `Procesos cerrados` | ver tabla | Diferencias regionales, sin explicar su causa |
| Barras: tasa por tipo de compra | `tipo_compra` | `Tasa de desiertos` | ver tabla | Los bienes quedan desiertos más que las obras |

| Tipo de compra | Procesos | Tasa simple % | Cerrados | Tasa sobre cerrados % |
|---|---|---|---|---|
| Bienes | 24,522 | 16.7 | 20,771 | 19.5 |
| Obras | 8,228 | 7.7 | 6,229 | 10.0 |
| Servicios | 24,506 | 12.2 | 20,332 | 14.5 |

| Grupo de catálogo | Ítems cerrados | Tasa por ítem % |
|---|---|---|
| Combustibles y lubricantes | 2,659 | 33.2 |
| Servicios de salud | 713 | 30.3 |
| Servicios de alimentación | 619 | 27.6 |
| Tuberías, filtros y climatización | 302 | 20.5 |
| Servicios agropecuarios | 341 | 20.2 |
| Vehículos y repuestos | 476 | 18.9 |
| Transporte y alquiler de vehículos | 1,302 | 18.7 |
| Sin código de catálogo | 9,497 | 18.6 |
| Otros grupos | 3,734 | 17.8 |
| Ingeniería y supervisión de obras | 4,580 | 17.3 |
| Informática y comunicaciones | 310 | 17.1 |
| Productos agropecuarios | 575 | 16.9 |
| Medicamentos | 1,334 | 16.0 |
| Laboratorio | 949 | 15.3 |
| Químicos y gases | 315 | 14.3 |
| Materiales de construcción | 2,456 | 13.4 |
| Seguros y servicios financieros | 469 | 12.6 |
| Ropa y uniformes | 386 | 12.4 |
| Obras y mantenimiento de infraestructura | 12,728 | 12.3 |
| Internet, agua y otros servicios públicos | 575 | 11.8 |
| Alimentos | 1,700 | 11.3 |
| Equipos e insumos médicos | 1,060 | 11.2 |
| Limpieza y residuos | 422 | 10.4 |
| Alquiler de locales y gestión | 2,223 | 8.6 |
| Seguridad y vigilancia | 577 | 8.3 |
| Impresión, publicidad y difusión | 972 | 5.0 |
| Servicios ambientales | 1,224 | 4.1 |

| Departamento | Procesos | Tasa simple % | Cerrados | Tasa sobre cerrados % |
|---|---|---|---|---|
| Lambayeque | 1,212 | 19.5 | 959 | 24.4 |
| Moquegua | 1,112 | 18.2 | 882 | 22.8 |
| Junín | 2,472 | 17.2 | 2,035 | 20.8 |
| Cusco | 4,839 | 17.8 | 4,113 | 20.7 |
| Huancavelica | 1,387 | 16.9 | 1,175 | 20.0 |
| Puno | 3,064 | 16.7 | 2,544 | 19.9 |
| Madre de Dios | 494 | 16.8 | 424 | 19.6 |
| La Libertad | 2,062 | 15.6 | 1,666 | 19.3 |
| Tacna | 994 | 15.6 | 803 | 18.9 |
| Callao | 980 | 14.6 | 774 | 18.5 |
| Arequipa | 2,235 | 14.6 | 1,759 | 18.2 |
| Ayacucho | 2,081 | 15.4 | 1,828 | 17.5 |
| Pasco | 769 | 14.0 | 606 | 17.3 |
| Apurímac | 2,444 | 14.4 | 2,065 | 17.0 |
| Huánuco | 1,726 | 14.5 | 1,477 | 16.7 |
| Ucayali | 1,202 | 13.4 | 995 | 16.1 |
| San Martín | 1,163 | 12.6 | 1,012 | 14.4 |
| Piura | 1,690 | 11.6 | 1,391 | 13.9 |
| Lima | 15,701 | 11.0 | 12,908 | 13.0 |
| Amazonas | 844 | 11.1 | 720 | 12.8 |
| Áncash | 3,648 | 10.4 | 2,957 | 12.7 |
| Ica | 1,117 | 9.9 | 897 | 12.4 |
| Loreto | 1,326 | 10.0 | 1,158 | 11.2 |
| Cajamarca | 2,391 | 9.0 | 1,900 | 11.1 |
| Tumbes | 303 | 9.9 | 284 | 10.6 |

El gráfico muestra los 12 grupos con mayor tasa. Deja fuera 13,231 ítems sin código o de grupos pequeños, y lo dice en una
nota. La tasa es **por convocatoria, no por compra**: 7,236 procesos son una segunda convocatoria o posterior.

Los nombres de los grupos son etiquetas nuestras sobre los dos primeros dígitos del código, no nombres oficiales. La
diferencia de los combustibles no se debe solo al procedimiento: dentro de Subasta Inversa Electrónica, y sin contar ítems
sin código, es de 34.3 % frente a 12.3 % del resto.

Nota visible: "Que una compra quede desierta no indica una falta de la entidad. Puede deberse al precio, a los requisitos o a
que hay pocos proveedores; estos datos no lo distinguen".

## Página 4. ¿Se puede confiar en estos datos?

| Gráfico | Campos | Medida | Valor de control | Qué se aprende |
|---|---|---|---|---|
| Tarjetas por resultado | `resultado` | `Controles` | Correcto: 44; Advertencia: 13 | El estado general de un vistazo |
| Barras: advertencias | `regla` | `% de filas con problema` | ver tabla | Qué campos conviene usar con cuidado |
| Tabla: original y nuestro conteo | `regla`, `conteo_en_original`, `filas_con_problema` | | iguales en todas | Los problemas ya venían en la fuente |
| Texto fijo | | | corte 4/10/2026 | Fecha, fuente, licencia y límites |

| Advertencia (5 mayores) | Filas | % |
|---|---|---|
| Todo ítem tiene código de catálogo CUBSO | 11,552 | 17.6 |
| Todo proceso publica un monto mayor que cero | 6,618 | 11.6 |
| Ningún contrato se firma antes de la convocatoria | 1,267 | 3.9 |
| Ningún ítem figura en más de una adjudicación | 950 | 2.2 |
| La suma de los ítems equivale al monto del proceso (±1) | 652 | 1.1 |

## Comparación con DuckDB

El 28 de diciembre de 2026 se abrió el tablero en Power BI Desktop, en una computadora con Windows. Cada medida de las
tarjetas y gráficos se consultó en su modelo y se comparó con el mismo cálculo en SQL sobre DuckDB. Valores comparados:

| Filtro | Página 1 | Página 2 | Página 3 | Total |
|---|---|---|---|---|
| Sin filtros | 70 | 38 | 63 | 171 |
| Tipo de compra: Bienes | 66 | 22 | 61 | 149 |
| Tipo de compra: Servicios | 66 | 22 | 61 | 149 |
| Tipo de compra: Obras | 66 | 14 | 46 | 126 |
| Mes: septiembre | 61 | 30 | 35 | 126 |
| Mes: octubre | 59 | 20 | 5 | 84 |
| Departamento: Lima | 22 | 38 | 39 | 99 |
| **Total** | 410 | 184 | 310 | **904** |

**La diferencia relativa máxima fue menor que 0.00000000000001 (10⁻¹⁴)**, propia del redondeo de los decimales. En la página
4 también coincidieron las 57 reglas, con su conteo en el original y en estas tablas, y las cuatro tarjetas.

- Son valores calculados, no leídos de la pantalla. Se cuentan los de cada gráfico aunque se repitan entre filtros.
- El filtro de departamento solo está en la página 1. En las otras dos se aplicó por programa, y no afecta a las
  adjudicaciones ni a los grupos de ítems.
- El programa de comparación no está en el repositorio, porque depende del motor interno de Power BI Desktop. Los valores de
  control de este documento permiten revisar las cifras principales a mano.

## Reglas de presentación

- Ordenar las barras de mayor a menor y mostrar siempre el número de casos junto a cada tasa.
- Marcar el último mes como incompleto con un asterisco.
- Filtros de tipo de compra y mes en las páginas 1 a 3; departamento solo en la 1, donde filtra todos los gráficos.
- Un color principal (verde azulado). Los tipos de ganador tienen color propio y los que quedan juntos se distinguen con
  daltonismo rojo-verde, comprobado con una simulación.
- No mostrar un ranking de entidades por tasa ni usar rojo para señalar entidades o departamentos.
- Pie en todas las páginas: "Fuente: OECE, a través de Open Contracting Partnership, CC BY 4.0. Datos transformados".
