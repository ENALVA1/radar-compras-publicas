# Radar de Compras Públicas del Perú

**¿A quién le compra el Estado peruano, cuánto paga y qué compras se quedan sin proveedor?**
Este proyecto toma los datos públicos de contrataciones de 2026, los ordena, comprueba si son confiables y los deja
listos para responder ese tipo de preguntas.

| | |
|---|---|
| Compras analizadas | 57,256 procesos y 65,455 ítems, publicados del 5 de enero al 2 de octubre de 2026 |
| Comprobaciones sobre los datos | 57: pasan 44, hay 13 advertencias y ningún error |
| Pruebas automáticas del código | 132, con datos inventados |
| Herramientas | Python, SQL, PySpark, DuckDB, Databricks (Delta Lake), scikit-learn, LightGBM, Power BI, pytest y GitHub Actions |

## Qué problema resuelve

Los datos son públicos, pero no se pueden usar directamente: vienen en un archivo muy anidado, mezclan varios años,
contienen errores de registro e incluyen el DNI de miles de personas. Este proyecto automatiza ese trabajo y deja
constancia de qué tan confiable es el resultado.

## Qué se encontró

- **Más de la mitad del dinero adjudicado (56 %) va a consorcios**, es decir, a empresas que se asocian para una compra.
  Se debe a las obras, donde llegan al 87 %. En bienes y servicios son el 24 %.
- **El 16.1 % de los procesos cerrados tuvo al menos un ítem desierto**, es decir, sin proveedor. En los ítems de
  combustibles y lubricantes la tasa es del 33 %, frente al 16 % del total de ítems.
- **Muchas de esas compras se resuelven después.** Una compra desierta se vuelve a convocar como otro proceso. Siguiendo
  cada compra desde su primera convocatoria, quedó desierta el 15.0 % al primer intento y el 5.7 % en la última conocida.
  Así se cuenta en [compras convocadas más de una vez](docs/reconvocatorias.md).
- **6,618 procesos (11.6 %) aparecen con monto cero.** En 6,528 encaja con la norma: siguen en curso, y la entidad puede
  reservar el monto hasta adjudicar. Los otros 90 ya tienen una adjudicación y no se sabe por qué siguen en cero.
  Tratar esos ceros como montos reales habría dado promedios falsos.
- **1,267 contratos figuran firmados antes de la convocatoria**, la mayoría (1,001) en régimen especial. Podría ser un registro
  tardío; los datos no permiten afirmar que haya una irregularidad.

El detalle está en el [reporte de calidad](docs/reporte_calidad.md).

## El tablero

Cuatro páginas en Power BI, una por pregunta. Los títulos con cifras se recalculan al filtrar, y no se muestra una tasa
con menos de 30 casos cerrados.

**1. En qué y dónde compra el Estado**

![Página 1: monto convocado por tipo de compra, mes y departamento](docs/tablero_1_compras.png)

**2. Quién gana**

![Página 2: parte de las adjudicaciones y del monto por tipo de ganador](docs/tablero_2_ganadores.png)

**3. Qué compras se quedan sin proveedor**

![Página 3: tasa de desiertos por mes, tipo de compra, grupo y departamento](docs/tablero_3_desiertos.png)

**4. Se puede confiar en estos datos**

![Página 4: reglas que los datos incumplen y su conteo en el original](docs/tablero_4_calidad.png)

