-- HISTORIALES. Regla unica: solo cuentan resultados con dia_conocido ANTERIOR al dia de publicacion, y de los
-- 180 dias previos. La ventana va por el dia en que se conocio el resultado, no por el dia de publicacion: asi no
-- se mezclan resultados rapidos con lentos. Ademas la convocatoria debe ser del ultimo anio: hay procesos de 2015
-- que el portal volvio a actualizar en 2025 y parecerian resultados nuevos. Los archivos 2025 y 2026 tienen completo lo conocido desde 2025-01-01.
CREATE OR REPLACE TABLE historial_entidad AS
SELECT c.id, count(h.id) AS entidad_n, count(h.id) FILTER (h.estado = 'desierta') AS entidad_desiertas
FROM convocatoria c LEFT JOIN convocatoria h
  ON h.id_entidad = c.id_entidad AND h.dia_conocido < c.dia AND h.dia_conocido >= c.dia - 180 AND h.dia >= c.dia - 365
WHERE c.dia >= DATE '2025-01-01' GROUP BY c.id;

CREATE OR REPLACE TABLE historial_rubro AS
WITH consulta AS (SELECT DISTINCT dia, rubro, departamento FROM convocatoria WHERE dia >= DATE '2025-01-01')
SELECT q.*, count(h.id) AS rubro_n, count(h.id) FILTER (h.estado = 'desierta') AS rubro_desiertas
FROM consulta q LEFT JOIN convocatoria h
  ON h.rubro = q.rubro AND h.departamento = q.departamento AND h.dia_conocido < q.dia AND h.dia_conocido >= q.dia - 180
 AND h.dia >= q.dia - 365
GROUP BY ALL;

-- Ganadores distintos del rubro en la zona. Sin consorcios: su codigo cambia en cada compra y los contaria de mas.
CREATE OR REPLACE TABLE historial_ganadores AS
WITH consulta AS (SELECT DISTINCT dia, rubro, departamento FROM convocatoria WHERE dia >= DATE '2025-01-01'),
gana AS (SELECT DISTINCT c.rubro, c.departamento, c.dia, c.dia_conocido, a.id_proveedor
         FROM convocatoria c JOIN adjudicacion a ON a.ocid = c.ocid_resultado
         WHERE c.estado = 'con proveedor' AND a.tipo_proveedor IN ('empresa', 'persona_natural'))
SELECT q.*, count(DISTINCT g.id_proveedor) AS rubro_ganadores
FROM consulta q LEFT JOIN gana g
  ON g.rubro = q.rubro AND g.departamento = q.departamento AND g.dia_conocido < q.dia AND g.dia_conocido >= q.dia - 180
 AND g.dia >= q.dia - 365
GROUP BY ALL;

CREATE OR REPLACE VIEW variables AS
SELECT c.*, e.* EXCLUDE (id), r.rubro_n, r.rubro_desiertas, g.rubro_ganadores
FROM convocatoria c JOIN historial_entidad e USING (id)
JOIN historial_rubro r USING (dia, rubro, departamento) JOIN historial_ganadores g USING (dia, rubro, departamento);
