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
| participantes | procesos | Participantes publicados. No son ofertas |
| grupo | items | Categoría amplia, por ejemplo 'Combustibles y lubricantes', 'Medicamentos' o 'Alimentos' |
| rubro | items | Nombre detallado del catálogo, en mayúsculas. Falta en algunos |
| estado | items | Estado publicado: 'CONTRATADO', 'DESIERTO', 'NULO', etc. |
| monto_convocado_soles | procesos, items | Suele faltar mientras la compra está abierta |
| monto_publicado | procesos | false si la fuente publicó monto cero |
| tipo_proveedor | adjudicaciones | 'empresa', 'consorcio', 'persona_natural', 'otro' o 'no_publicado' |
| monto_adjudicado_soles | adjudicaciones | Dinero adjudicado |
| vigente | adjudicaciones | false si después se anuló, quedó desierta o está en disputa |

Reglas:

1. La tasa de desiertos se calcula solo con `cerrado`: `SELECT 100.0 * avg(desierto::int) AS tasa, count(*) AS casos
   FROM procesos WHERE cerrado`. La columna `casos` es obligatoria.
2. El dinero adjudicado se suma solo con `vigente`.
3. No se suman montos de procesos y de items: es el mismo dinero.
4. Para contar por mes se usa `mes`, no `fecha_publicacion`.
5. Para comparar convocatorias por número se agrega `registro_unico`.
6. Octubre tiene solo dos días y los meses recientes tienen muchas compras abiertas: no se comparan con los primeros.
