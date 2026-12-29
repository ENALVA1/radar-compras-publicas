-- Las tres tablas que puede consultar el asistente. No tienen nombres, RUC, codigos de proceso ni descripciones.
-- `entidad` es un numero al azar: sirve para contar entidades distintas, no para saber cual es.
CREATE TEMP TABLE numero_entidad AS
SELECT id_entidad, row_number() OVER (ORDER BY azar, id_entidad) AS entidad
FROM (SELECT id_entidad, random() AS azar FROM radar.oro.dim_entidad);

CREATE TEMP VIEW tipo AS
SELECT id_procedimiento, coalesce(procedimiento, 'Sin dato') AS procedimiento,
       CASE categoria WHEN 'goods' THEN 'bienes' WHEN 'services' THEN 'servicios' WHEN 'works' THEN 'obras' END AS tipo_compra
FROM radar.oro.dim_procedimiento;

-- El numero de convocatoria es el final de la nomenclatura: LP-ABR-1-2026-ENTIDAD-2 es la segunda.
-- Una convocatoria anulada puede tener varios registros. Se marca uno, con la misma regla de src/09_reconvocatorias.py.
CREATE TEMP TABLE convocatoria AS
SELECT ocid, numero, numero IS NOT NULL AND row_number() OVER (
           PARTITION BY id_entidad, nomenclatura ORDER BY esta_cerrado DESC, fecha_actualizacion DESC, ocid DESC) = 1 AS unico
FROM (SELECT f.ocid, f.id_entidad, f.esta_cerrado, p.nomenclatura, p.fecha_actualizacion,
             TRY_CAST(regexp_extract(p.nomenclatura, '-(\d+)$', 1) AS INTEGER) AS numero
      FROM radar.oro.fct_proceso f JOIN radar.plata.procesos p USING (ocid));

CREATE TABLE procesos AS
SELECT p.mes_origen AS mes, p.fecha_publicacion, t.tipo_compra, t.procedimiento, e.departamento, e.provincia, n.entidad,
       p.monto_pen AS monto_convocado_soles, p.monto_informado AS monto_publicado,
       p.n_participantes_publicados AS participantes,
       p.n_items AS items, p.n_items_desiertos AS items_desiertos,
       p.esta_cerrado AS cerrado, p.tiene_desierto AS desierto, c.numero AS numero_convocatoria, c.unico AS registro_unico
FROM radar.oro.fct_proceso p JOIN tipo t USING (id_procedimiento) JOIN convocatoria c USING (ocid)
JOIN radar.oro.dim_entidad e USING (id_entidad) JOIN numero_entidad n USING (id_entidad)
ORDER BY ALL;

CREATE TABLE items AS
SELECT p.mes_origen AS mes, i.fecha_publicacion, t.tipo_compra, t.procedimiento, e.departamento, e.provincia, n.entidad,
       CASE WHEN i.codigo_cubso IS NULL THEN 'Sin código de catálogo' ELSE coalesce(g.grupo, 'Otros grupos') END AS grupo,
       i.rubro_cubso AS rubro, i.estado, i.monto_pen AS monto_convocado_soles,
       p.esta_cerrado AS cerrado, i.es_desierto AS desierto  -- cerrado: su compra ya termino, como en el tablero
FROM radar.oro.fct_item i JOIN radar.oro.fct_proceso p USING (ocid) JOIN tipo t ON t.id_procedimiento = i.id_procedimiento
LEFT JOIN grupos g ON g.codigo = left(i.codigo_cubso, 2)
JOIN radar.oro.dim_entidad e ON e.id_entidad = i.id_entidad JOIN numero_entidad n ON n.id_entidad = i.id_entidad
ORDER BY ALL;

CREATE TABLE adjudicaciones AS
SELECT a.fecha_adjudicacion, t.tipo_compra, t.procedimiento, e.departamento, e.provincia, n.entidad,
       v.tipo_proveedor, a.monto_adjudicado_pen AS monto_adjudicado_soles, a.es_vigente AS vigente
FROM radar.oro.fct_adjudicacion a JOIN tipo t USING (id_procedimiento)
JOIN radar.oro.dim_entidad e USING (id_entidad) JOIN numero_entidad n USING (id_entidad)
LEFT JOIN radar.oro.dim_proveedor v USING (id_proveedor)
ORDER BY ALL;
