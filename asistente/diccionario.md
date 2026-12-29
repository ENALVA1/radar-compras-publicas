# Tablas de compras públicas del Perú, 2026

Compras publicadas del 5 de enero al 2 de octubre de 2026, según una copia del 4 de octubre. Montos en soles. No hay otros años.

**procesos**: una fila por compra convocada.
**items**: una fila por ítem. Una compra puede tener varios.
**adjudicaciones**: una fila por adjudicación a un ganador.

| Columna | Está en | Significado |
|---|---|---|
| mes | procesos, items | Mes de la compra, como texto: '2026-03'. Es el que usa el tablero |
| fecha_publicacion | procesos, items | Día en que se publicó. Solo para preguntas por día |
| fecha_adjudicacion | adjudicaciones | Día en que se adjudicó |
| tipo_compra | todas | 'bienes', 'servicios' u 'obras' |
| procedimiento | todas | Por ejemplo 'Licitación Pública Abreviada' o 'Subasta Inversa Electrónica' |
| departamento, provincia | todas | De la entidad que compra, en mayúsculas y sin tildes: 'ANCASH' |
| entidad | todas | Número al azar. Solo para contar entidades distintas |
| cerrado | procesos, items | La compra ya terminó: ninguno de sus ítems sigue en trámite |
| desierto | procesos, items | En procesos: al menos un ítem quedó sin proveedor. En items: ese ítem |
| numero_convocatoria | procesos | 1 es el primer intento; 2 o más, se volvió a convocar |
| registro_unico | procesos | Una convocatoria puede tener varios registros; true marca uno solo |
| items, items_desiertos | procesos | Cantidad de ítems de la compra y cuántos quedaron desiertos |
| participantes | procesos | Participantes publicados. No son ofertas ni compras: para contar compras se usa `count(*)` |
| grupo | items | Categoría amplia, por ejemplo 'Combustibles y lubricantes', 'Medicamentos' o 'Alimentos' |
| rubro | items | Nombre detallado del catálogo, en mayúsculas. Falta en algunos |
| estado | items | Estado publicado: 'CONTRATADO', 'DESIERTO', 'NULO', etc. |
| monto_convocado_soles | procesos, items | Suele faltar mientras la compra está abierta |
| monto_publicado | procesos | false si la fuente publicó monto cero |
| tipo_proveedor | adjudicaciones | 'empresa', 'consorcio', 'persona_natural', 'otro' o 'no_publicado' |
| monto_adjudicado_soles | adjudicaciones | Dinero adjudicado |
| vigente | adjudicaciones | false si después se anuló, quedó desierta o está en disputa |

Valores de texto:

- `procedimiento`: 'Licitación Pública', 'Licitación Pública Abreviada', 'Concurso Público de Servicios', 'Concurso Público Abreviado',
  'Concurso Público para Consultoría', 'Subasta Inversa Electrónica', 'Comparación de Precios', 'Contratación Directa', 'Convenio',
  'Contratación Internacional', 'Regímen Especial' (escrito así) y otros menos usados.
- `estado`: 'CONTRATADO', 'CONSENTIDO', 'ADJUDICADO', 'DESIERTO', 'NULO' (anulado), 'CANCELADO', 'CONVOCADO', 'APELADO', 'SUSPENDIDO',
  'RETROTRAIDO_POR_RESOLUCION' y otros.
- `grupo`: 'Obras y mantenimiento de infraestructura', 'Ingeniería y supervisión de obras', 'Combustibles y lubricantes',
  'Materiales de construcción', 'Alquiler de locales y gestión', 'Alimentos', 'Equipos e insumos médicos', 'Medicamentos', 'Laboratorio',
  'Transporte y alquiler de vehículos', 'Servicios ambientales', 'Impresión, publicidad y difusión', 'Servicios de salud',
  'Servicios de alimentación', 'Seguridad y vigilancia', 'Internet, agua y otros servicios públicos', 'Productos agropecuarios',
  'Vehículos y repuestos', 'Seguros y servicios financieros', 'Limpieza y residuos', 'Ropa y uniformes', 'Químicos y gases',
  'Servicios agropecuarios', 'Informática y comunicaciones', 'Tuberías, filtros y climatización', 'Otros grupos' y
  'Sin código de catálogo'.

Reglas:

1. La tasa de desiertos se calcula solo con `cerrado`: `SELECT 100.0 * avg(desierto::int) AS tasa, count(*) AS casos
   FROM procesos WHERE cerrado`. La columna `casos` es obligatoria.
2. El dinero adjudicado se suma solo con `vigente`.
3. No se suman montos de procesos y de items: es el mismo dinero.
4. Para contar por mes se usa `mes`, no `fecha_publicacion`.
5. Para contar compras se usa `count(*)`, sin filtrar por `registro_unico`. Ese filtro solo se agrega al comparar por
   `numero_convocatoria`.
6. Cada consulta usa una sola tabla. No se unen: no hay una clave común.
7. `adjudicaciones` no tiene `mes`. Se usa `month(fecha_adjudicacion) = 3 AND year(fecha_adjudicacion) = 2026`.
8. Octubre tiene solo dos días y los meses recientes tienen muchas compras abiertas: no se comparan con los primeros.
