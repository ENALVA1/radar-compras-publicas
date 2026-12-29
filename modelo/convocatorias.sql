-- Una fila por convocatoria (entidad + nomenclatura) y los historiales que se conocian el dia de su publicacion.
-- Entradas: registro, item, documento, adjudicacion (las crea modelo/02_base.py).

-- Procedimientos en los que varios proveedores pueden competir. Se dejan fuera la contratacion directa (el
-- proveedor ya esta elegido) y los regimenes con reglas propias (convenios, internacional, especial, abreviada).
CREATE OR REPLACE TEMP MACRO compite(p) AS p IS NOT NULL AND p NOT IN
    ('Contratación Directa', 'Convenio', 'Contratación Internacional', 'Regímen Especial', 'Adjudicación Abreviada');

-- Tipo de entidad, a partir de su nombre publico en mayusculas. El orden importa: gana la primera que se cumple.
CREATE OR REPLACE TEMP MACRO tipo_entidad(n) AS CASE
    WHEN n IS NULL THEN 'otra'
    WHEN n LIKE '%SALUD%' OR n LIKE '%HOSPITAL%' THEN 'salud'
    WHEN n LIKE '%UNIVERSIDAD%' OR n LIKE '%EDUCACI%' OR n LIKE '%UGEL%' THEN 'educación'
    WHEN n LIKE 'MUNICIPALIDAD DISTRITAL%' OR n LIKE 'GOBIERNO LOCAL DISTRITAL%' THEN 'municipalidad distrital'
    WHEN n LIKE 'MUNICIPALIDAD%' THEN 'municipalidad provincial'
    WHEN regexp_matches(n, '^GOB(IERNO|\.)? *REG(IONAL|\.)') THEN 'gobierno regional'
    -- S.A., S.A.A. o S.A.C. como palabra suelta: "MINISTERIO DE DEFENSA" termina en SA y no es una empresa
    WHEN n LIKE 'EMPRESA%' OR n LIKE 'SERVICIO DE AGUA POTABLE%'
         OR regexp_matches(n, '(^|[^A-Z])S\.? ?A\.?( ?[AC]\.?)?([^A-Z]|$)') THEN 'empresa pública'
    WHEN regexp_matches(n, '^(EJERCITO|MARINA DE GUERRA|FUERZA AEREA|MINISTERIO DE DEFENSA|COMANDO CONJUNTO)')
         OR regexp_matches(n, 'POLICIA|(^|[^A-Z])PNP([^A-Z]|$)') THEN 'defensa y policía'
    ELSE 'otra' END;

-- Estado final de cada registro. "Abierto" se define igual que en la fase 1.
CREATE OR REPLACE TEMP TABLE por_registro AS
WITH i AS (
    SELECT ocid, count(*) AS n_items, min_by(left(cubso, 2), TRY_CAST(id_item AS BIGINT)) AS rubro,
           min_by(left(cubso, 8), TRY_CAST(id_item AS BIGINT)) AS clase,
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
       r.consulta_fin::TIMESTAMP AS consulta_fin, r.provincia, r.n_participantes, i.n_items, i.rubro, i.clase,
       CASE WHEN i.abiertos > 0 THEN 'abierta' WHEN i.desiertos > 0 THEN 'desierta'
            WHEN i.anulados = i.n_items THEN 'anulada' ELSE 'con proveedor' END AS estado,
       -- Dia en que el resultado ya era publico: el ultimo aviso de resultado. Se usa la ultima actualizacion del
       -- registro, que nunca es anterior, si no hay aviso, si su fecha es imposible (antes de publicar) o si
       -- primero se adjudico y despues quedo desierta.
       aviso.dia IS NULL OR aviso.dia < left(r.publicado, 10)::DATE OR (i.desiertos > 0 AND g.ocid IS NOT NULL)
           AS usa_version,
       left(r.fecha_version, 10)::DATE AS dia_version,
       CASE WHEN usa_version THEN dia_version ELSE aviso.dia END AS dia_conocido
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
SELECT p.ocid AS id, r.ocid AS ocid_resultado, p.id_entidad, tipo_entidad(upper(p.entidad)) AS tipo_entidad,
       p.nomenclatura, p.publicado::DATE AS dia,
       p.procedimiento, p.categoria, coalesce(p.departamento, 'SIN DATO') AS departamento,
       coalesce(p.rubro, 'sin código') AS rubro, p.n_items, p.tiene_proyecto,
       coalesce(TRY_CAST(regexp_extract(p.nomenclatura, '-(\d+)$', 1) AS INTEGER), 1) AS numero,
       regexp_replace(p.nomenclatura, '-\d+$', '') AS compra,  -- la misma compra, sin el numero de convocatoria
       coalesce(p.provincia, 'SIN DATO') AS provincia, p.clase,
       date_diff('day', p.publicado, p.consulta_fin) AS dias_consulta, p.n_registros,
       -- Desde aqui, todo se sabe DESPUES: solo sirve como etiqueta o como historial de otras convocatorias
       r.estado, r.n_participantes, r.usa_version, r.dia_version,
       CASE WHEN r.estado IN ('desierta', 'con proveedor') THEN r.dia_conocido END AS dia_conocido
FROM primero p JOIN resultado r USING (id_entidad, nomenclatura);
