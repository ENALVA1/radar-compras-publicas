-- HISTORIALES. Regla unica: solo cuentan resultados con dia_conocido ANTERIOR al dia de publicacion, y de los
-- 180 dias previos. La ventana va por el dia en que se conocio el resultado, no por el dia de publicacion: asi no
-- se mezclan resultados rapidos con lentos. Ademas la convocatoria debe ser del ultimo anio: hay procesos de 2015
-- que el portal volvio a actualizar en 2025 y parecerian resultados nuevos. Los archivos 2025 y 2026 tienen
-- completo lo conocido desde 2025-01-01.
CREATE OR REPLACE TEMP MACRO vale(dia_conocido, publicada, hoy) AS
    dia_conocido < hoy AND dia_conocido >= hoy - 180 AND publicada >= hoy - 365;

CREATE OR REPLACE TEMP TABLE nueva AS SELECT * FROM convocatoria WHERE dia >= DATE '2025-01-01';

-- Tasa general de cada dia: hacia ella se acercan las tasas con pocos casos.
CREATE OR REPLACE TABLE historial_general AS
SELECT q.dia, coalesce(avg((h.estado = 'desierta')::INT), 0.2) AS tasa_general
FROM (SELECT DISTINCT dia FROM nueva) q LEFT JOIN convocatoria h ON vale(h.dia_conocido, h.dia, q.dia) GROUP BY q.dia;

CREATE OR REPLACE TABLE historial_entidad AS
SELECT c.id, count(h.id) AS entidad_n, count(h.id) FILTER (h.estado = 'desierta') AS entidad_desiertas
FROM nueva c LEFT JOIN convocatoria h ON h.id_entidad = c.id_entidad AND vale(h.dia_conocido, h.dia, c.dia) GROUP BY c.id;

-- Mismo rubro y departamento. Los participantes son los de convocatorias YA resueltas, nunca los de la propia.
CREATE OR REPLACE TABLE historial_rubro AS
SELECT q.*, count(h.id) AS rubro_n, count(h.id) FILTER (h.estado = 'desierta') AS rubro_desiertas,
       avg(h.n_participantes) AS rubro_participantes
FROM (SELECT DISTINCT dia, rubro, departamento FROM nueva) q LEFT JOIN convocatoria h
  ON h.rubro = q.rubro AND h.departamento = q.departamento AND vale(h.dia_conocido, h.dia, q.dia)
GROUP BY ALL;

-- Misma clase de bien o servicio (8 digitos del CUBSO) en todo el pais.
CREATE OR REPLACE TABLE historial_clase AS
SELECT q.*, count(h.id) AS clase_n, count(h.id) FILTER (h.estado = 'desierta') AS clase_desiertas
FROM (SELECT DISTINCT dia, clase FROM nueva WHERE clase IS NOT NULL) q LEFT JOIN convocatoria h
  ON h.clase = q.clase AND vale(h.dia_conocido, h.dia, q.dia)
GROUP BY ALL;

CREATE OR REPLACE TABLE historial_provincia AS
SELECT q.*, count(h.id) AS provincia_n, count(h.id) FILTER (h.estado = 'desierta') AS provincia_desiertas
FROM (SELECT DISTINCT dia, departamento, provincia FROM nueva) q LEFT JOIN convocatoria h
  ON h.departamento = q.departamento AND h.provincia = q.provincia AND vale(h.dia_conocido, h.dia, q.dia)
GROUP BY ALL;

-- Ganadores distintos del rubro en la zona. Sin consorcios: su codigo cambia en cada compra y los contaria de mas.
CREATE OR REPLACE TABLE historial_ganadores AS
WITH gana AS (SELECT DISTINCT c.rubro, c.departamento, c.dia, c.dia_conocido, a.id_proveedor
              FROM convocatoria c JOIN adjudicacion a ON a.ocid = c.ocid_resultado
              WHERE c.estado = 'con proveedor' AND a.tipo_proveedor IN ('empresa', 'persona_natural'))
SELECT q.*, count(DISTINCT g.id_proveedor) AS rubro_ganadores
FROM (SELECT DISTINCT dia, rubro, departamento FROM nueva) q LEFT JOIN gana g
  ON g.rubro = q.rubro AND g.departamento = q.departamento AND vale(g.dia_conocido, g.dia, q.dia)
GROUP BY ALL;

-- Cuantas convocatorias parecidas se publicaron en los 14 dias previos: compiten por los mismos proveedores.
-- No usa resultados, y una publicacion es publica desde el primer dia.
CREATE OR REPLACE TABLE recientes AS
SELECT q.*, count(h.id) AS rubro_recientes
FROM (SELECT DISTINCT dia, rubro, departamento FROM nueva) q LEFT JOIN convocatoria h
  ON h.rubro = q.rubro AND h.departamento = q.departamento AND h.dia < q.dia AND h.dia >= q.dia - 14
GROUP BY ALL;

-- La convocatoria anterior de la misma compra. Su fecha es publica; sus participantes, solo si ya se conocia el
-- resultado.
CREATE OR REPLACE TABLE anterior AS
SELECT c.id, max(c.dia - h.dia) AS anterior_dias,
       max(h.n_participantes) FILTER (h.dia_conocido < c.dia) AS anterior_participantes
FROM nueva c JOIN convocatoria h ON h.id_entidad = c.id_entidad AND h.compra = c.compra AND h.numero = c.numero - 1
 AND h.dia < c.dia
GROUP BY c.id;

CREATE OR REPLACE VIEW variables AS
SELECT c.*, e.* EXCLUDE (id), r.rubro_n, r.rubro_desiertas, r.rubro_participantes, g.rubro_ganadores,
       coalesce(k.clase_n, 0) AS clase_n, coalesce(k.clase_desiertas, 0) AS clase_desiertas,
       p.provincia_n, p.provincia_desiertas, a.anterior_dias, a.anterior_participantes, t.rubro_recientes,
       d.tasa_general
FROM convocatoria c JOIN historial_entidad e USING (id) JOIN historial_general d USING (dia)
JOIN historial_rubro r USING (dia, rubro, departamento) JOIN historial_ganadores g USING (dia, rubro, departamento)
JOIN recientes t USING (dia, rubro, departamento) JOIN historial_provincia p USING (dia, departamento, provincia)
LEFT JOIN historial_clase k USING (dia, clase) LEFT JOIN anterior a USING (id);
