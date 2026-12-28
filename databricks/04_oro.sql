-- ORO: modelo estrella, con las mismas reglas de sql/02_oro.sql.
-- Lo ejecuta el SQL warehouse. CREATE OR REPLACE hace que repetirlo no duplique nada.
USE CATALOG workspace;

CREATE OR REPLACE TABLE radar_oro.dim_entidad AS SELECT * FROM radar_plata.entidades;

-- Un codigo por ganador. El de consorcio cambia en cada participacion: no lo identifica en el tiempo.
CREATE OR REPLACE TABLE radar_oro.dim_proveedor AS
SELECT id_proveedor, tipo_proveedor, ruc, nombre FROM radar_plata.proveedores
UNION ALL SELECT 'SIN-PROVEEDOR', 'no_publicado', NULL, 'Sin proveedor publicado';

CREATE OR REPLACE TABLE radar_oro.dim_procedimiento AS
SELECT row_number() OVER (ORDER BY procedimiento, metodo_ocds, categoria) AS id_procedimiento, *
FROM (SELECT DISTINCT procedimiento, metodo_ocds, categoria FROM radar_plata.procesos);

CREATE OR REPLACE TABLE radar_oro.dim_fecha AS
SELECT fecha, year(fecha) AS anio, month(fecha) AS mes, date_format(fecha, 'yyyy-MM') AS anio_mes, quarter(fecha) AS trimestre
FROM (SELECT explode(sequence(
        (SELECT trunc(least(min(fecha_publicacion), (SELECT min(fecha) FROM radar_plata.adjudicaciones)), 'YEAR')
         FROM radar_plata.procesos), DATE'2026-12-31', INTERVAL 1 DAY)) AS fecha);

-- Grano: un proceso. Esta cerrado cuando ningun item sigue abierto.
CREATE OR REPLACE TABLE radar_oro.fct_proceso AS
WITH i AS (
    SELECT ocid, count(*) AS n_items, count_if(estado = 'DESIERTO') AS n_items_desiertos,
           count_if(estado IS NULL OR estado_ocds = 'active' OR estado IN (
               'APELADO', 'RETROTRAIDO_POR_RESOLUCION', 'PENDIENTE_DE_REGISTRO_DE_EFECTO')) AS n_items_abiertos
    FROM radar_plata.items GROUP BY ocid
)
SELECT p.ocid, p.id_entidad, d.id_procedimiento, p.fecha_publicacion, p.mes_origen, p.monto_pen, p.monto_informado,
       p.n_participantes_publicados, i.n_items, i.n_items_desiertos, i.n_items_desiertos > 0 AS tiene_desierto,
       i.n_items_abiertos, i.n_items_abiertos = 0 AS esta_cerrado
FROM radar_plata.procesos p
-- <=> es una igualdad que tambien acepta nulos
JOIN radar_oro.dim_procedimiento d ON d.procedimiento <=> p.procedimiento
     AND d.metodo_ocds <=> p.metodo_ocds AND d.categoria <=> p.categoria
LEFT JOIN i ON i.ocid = p.ocid;

-- Grano: un item. No sumar con fct_proceso: es el mismo dinero.
CREATE OR REPLACE TABLE radar_oro.fct_item AS
SELECT i.ocid, i.id_item, f.id_entidad, f.id_procedimiento, f.fecha_publicacion, i.codigo_cubso, i.rubro_cubso,
       i.estado, i.monto_pen, coalesce(i.estado = 'DESIERTO', false) AS es_desierto
FROM radar_plata.items i JOIN radar_oro.fct_proceso f ON f.ocid = i.ocid;

-- Grano: una adjudicacion a un proveedor. Los contratos se SUMAN antes de unir para no duplicar.
-- es_vigente: todos sus items siguen contratados, consentidos o adjudicados.
CREATE OR REPLACE TABLE radar_oro.fct_adjudicacion AS
WITH detalle AS (
    SELECT ai.ocid, ai.id_adjudicacion,
           bool_and(coalesce(i.estado IN ('CONTRATADO', 'CONSENTIDO', 'ADJUDICADO'), false)) AS es_vigente
    FROM radar_plata.adjudicacion_items ai
    LEFT JOIN radar_plata.items i ON i.ocid = ai.ocid AND i.id_item = ai.id_item
    GROUP BY ai.ocid, ai.id_adjudicacion
), contrato AS (
    SELECT ocid, id_adjudicacion, count(*) AS n_contratos, sum(monto_pen) AS monto_contratado_pen
    FROM radar_plata.contratos GROUP BY ocid, id_adjudicacion
)
SELECT a.ocid, a.id_adjudicacion, coalesce(ap.id_proveedor, 'SIN-PROVEEDOR') AS id_proveedor, f.id_entidad,
       f.id_procedimiento, a.fecha AS fecha_adjudicacion, a.monto_pen AS monto_adjudicado_pen,
       coalesce(t.es_vigente, false) AS es_vigente, coalesce(k.n_contratos, 0) AS n_contratos, k.monto_contratado_pen
FROM radar_plata.adjudicaciones a
JOIN radar_oro.fct_proceso f ON f.ocid = a.ocid
LEFT JOIN radar_plata.adjudicacion_proveedor ap ON ap.ocid = a.ocid AND ap.id_adjudicacion = a.id_adjudicacion
LEFT JOIN detalle t ON t.ocid = a.ocid AND t.id_adjudicacion = a.id_adjudicacion
LEFT JOIN contrato k ON k.ocid = a.ocid AND k.id_adjudicacion = a.id_adjudicacion;
