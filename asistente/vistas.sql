-- Las tres tablas que puede consultar el asistente. No tienen nombres, RUC, codigos de proceso ni descripciones.
-- `entidad` es un numero al azar: sirve para contar entidades distintas, no para saber cual es.
CREATE TEMP TABLE numero_entidad AS
SELECT id_entidad, row_number() OVER (ORDER BY azar, id_entidad) AS entidad
FROM (SELECT id_entidad, random() AS azar FROM radar.oro.dim_entidad);

CREATE TEMP VIEW tipo AS
SELECT id_procedimiento, coalesce(procedimiento, 'Sin dato') AS procedimiento,
       CASE categoria WHEN 'goods' THEN 'bienes' WHEN 'services' THEN 'servicios' WHEN 'works' THEN 'obras' END AS tipo_compra
FROM radar.oro.dim_procedimiento;

CREATE TABLE procesos AS
SELECT p.fecha_publicacion, t.tipo_compra, t.procedimiento, e.departamento, e.provincia, n.entidad,
       p.monto_pen AS monto_convocado_soles, p.n_participantes_publicados AS participantes,
       p.n_items AS items, p.n_items_desiertos AS items_desiertos,
       p.esta_cerrado AS cerrado, p.tiene_desierto AS desierto
FROM radar.oro.fct_proceso p JOIN tipo t USING (id_procedimiento)
JOIN radar.oro.dim_entidad e USING (id_entidad) JOIN numero_entidad n USING (id_entidad)
ORDER BY ALL;

CREATE TABLE items AS
SELECT i.fecha_publicacion, t.tipo_compra, t.procedimiento, e.departamento, e.provincia, n.entidad,
       i.rubro_cubso AS rubro, i.estado, i.monto_pen AS monto_convocado_soles,
       -- Misma regla que esta_cerrado en sql/02_oro.sql, aplicada a un solo item
       coalesce(i.estado NOT IN ('CONVOCADO', 'CONVOCADO_POR_REINICIO', 'SUSPENDIDO', 'APELADO', 'RETROTRAIDO_POR_RESOLUCION',
                                 'PENDIENTE_DE_REGISTRO_DE_EFECTO'), false) AS cerrado,
       i.es_desierto AS desierto
FROM radar.oro.fct_item i JOIN tipo t USING (id_procedimiento)
JOIN radar.oro.dim_entidad e USING (id_entidad) JOIN numero_entidad n USING (id_entidad)
ORDER BY ALL;

CREATE TABLE adjudicaciones AS
SELECT a.fecha_adjudicacion, t.tipo_compra, t.procedimiento, e.departamento, e.provincia, n.entidad,
       v.tipo_proveedor, a.monto_adjudicado_pen AS monto_adjudicado_soles, a.es_vigente AS vigente
FROM radar.oro.fct_adjudicacion a JOIN tipo t USING (id_procedimiento)
JOIN radar.oro.dim_entidad e USING (id_entidad) JOIN numero_entidad n USING (id_entidad)
LEFT JOIN radar.oro.dim_proveedor v USING (id_proveedor)
ORDER BY ALL;
