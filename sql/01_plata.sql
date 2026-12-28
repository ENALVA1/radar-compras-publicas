-- CAPA PLATA: tablas limpias, con tipos, claves y sin datos de personas naturales.
-- Entradas (temporales, creadas por src/03_plata_oro.py, no se guardan en la base):
--   crudo(ocid, mes_origen, regla_mes, fuente, archivo_origen, d)  una fila por proceso
--   mapa_id(id_original, id_proveedor, tipo_proveedor, ruc)        seudonimos HMAC
--   persona_nombre(ocid, palabras)   nombres de personas naturales, para limpiar textos
CREATE SCHEMA plata;

-- ---------------------------------------------------------------- entidades
CREATE TABLE plata.entidades (
    id_entidad VARCHAR PRIMARY KEY, ruc VARCHAR, nombre VARCHAR NOT NULL,
    departamento VARCHAR, provincia VARCHAR, distrito VARCHAR
);
INSERT INTO plata.entidades
WITH p AS (
    SELECT ocid, d->>'date' AS actualizado, unnest(json_extract(d, '$.parties[*]')) AS e FROM crudo
)
SELECT e->>'id',
       e->>'$.additionalIdentifiers[0].id',
       trim(e->>'name'),
       -- OCDS llama department/region/locality a departamento/provincia/distrito
       nullif(trim(e->>'$.address.department'), ''),
       nullif(trim(e->>'$.address.region'), ''),
       nullif(trim(e->>'$.address.locality'), '')
FROM p
WHERE list_contains(json_extract_string(e, '$.roles[*]'), 'buyer')
QUALIFY row_number() OVER (PARTITION BY e->>'id' ORDER BY actualizado DESC, ocid) = 1;

-- ---------------------------------------------------------------- procesos
CREATE TABLE plata.procesos (
    ocid VARCHAR PRIMARY KEY,
    id_entidad VARCHAR NOT NULL,
    mes_origen VARCHAR NOT NULL, regla_mes VARCHAR NOT NULL, fuente VARCHAR NOT NULL,
    nomenclatura VARCHAR, descripcion VARCHAR,
    procedimiento VARCHAR, metodo_ocds VARCHAR, categoria VARCHAR,
    fecha_publicacion TIMESTAMP NOT NULL, fecha_convocatoria DATE, fecha_fin_convocatoria DATE,
    moneda VARCHAR,
    monto DOUBLE,                 -- NULL cuando el portal publica 0
    monto_pen DOUBLE,             -- NULL si no hay monto o no hay tipo de cambio
    monto_informado BOOLEAN NOT NULL,
    -- Ni el diccionario ni la politica del OECE definen numberOfTenderers.
    -- Se llama "publicados" para no afirmar que son ofertas presentadas.
    n_participantes_publicados INTEGER,
    fecha_actualizacion TIMESTAMP
);
INSERT INTO plata.procesos
SELECT c.ocid,
       d->>'$.buyer.id',
       mes_origen, regla_mes, fuente,
       limpiar(c.ocid, d->>'$.tender.title', n.nombres),
       limpiar(c.ocid, d->>'$.tender.description', n.nombres),
       d->>'$.tender.procurementMethodDetails',
       d->>'$.tender.procurementMethod',
       d->>'$.tender.mainProcurementCategory',
       hora_lima(d->>'$.tender.datePublished'),
       hora_lima(d->>'$.tender.tenderPeriod.startDate')::DATE,
       hora_lima(d->>'$.tender.tenderPeriod.endDate')::DATE,
       d->>'$.tender.value.currency',
       nullif((d->>'$.tender.value.amount')::DOUBLE, 0),
       -- 320 procesos en soles traen amount_PEN = 0: si ya esta en soles se usa amount
       CASE WHEN d->>'$.tender.value.currency' = 'PEN'
            THEN nullif((d->>'$.tender.value.amount')::DOUBLE, 0)
            ELSE nullif((d->>'$.tender.value.amount_PEN')::DOUBLE, 0) END,
       coalesce((d->>'$.tender.value.amount')::DOUBLE, 0) > 0,
       (d->>'$.tender.numberOfTenderers')::INTEGER,
       hora_lima(d->>'date')
FROM crudo c LEFT JOIN nombres_proceso n USING (ocid);

-- ---------------------------------------------------------------- items
CREATE TABLE plata.items (
    ocid VARCHAR NOT NULL, id_item VARCHAR NOT NULL, posicion VARCHAR,
    descripcion VARCHAR, codigo_cubso VARCHAR, rubro_cubso VARCHAR,
    cantidad DOUBLE, unidad VARCHAR, moneda VARCHAR,
    monto DOUBLE, monto_pen DOUBLE,
    estado VARCHAR, estado_ocds VARCHAR,
    PRIMARY KEY (ocid, id_item)
);
INSERT INTO plata.items
WITH i AS (
    SELECT c.ocid, n.nombres, unnest(json_extract(d, '$.tender.items[*]')) AS i,
           -- tipo de cambio implicito que publica el propio proceso
           nullif((d->>'$.tender.value.amount_PEN')::DOUBLE, 0)
             / nullif((d->>'$.tender.value.amount')::DOUBLE, 0) AS tc,
           d->>'$.tender.value.currency' AS moneda_proceso
    FROM crudo c LEFT JOIN nombres_proceso n USING (ocid)
)
SELECT ocid, i->>'id', i->>'position',
       limpiar(ocid, i->>'description', nombres),
       i->>'$.classification.id', i->>'$.classification.description',
       (i->>'quantity')::DOUBLE, i->>'$.unit.name', i->>'$.totalValue.currency',
       nullif((i->>'$.totalValue.amount')::DOUBLE, 0),
       CASE WHEN i->>'$.totalValue.currency' = 'PEN' THEN nullif((i->>'$.totalValue.amount')::DOUBLE, 0)
            WHEN i->>'$.totalValue.currency' = moneda_proceso
            THEN nullif((i->>'$.totalValue.amount')::DOUBLE, 0) * tc END,
       i->>'statusDetails', i->>'status'
