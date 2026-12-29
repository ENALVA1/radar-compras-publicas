-- Una fila por convocatoria (entidad + nomenclatura) y los historiales que se conocian el dia de su publicacion.
-- Entradas: registro, item, documento, adjudicacion (las crea modelo/02_base.py).

-- Procedimientos en los que varios proveedores pueden competir. Se dejan fuera la contratacion directa (el
-- proveedor ya esta elegido) y los regimenes con reglas propias (convenios, internacional, especial, abreviada).
CREATE OR REPLACE TEMP MACRO compite(p) AS p IS NOT NULL AND p NOT IN
    ('Contratación Directa', 'Convenio', 'Contratación Internacional', 'Regímen Especial', 'Adjudicación Abreviada');

-- Tipo de entidad, a partir de su nombre publico.
CREATE OR REPLACE TEMP MACRO tipo_entidad(n) AS CASE
    WHEN n IS NULL THEN 'otra'
    WHEN n LIKE '%SALUD%' OR n LIKE '%HOSPITAL%' THEN 'salud'
    WHEN n LIKE '%UNIVERSIDAD%' OR n LIKE '%EDUCACI%' OR n LIKE '%UGEL%' THEN 'educación'
    WHEN n LIKE 'MUNICIPALIDAD DISTRITAL%' THEN 'municipalidad distrital'
    WHEN n LIKE 'MUNICIPALIDAD%' THEN 'municipalidad provincial'
    WHEN n LIKE 'GOBIERNO REGIONAL%' THEN 'gobierno regional'
    WHEN n LIKE 'EMPRESA%' OR regexp_matches(n, 'S\.? ?A\.?( ?C\.?)?$') THEN 'empresa pública'
    ELSE 'otra' END;

-- Estado final de cada registro. "Abierto" se define igual que en la fase 1.
CREATE OR REPLACE TEMP TABLE por_registro AS
WITH i AS (
    SELECT ocid, count(*) AS n_items, min_by(left(cubso, 2), TRY_CAST(id_item AS BIGINT)) AS rubro,
           count(*) FILTER (estado = 'DESIERTO') AS desiertos,
           count(*) FILTER (estado IN ('NULO', 'CANCELADO')) AS anulados,
           count(*) FILTER (estado IS NULL OR estado_ocds = 'active' OR estado IN
               ('APELADO', 'RETROTRAIDO_POR_RESOLUCION', 'PENDIENTE_DE_REGISTRO_DE_EFECTO')) AS abiertos
    FROM item GROUP BY ocid
), aviso AS (
    SELECT ocid, max(publicado)::TIMESTAMP::DATE AS dia FROM documento WHERE tipo = 'awardNotice' GROUP BY ocid
), ganador AS (SELECT DISTINCT ocid FROM adjudicacion)
SELECT r.ocid, r.id_entidad, r.nomenclatura, r.entidad, r.departamento, r.procedimiento, r.categoria, r.tiene_proyecto,
       r.publicado::TIMESTAMP AS publicado, left(r.fecha_version, 19)::TIMESTAMP AS version,
       r.consulta_fin::TIMESTAMP AS consulta_fin, i.n_items, i.rubro,
       CASE WHEN i.abiertos > 0 THEN 'abierta' WHEN i.desiertos > 0 THEN 'desierta'
            WHEN i.anulados = i.n_items THEN 'anulada' ELSE 'con proveedor' END AS estado,
       -- Dia en que el resultado ya era publico: el ultimo aviso de resultado. Se usa la ultima actualizacion del
       -- registro, que nunca es anterior, si no hay aviso, si su fecha es imposible (antes de publicar) o si
       -- primero se adjudico y despues quedo desierta.
       CASE WHEN aviso.dia IS NULL OR aviso.dia < left(r.publicado, 10)::DATE OR (i.desiertos > 0 AND g.ocid IS NOT NULL)
            THEN left(r.fecha_version, 10)::DATE ELSE aviso.dia END AS dia_conocido
FROM registro r JOIN i USING (ocid) LEFT JOIN aviso USING (ocid) LEFT JOIN ganador g USING (ocid)
WHERE r.nomenclatura IS NOT NULL AND r.publicado IS NOT NULL AND compite(r.procedimiento);

-- Una convocatoria puede tener varios registros (se anula o se retrotrae y se vuelve a publicar).
--   Lo que se sabe al publicar sale del PRIMER registro; el resultado, del ultimo registro resuelto.
CREATE OR REPLACE TABLE convocatoria AS
WITH resultado AS (
    SELECT * FROM por_registro
    QUALIFY row_number() OVER (PARTITION BY id_entidad, nomenclatura
        ORDER BY CASE WHEN estado IN ('desierta', 'con proveedor') THEN 0 WHEN estado = 'abierta' THEN 1 ELSE 2 END,
                 version DESC, ocid DESC) = 1
), primero AS (
    SELECT *, count(*) OVER (PARTITION BY id_entidad, nomenclatura) AS n_registros FROM por_registro
    QUALIFY row_number() OVER (PARTITION BY id_entidad, nomenclatura ORDER BY publicado, ocid) = 1
)
SELECT p.ocid AS id, r.ocid AS ocid_resultado, p.id_entidad, tipo_entidad(upper(p.entidad)) AS tipo_entidad, p.nomenclatura, p.publicado::DATE AS dia,
       p.procedimiento, p.categoria, coalesce(p.departamento, 'SIN DATO') AS departamento,
       coalesce(p.rubro, 'sin código') AS rubro, p.n_items, p.tiene_proyecto,
       coalesce(TRY_CAST(regexp_extract(p.nomenclatura, '-(\d+)$', 1) AS INTEGER), 1) AS numero,
       date_diff('day', p.publicado, p.consulta_fin) AS dias_consulta, p.n_registros, r.estado,
       CASE WHEN r.estado IN ('desierta', 'con proveedor') THEN r.dia_conocido END AS dia_conocido
FROM primero p JOIN resultado r USING (id_entidad, nomenclatura);
