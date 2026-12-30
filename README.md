# Radar de Compras Públicas del Perú

**¿A quién le compra el Estado peruano, cuánto paga y qué compras se quedan sin proveedor?**
Este proyecto toma los datos públicos de contrataciones de 2026, los ordena, comprueba si son confiables y los deja
listos para responder ese tipo de preguntas. También estima, desde el día de la publicación, qué compras corren más riesgo
de quedar desiertas, y tiene un asistente que contesta preguntas sobre la ley y los datos mostrando su fuente.

| | |
|---|---|
| Compras analizadas | 57,256 procesos y 65,455 ítems, publicados del 5 de enero al 2 de octubre de 2026 |
| Comprobaciones sobre los datos | 57: pasan 44, hay 13 advertencias y ningún error |
| Pruebas automáticas del código | 305, con datos inventados |
| Herramientas | Python, SQL, PySpark, DuckDB, Databricks (Delta Lake), scikit-learn, LightGBM, modelos de lenguaje con búsqueda en documentos (RAG), MLflow, Streamlit, Power BI, pytest y GitHub Actions |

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

En parte, sí. Un modelo estima ese riesgo el día en que se publica la compra y **se evaluó dos veces con compras que no había visto**:
11,015 de mayo y junio de 2026, y 10,118 del 1 de agosto al 2 de octubre que ya tenían resultado. En la segunda, las predicciones
quedaron guardadas, con su huella publicada, antes de recibir los resultados.

![De cada 100 compras marcadas, quedaron desiertas 43 con el modelo y 36 con una regla simple en la prueba, y 47 y 35 en el examen final](docs/modelo_precision.svg)

- **Ayuda a priorizar; no es un veredicto.** Más de la mitad de las compras marcadas no queda desierta. No califica a entidades, y no
  se publican predicciones.
- **No se recomienda en compras largas**, como las licitaciones públicas: ahí pasó una evaluación y falló la otra.
- **Se cuidó no leer la respuesta.** El monto parece un gran dato, pero aparece cuando la compra avanza: lo tenía el 22 % de las que
  seguían abiertas en octubre y el 91 % de esas mismas en diciembre. Por eso el modelo no lo usa.

Para saber más: [ficha del modelo](docs/modelo_ficha.md), [un ejemplo con sus razones](docs/modelo_ejemplo.md),
[seguimiento mes a mes](docs/modelo_seguimiento.md) y [diseño completo](docs/modelo_diseno.md).

## Un asistente que responde y muestra de dónde lo sacó

Contesta en español dos tipos de preguntas: **qué dice la ley** (Ley 32069 y su Reglamento, norma actualizada al 21 de octubre de 2026)
y **qué pasó con las compras de 2026**. Muestra el artículo con la frase exacta, o la consulta que hizo a las tablas. Si no puede
comprobar algo, dice que no lo sabe.

![El asistente responde sobre la ley, sobre los datos y se niega a señalar a una entidad](docs/asistente_demo.gif)

*Respuestas guardadas; la espera real de estas fue de 2 a 7 segundos. En la prueba, la mitad tardó 10.4 segundos o menos y la más lenta, 75.
En obras, el plazo de pago de las valorizaciones lo fija el Reglamento.*

**Se evaluó con 80 preguntas que no se usaron para construirlo.** Las metas se escribieron antes, la huella de las preguntas se publicó
antes de abrirlas y la prueba se abrió una sola vez. Las respuestas sobre la ley las calificó una persona, sin que se le dijera cuál era
del asistente.

<!-- resultados del asistente: los escribe asistente/07_ficha.py -->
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

En las 36 preguntas sobre la ley, el mismo modelo sin leerla acertó 19; con el asistente, 29.
<!-- fin de los resultados -->

- **Su defecto más claro:** cuatro veces dijo que no podía responder sobre adjudicaciones cuando sí tenía el dato. Leyó mal la descripción
  de las tablas.
- **Las comprobaciones garantizan que la cita exista, no que la respuesta sea correcta.**
- **Informa, no asesora.** Está hecho para no opinar sobre casos concretos, no señalar a entidades ni personas y no responder sobre otros años.
- Las preguntas las escribió una IA aparte y se contrastaron con el texto oficial; no las redactó alguien experto en la ley.

Para saber más: [ficha](docs/asistente_ficha.md), [diseño y metas](docs/asistente_diseno.md), [cómo se eligió](docs/asistente_seleccion.md),
[el buscador](docs/asistente_buscador.md) y [las 80 preguntas con sus respuestas](docs/asistente_examen.json).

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

Para probar el asistente, en un entorno aparte. Así se abre con las respuestas guardadas, sin conexión ni cuenta:

```powershell
python -m venv .venv-demo
.venv-demo\Scripts\python -m pip install -r requirements-demo.txt
$env:RADAR_DEMO = "guardada"
.venv-demo\Scripts\python -m streamlit run asistente\demo.py
```

Para hacerle preguntas nuevas hacen falta el perfil `radar` de Databricks y preparar antes la norma y las tablas, con `asistente\01_norma.py`,
`02_vistas.py` y `04_buscador.py`.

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
  `data/raw`). Así se leyeron los tres archivos del examen final, pero el proceso completo con ese tipo de archivo solo
  se probó con datos inventados.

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
