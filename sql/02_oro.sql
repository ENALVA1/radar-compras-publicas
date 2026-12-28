-- CAPA ORO: modelo estrella. El GRANO dice que representa UNA fila.
CREATE SCHEMA oro;

-- Grano: un dia del calendario.
CREATE TABLE oro.dim_fecha AS
SELECT f::DATE AS fecha, year(f) AS anio, month(f) AS mes, strftime(f, '%Y-%m') AS anio_mes,
       quarter(f) AS trimestre, isodow(f) AS dia_semana
FROM range(
    (SELECT date_trunc('year', least(min(p.fecha_publicacion)::DATE,
            (SELECT min(fecha) FROM plata.adjudicaciones))) FROM plata.procesos p),
    TIMESTAMP '2027-01-01', INTERVAL 1 DAY) t(f);

-- Grano: una entidad compradora.
CREATE TABLE oro.dim_entidad AS SELECT * FROM plata.entidades;

-- Grano: un CODIGO de ganador (empresa, consorcio, persona seudonimizada u otro). Sin RUC de personas.
-- OJO con los consorcios: el SEACE les da un codigo nuevo en cada participacion, asi que el
-- codigo NO identifica a un mismo consorcio a lo largo del tiempo. Con estos datos no se sabe
-- cuantas veces gana un consorcio ni quienes lo integran. Contar "ganadores distintos" solo es
-- valido para empresas y personas, y no es comparable con el conteo de consorcios.
CREATE TABLE oro.dim_proveedor AS
SELECT * FROM plata.proveedores
UNION ALL SELECT 'SIN-PROVEEDOR', 'no_publicado', false, NULL, 'Sin proveedor publicado';
COMMENT ON TABLE oro.dim_proveedor IS
    'Un codigo de ganador por fila. El codigo de consorcio cambia en cada participacion: no identifica a un mismo consorcio.';

-- Grano: una combinacion de procedimiento, metodo OCDS y categoria.
CREATE TABLE oro.dim_procedimiento AS
SELECT row_number() OVER (ORDER BY procedimiento, metodo_ocds, categoria)::INTEGER AS id_procedimiento, *
FROM (SELECT DISTINCT procedimiento, metodo_ocds, categoria FROM plata.procesos);

-- Grano: un proceso de contratacion.
-- esta_cerrado: ningun item sigue abierto. Abierto = convocado o suspendido (active en
-- OCDS), en apelacion, devuelto a una etapa anterior, a la espera de que se registre un
-- efecto, o sin estado. La tasa de desiertos solo tiene sentido sobre procesos cerrados.
CREATE TABLE oro.fct_proceso AS
SELECT p.ocid, p.id_entidad, d.id_procedimiento,
       p.fecha_publicacion::DATE AS fecha_publicacion, p.mes_origen,
       p.monto_pen, p.monto_informado, p.n_participantes_publicados,
       i.n_items, i.n_items_desiertos, i.n_items_desiertos > 0 AS tiene_desierto,
       i.n_items_abiertos, i.n_items_abiertos = 0 AS esta_cerrado
FROM plata.procesos p
JOIN oro.dim_procedimiento d
  ON d.procedimiento IS NOT DISTINCT FROM p.procedimiento
 AND d.metodo_ocds IS NOT DISTINCT FROM p.metodo_ocds
 AND d.categoria IS NOT DISTINCT FROM p.categoria
LEFT JOIN (SELECT ocid, count(*) AS n_items,
                  count(*) FILTER (estado = 'DESIERTO') AS n_items_desiertos,
                  count(*) FILTER (estado IS NULL OR estado_ocds = 'active' OR estado IN (
                      'APELADO', 'RETROTRAIDO_POR_RESOLUCION', 'PENDIENTE_DE_REGISTRO_DE_EFECTO')) AS n_items_abiertos
           FROM plata.items GROUP BY ocid) i USING (ocid);

-- Grano: un item dentro de un proceso. No sumar con fct_proceso: es el mismo dinero.
CREATE TABLE oro.fct_item AS
SELECT i.ocid, i.id_item, f.id_entidad, f.id_procedimiento, f.fecha_publicacion,
       i.codigo_cubso, i.rubro_cubso, i.estado, i.monto_pen,
       coalesce(i.estado = 'DESIERTO', false) AS es_desierto
FROM plata.items i JOIN oro.fct_proceso f USING (ocid);

-- Grano: una adjudicacion a un proveedor. Los contratos se SUMAN antes de unir
-- para que una adjudicacion con varios contratos no se duplique.
-- Para sumar dinero usa es_vigente = true: el portal conserva adjudicaciones de
-- items que despues se anularon, se declararon desiertos o siguen en disputa.
CREATE TABLE oro.fct_adjudicacion AS
WITH repetido AS (   -- items que figuran en mas de una adjudicacion del mismo proceso
    SELECT ocid, id_item FROM plata.adjudicacion_items GROUP BY ALL HAVING count(*) > 1
), detalle AS (
    SELECT ai.ocid, ai.id_adjudicacion,
           bool_and(coalesce(i.estado IN ('CONTRATADO', 'CONSENTIDO', 'ADJUDICADO'), false)) AS es_vigente,
           bool_or(r.id_item IS NOT NULL) AS tiene_item_repetido
    FROM plata.adjudicacion_items ai
    LEFT JOIN plata.items i USING (ocid, id_item)
    LEFT JOIN repetido r USING (ocid, id_item)
    GROUP BY ALL
)
SELECT a.ocid, a.id_adjudicacion, coalesce(ap.id_proveedor, 'SIN-PROVEEDOR') AS id_proveedor,
       f.id_entidad, f.id_procedimiento, a.fecha AS fecha_adjudicacion,
       a.monto_pen AS monto_adjudicado_pen,
       coalesce(t.es_vigente, false) AS es_vigente,
       coalesce(t.tiene_item_repetido, false) AS tiene_item_repetido,
       coalesce(k.n_contratos, 0) AS n_contratos, k.monto_contratado_pen
FROM plata.adjudicaciones a
JOIN oro.fct_proceso f USING (ocid)
LEFT JOIN plata.adjudicacion_proveedor ap USING (ocid, id_adjudicacion)
LEFT JOIN detalle t USING (ocid, id_adjudicacion)
LEFT JOIN (SELECT ocid, id_adjudicacion, count(*) AS n_contratos, sum(monto_pen) AS monto_contratado_pen
           FROM plata.contratos GROUP BY ALL) k USING (ocid, id_adjudicacion);