FROM i;

-- ---------------------------------------------------------------- adjudicaciones
-- El id original es "<numero>-<RUC del ganador>": se reemplaza el RUC por el seudonimo.
CREATE TABLE plata.adjudicaciones (
    ocid VARCHAR NOT NULL, id_adjudicacion VARCHAR NOT NULL,
    fecha DATE, moneda VARCHAR, monto DOUBLE, monto_pen DOUBLE, n_items INTEGER,
    PRIMARY KEY (ocid, id_adjudicacion)
);
INSERT INTO plata.adjudicaciones
SELECT ocid, id_seguro(a->>'id'), hora_lima(a->>'date')::DATE, a->>'$.value.currency',
       nullif((a->>'$.value.amount')::DOUBLE, 0),
       a_soles((a->>'$.value.amount')::DOUBLE, a->>'$.value.currency', a->'$.value.exchangeRates'),
       coalesce(json_array_length(a, '$.items'), 0)
FROM (SELECT ocid, unnest(json_extract(d, '$.awards[*]')) AS a FROM crudo);

CREATE TABLE plata.adjudicacion_items (
    ocid VARCHAR NOT NULL, id_adjudicacion VARCHAR NOT NULL, id_item VARCHAR NOT NULL,
    moneda VARCHAR, monto DOUBLE,
    PRIMARY KEY (ocid, id_adjudicacion, id_item)
);
INSERT INTO plata.adjudicacion_items
SELECT ocid, id_seguro(ida), i->>'id', i->>'$.totalValue.currency',
       nullif((i->>'$.totalValue.amount')::DOUBLE, 0)
FROM (SELECT ocid, a->>'id' AS ida, unnest(json_extract(a, '$.items[*]')) AS i
      FROM (SELECT ocid, unnest(json_extract(d, '$.awards[*]')) AS a FROM crudo));

CREATE TABLE plata.adjudicacion_proveedor (
    ocid VARCHAR NOT NULL, id_adjudicacion VARCHAR NOT NULL, id_proveedor VARCHAR NOT NULL,
    PRIMARY KEY (ocid, id_adjudicacion, id_proveedor)
);
INSERT INTO plata.adjudicacion_proveedor
SELECT ocid, id_seguro(ida), m.id_proveedor
FROM (SELECT ocid, a->>'id' AS ida, unnest(json_extract_string(a, '$.suppliers[*].id')) AS sid
      FROM (SELECT ocid, unnest(json_extract(d, '$.awards[*]')) AS a FROM crudo))
LEFT JOIN mapa_id m ON m.id_original = sid;

-- ---------------------------------------------------------------- proveedores (ganadores)
CREATE TABLE plata.proveedores (
    id_proveedor VARCHAR PRIMARY KEY,
    tipo_proveedor VARCHAR NOT NULL,   -- empresa | consorcio | persona_natural | otro
    es_consorcio BOOLEAN NOT NULL,
    ruc VARCHAR,                       -- solo empresas (RUC 20)
    nombre VARCHAR                     -- solo empresas y consorcios
);
INSERT INTO plata.proveedores
WITH s AS (
    SELECT ocid, d->>'date' AS actualizado,
           unnest(json_extract(d, '$.awards[*].suppliers[*]')) AS s FROM crudo
)
SELECT m.id_proveedor, m.tipo_proveedor, m.tipo_proveedor = 'consorcio', m.ruc,
       CASE m.tipo_proveedor
            WHEN 'empresa' THEN trim(s->>'name')
            -- un codigo de consorcio cuyo nombre no dice "consorcio" podria ser una persona
            WHEN 'consorcio' THEN CASE WHEN s->>'name' ILIKE '%CONSOR%'
                 THEN limpiar(s.ocid, trim(s->>'name'), n.nombres) END
       END
FROM s JOIN mapa_id m ON m.id_original = s.s->>'id' LEFT JOIN nombres_proceso n ON n.ocid = s.ocid
QUALIFY row_number() OVER (PARTITION BY m.id_proveedor ORDER BY actualizado DESC, s.ocid) = 1;

-- ---------------------------------------------------------------- contratos
CREATE TABLE plata.contratos (
    ocid VARCHAR NOT NULL, id_contrato VARCHAR NOT NULL,
    id_adjudicacion VARCHAR,           -- puede no existir en adjudicaciones (error de origen)
    fecha_firma DATE, fecha_inicio DATE, fecha_fin DATE,
    moneda VARCHAR, monto DOUBLE, monto_pen DOUBLE, estado VARCHAR,
    PRIMARY KEY (ocid, id_contrato)
);
INSERT INTO plata.contratos
SELECT ocid, k->>'id', id_seguro(k->>'awardID'),
       hora_lima(k->>'dateSigned')::DATE,
       hora_lima(k->>'$.period.startDate')::DATE, hora_lima(k->>'$.period.endDate')::DATE,
       k->>'$.value.currency', nullif((k->>'$.value.amount')::DOUBLE, 0),
       a_soles((k->>'$.value.amount')::DOUBLE, k->>'$.value.currency', k->'$.value.exchangeRates'),
       k->>'statusDetails'
FROM (SELECT ocid, unnest(json_extract(d, '$.contracts[*]')) AS k FROM crudo);