El 28 de diciembre de 2026 se compararon 904 valores del tablero con DuckDB, sin filtros y con seis filtros distintos,
y [todos coincidieron](docs/diseno_tablero.md#comparación-con-duckdb). El archivo está en [`powerbi/`](powerbi) y las definiciones, en el [diseño](docs/diseno_tablero.md).

## ¿Se puede saber desde el primer día qué compra quedará desierta?

En parte, sí. Un modelo estima ese riesgo el día en que se publica la compra, para decidir cuáles revisar primero. Se probó una sola
vez, con 11,015 compras de mayo y junio de 2026 que no había visto:

![De cada 100 compras marcadas, 43 quedan desiertas con el modelo, 36 con una regla simple y 21 al azar](docs/modelo_precision.svg)

- **Es una ayuda para priorizar, no un veredicto:** más de la mitad de las compras marcadas sí consigue proveedor. No califica a
  entidades, y no se publican predicciones.
- **No sirve para todo.** En las compras largas, como las licitaciones públicas, una regla simple ordenó mejor el riesgo. La ficha
  recomienda no usarlo ahí.
- **Se cuidó no hacer trampa.** El monto, por ejemplo, parece un gran dato, pero suele aparecer cuando la compra ya avanzó. Usarlo
  sería leer la respuesta. El criterio se escribió antes de entrenar, y el modelo se congeló antes de abrir la prueba.
- **Pasó un segundo examen, más exigente.** Las predicciones de 11,215 compras de agosto a octubre se guardaron antes de recibir los
  datos de diciembre. De cada 100 marcadas, 47 quedaron desiertas, frente a 35 con la regla simple. En las de un solo ítem fueron
  41 y 33. Unas 1,100 aún no tienen resultado.

Para saber más: [ficha del modelo](docs/modelo_ficha.md), [un ejemplo con sus razones](docs/modelo_ejemplo.md),
[seguimiento mes a mes](docs/modelo_seguimiento.md) y [diseño completo](docs/modelo_diseno.md).

## Cómo funciona

```mermaid
flowchart LR
    F[Datos públicos<br/>del OECE] --> B[Bronce<br/>copia sin cambios]
    B --> P[Plata<br/>tablas limpias,<br/>sin datos de personas]
    P --> O[Oro<br/>modelo para análisis]
    O --> C{57 controles}
    C -->|hay un error| X[Se detiene:<br/>no se publica]
    C -->|sin errores| R[Base aprobada<br/>y reporte]
```

Cada incoherencia se cuenta dos veces, en el archivo original y en las tablas finales, con dos programas distintos. Si
los números coinciden, venía en los datos y se informa como advertencia. Si no, el error es del proyecto y todo se
detiene. Aquí está [la comparación regla por regla](docs/origen_de_las_fallas.md).

## La misma transformación en Databricks

La laptop descarga los datos y quita los datos personales; a la nube solo llega lo ya protegido. La clave secreta y los
datos originales nunca salen de la laptop. Desde ahí trabaja Databricks:

```mermaid
flowchart LR
    L[Laptop:<br/>archivos protegidos] -->|llega un archivo| B[Bronce<br/>PySpark]
    B --> P[Plata<br/>PySpark]
    P --> C1{Controles}
    C1 --> O[Oro<br/>SQL]
    O --> C2{Controles}
```

El job está [definido como código](databricks/job.json) y se activa cuando llega un archivo nuevo. Repetirlo no duplica
datos: cada mes se reconoce por la huella de su archivo y, si cambió, se reemplaza entero. Los resultados se
[comparan con DuckDB](docs/comparacion_databricks.md) mes por mes y fila por fila. También se probó con un total falso a
propósito: el control falló y las tablas finales no cambiaron.

## Las tablas finales

Tres tablas de hechos en el centro y cuatro que dan contexto, lo que se conoce como modelo estrella:

```mermaid
erDiagram
    dim_entidad ||--o{ fct_proceso : convoca
    dim_procedimiento ||--o{ fct_proceso : clasifica
    dim_fecha ||--o{ fct_proceso : publica
    fct_proceso ||--|{ fct_item : contiene
    fct_proceso ||--o{ fct_adjudicacion : termina_en
    dim_proveedor ||--o{ fct_adjudicacion : gana
    dim_fecha ||--o{ fct_adjudicacion : adjudica
```

| Tabla | Una fila representa | Filas |
|---|---|---|
| `fct_proceso` | una compra convocada | 57,256 |
| `fct_item` | un producto, servicio u obra dentro de una compra | 65,455 |
| `fct_adjudicacion` | una compra ganada por un proveedor, con sus contratos sumados | 41,923 |
| `dim_entidad` | una entidad pública que compra | 2,659 |
| `dim_proveedor` | un código de ganador: empresa, consorcio o persona | 25,119 |
| `dim_procedimiento` | un tipo de procedimiento de compra | 50 |
| `dim_fecha` | un día | 730 |

Al sumar dinero: usa `es_vigente = true` en las adjudicaciones, para no contar las anuladas, y no sumes procesos e ítems
juntos, porque es el mismo monto con distinto detalle.

## Cómo ejecutarlo

Con Python 3.14, en PowerShell y desde esta carpeta. Descarga 155 MB y tarda un par de minutos.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -I src\ejecutar.py
```

Después se pueden generar los archivos sin datos personales para la nube y las tablas del tablero:

```powershell
.venv\Scripts\python -I src\06_preparar_nube.py
.venv\Scripts\python -I src\07_exportar_tablero.py
```

El tablero está guardado como texto (PBIP), sin datos. Este comando crea en `data/powerbi_local` una copia con la ruta de
tus datos; ábrela con Power BI Desktop y pulsa **Actualizar**:

```powershell
.venv\Scripts\python -I src\11_tablero.py preparar
```

Para usar Databricks hace falta una cuenta propia y un perfil llamado `radar` en `~/.databrickscfg`, con la dirección del
espacio de trabajo y `auth_type = external-browser`:

```powershell
.venv\Scripts\python -m pip install -r requirements-nube.txt
.venv\Scripts\python -I src\08_databricks.py desplegar
.venv\Scripts\python -I src\08_databricks.py subir
.venv\Scripts\python -I src\10_comparar_databricks.py
```

Para repetir el modelo hay que descargar también los datos de 2025. Los programas de `modelo/` están numerados en orden; la prueba ya
abierta no se puede volver a abrir. Con estos se preparan los datos y se repite la elección:

```powershell
.venv\Scripts\python -I modelo\01_descargar_2025.py
.venv\Scripts\python -I modelo\02_base.py
.venv\Scripts\python -I modelo\03_convocatorias.py
.venv\Scripts\python -I modelo\05_elegir.py
```

Las pruebas del código no necesitan los datos:

```powershell
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m pytest
```

GitHub Actions repite estos dos últimos comandos en cada cambio ([flujo](.github/workflows/pruebas.yml)).

## Protección de datos personales

El RUC de una persona natural contiene su DNI. En las tablas finales se reemplaza por un código generado con una clave
secreta que no está en el repositorio, y se quitan nombres, direcciones, correos y teléfonos. Los datos originales
tampoco están en el repositorio. Es seudonimización: quien tenga la clave podría rehacer el vínculo.

Los archivos para la nube se arman con una lista de campos permitidos, de modo que un campo nuevo de la fuente queda fuera.
Antes de publicarse, un control relee lo ya escrito y se detiene si encuentra el RUC o DNI de una persona, el nombre
completo de un participante, un correo o un teléfono. Las descripciones de procesos e ítems no se suben: son texto libre.

## Limitaciones

- **La copia de los datos es del 4 de octubre de 2026** y el último proceso que contiene se publicó el 2. Octubre está
  incompleto y faltan noviembre y diciembre.
- **El tablero solo se probó en una computadora con Windows.**
- **Los meses recientes no se pueden comparar con los primeros**, porque muchos de sus procesos seguían abiertos. La tasa
  de desiertos usa solo procesos cerrados, pero eso no elimina todo el sesgo: los que terminan antes aparecen primero.
- **El monto convocado está inflado.** Una convocatoria anulada o retrotraída puede volver a registrarse con otro código:
  S/ 9,403 de los 68,741 millones repiten entidad, nomenclatura, descripción y monto. El monto adjudicado casi no se ve
  afectado (S/ 1.8 millones).
- **Los datos provienen de una republicación.** El portal del OECE no permite descargas por programa, así que se usa el
  registro de Open Contracting Partnership. Este declara que recolecta los datos una vez al mes, pero al 28 de
  diciembre de 2026 su última copia seguía siendo la del 4 de octubre.
- **Las cifras de esta página corresponden a un archivo concreto**, el que tiene el SHA-256 anotado en
  [docs/manifiesto_datos.json](docs/manifiesto_datos.json). Una descarga nueva puede dar otros números.
- **No se puede seguir a un consorcio en el tiempo.** Ninguno de los 9,339 códigos de consorcio gana más de una vez,
  mientras que 4,450 empresas sí: el código parece cambiar en cada participación. Por eso no se sabe cuántas veces gana
  un mismo consorcio ni qué empresas lo integran, y el número de consorcios no es comparable con el de empresas.
- **El número de participantes no equivale a ofertas.** Los documentos revisados del OECE no definen ese campo.
- **La limpieza de nombres en textos libres no es perfecta.** Podría quedar el nombre de alguien que no es proveedor.
- El código acepta archivos mensuales bajados a mano del portal (`AAAA-MM_seace_v3_json.zip` y su `.sha`, en
  `data/raw`), pero eso solo se probó con datos inventados.

## Fuente y licencia de los datos

Datos del **Organismo Especializado para las Contrataciones Públicas Eficientes (OECE)**, publicados en su
[portal de contrataciones abiertas](https://contratacionesabiertas.oece.gob.pe/) y obtenidos a través del
[Data Registry](https://data.open-contracting.org/en/publication/135) de **Open Contracting Partnership**, con licencia
[Creative Commons Atribución 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.es).

**Cambios realizados:** se filtraron los procesos de 2026, se convirtieron a tablas, se pasaron montos a soles y se
seudonimizó a las personas naturales. Ni el OECE ni Open Contracting Partnership avalan este proyecto.

## Autor

**Angelo Enzo Alvarez Espinoza**, estudiante de Física en la Universidad Nacional Mayor de San Marcos (UNMSM). Vengo de
la simulación computacional: uso métodos Monte Carlo en dinámica molecular (LAMMPS/OVITO).

LinkedIn: [Angelo Alvarez Espinoza](https://www.linkedin.com/in/angelo-alvarez-espinoza) · GitHub: [ENALVA1](https://github.com/ENALVA1)
