# Radar de Compras Públicas del Perú

Proceso de datos (ELT) reproducible sobre las contrataciones del Estado peruano convocadas en 2026:
57 256 procesos, 65 455 ítems y 41 923 adjudicaciones, con pruebas automáticas y protección de datos personales.

**Estado:** fase 1 terminada (carga, modelo de tablas y pruebas). Herramientas: Python, DuckDB, SQL, Parquet y pytest.

## Cómo ejecutarlo

Con Python 3.14, en PowerShell y desde esta carpeta:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -I src\01_descargar.py     # 155 MB; si ya está y no cambió, no descarga
.venv\Scripts\python -I src\02_bronce.py        # unos 20 s
.venv\Scripts\python -I src\03_plata_oro.py     # alrededor de 1 min
.venv\Scripts\python -m pytest                  # 12 pruebas fallan a propósito, ver abajo
.venv\Scripts\python -I src\04_reporte.py
```

## Cómo está organizado

| Capa | Qué contiene | Dónde |
|---|---|---|
| Bronce | El JSON original de cada proceso, sin cambios, con mes de origen y fecha de carga | `data/processed/bronce` (Parquet) |
| Plata | 8 tablas limpias con tipos, claves y sin datos de personas | `data/processed/radar.duckdb`, esquema `plata` |
| Oro | Modelo estrella para análisis | misma base, esquema `oro` |

### Grano del modelo estrella

El grano dice qué representa **una fila**.

| Tabla | Una fila es |
|---|---|
| `fct_proceso` | un proceso de contratación |
| `fct_item` | un ítem dentro de un proceso |
| `fct_adjudicacion` | una adjudicación a un proveedor, con sus contratos ya sumados |
| `dim_entidad` | una entidad compradora |
| `dim_proveedor` | un ganador |
| `dim_procedimiento` | una combinación de procedimiento, método y categoría |
| `dim_fecha` | un día |

No sumes montos de `fct_proceso` y `fct_item` juntos: es el mismo dinero con distinto detalle.

## Pruebas

47 de 59 pasan. Las 12 que fallan son incoherencias de los datos publicados, no del código, y quedan en rojo
porque relajar la regla ocultaría el problema. Detalle en [docs/reporte_calidad.md](docs/reporte_calidad.md).

## Decisiones

- **Fuente.** El portal del OECE rechaza las descargas por programa (403). En lugar de saltar ese filtro se usa el
  [registro de Open Contracting Partnership](https://data.open-contracting.org/en/publication/135), que republica
  los mismos datos para descarga masiva.
- **Mes.** Regla del portal: inicio de la convocatoria y, si falta, fecha de publicación. El archivo "2026" del
  registro agrupa por fecha de actualización y trae también procesos de años anteriores, que se quedan en bronce.
- **Datos personales.** El RUC de una persona natural contiene su DNI. En plata y oro se reemplaza por un
  HMAC-SHA256 con clave local, y se quitan nombres, direcciones y contactos. También se tratan así los RUC 15 y 17
  y los códigos que no son RUC válidos. Es seudonimización, no anonimización.
- **Consorcios.** Tienen un código propio que no es un RUC; van marcados en `es_consorcio`.
- **Monto 0.** Se guarda como nulo, con `monto_informado = false`. El portal permite reservar el valor hasta adjudicar.
- **`numberOfTenderers`.** Ni el diccionario ni la política de publicación lo definen. Se llama
  `n_participantes_publicados` y no debe leerse como número de ofertas.

## Limitaciones

- Datos hasta el **4 de octubre de 2026**. Octubre está incompleto y faltan noviembre y diciembre.
- Agosto y septiembre tenían muchos procesos abiertos: no sirven para comparar tasas de desiertos con meses anteriores.
- El registro no publica un hash. El SHA-256 del [manifiesto](docs/manifiesto_datos.json) es propio: detecta cambios
  en la copia local, no prueba que el origen sea correcto.
- La limpieza de nombres dentro de textos libres no es perfecta: puede quedar el nombre de alguien que no participa
  como proveedor. No publiques las columnas de descripción sin revisarlas.
- **Bronce y `data/raw` sí contienen datos personales.** Están fuera de git y no deben compartirse.

### Agregar los meses que faltan

`02_bronce.py` también acepta los archivos del portal bajados a mano desde el navegador: deja
`AAAA-MM_seace_v3_json.zip` y `AAAA-MM_seace_v3.sha` en `data/raw` y vuelve a ejecutar desde bronce. Ese hash cubre
el JSON descomprimido, no el zip. Si un proceso está en ambas fuentes, queda la versión más reciente. Este lector
está probado con datos inventados, todavía no con un archivo real.

## Fuente y licencia de los datos

Organismo Especializado para las Contrataciones Públicas Eficientes (OECE), a través del Data Registry de Open
Contracting Partnership, licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Los datos fueron
transformados: se filtraron, se tiparon y se seudonimizaron las personas naturales. El OECE no avala este proyecto.
