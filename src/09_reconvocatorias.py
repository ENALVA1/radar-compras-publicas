"""Mide cuantas veces se cuenta la misma compra y escribe docs/reconvocatorias.md.

Uso:  python -I src/09_reconvocatorias.py   (despues de src/ejecutar.py)

La nomenclatura termina en el numero de convocatoria: LP-ABR-1-2026-ENTIDAD-2 es la segunda.
  - compra       = entidad + nomenclatura sin ese numero
  - convocatoria = entidad + nomenclatura completa
Una convocatoria puede tener varios registros (varios ocid) si se anula o se retrotrae.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb

import config as c

VISTAS = r"""
CREATE TEMP TABLE registro AS
SELECT f.ocid, f.id_entidad, f.mes_origen, f.monto_pen, f.tiene_desierto, f.esta_cerrado, p.nomenclatura, p.descripcion,
       p.fecha_actualizacion, TRY_CAST(regexp_extract(p.nomenclatura, '-(\d+)$', 1) AS INTEGER) AS numero,
       regexp_replace(p.nomenclatura, '-\d+$', '') AS compra
FROM oro.fct_proceso f JOIN plata.procesos p USING (ocid);

-- De cada convocatoria se toma un registro: el cerrado, y si hay varios, el actualizado al final
CREATE TEMP TABLE convocatoria AS
SELECT * FROM registro WHERE numero IS NOT NULL
QUALIFY row_number() OVER (PARTITION BY id_entidad, nomenclatura
                           ORDER BY esta_cerrado DESC, fecha_actualizacion DESC, ocid DESC) = 1;

-- Compras que se pueden seguir desde su primera convocatoria
CREATE TEMP TABLE compra AS
SELECT id_entidad, compra, min(numero) AS primera, max(numero) AS ultima,
       arg_min(tiene_desierto, numero) AS desierta_primera, arg_min(esta_cerrado, numero) AS cerrada_primera,
       arg_max(tiene_desierto, numero) AS desierta_ultima, arg_max(esta_cerrado, numero) AS cerrada_ultima
FROM convocatoria GROUP BY ALL HAVING primera = 1;
"""


def medir(con):
    con.execute(VISTAS)

    def q(sql):
        return con.execute(sql).fetchall()

    tasa = "100.0 * count(*) FILTER (esta_cerrado AND {d}) / nullif(count(*) FILTER (esta_cerrado), 0)"
    r = {}
    r["registros"], r["convocatorias"], r["posteriores"] = q("""SELECT (SELECT count(*) FROM registro), count(*),
        count(*) FILTER (numero > 1) FROM convocatoria""")[0]
    r["registros_posteriores"] = q("SELECT count(*) FROM registro WHERE numero > 1")[0][0]
    r["tasa_registro"] = q(f"SELECT {tasa.format(d='tiene_desierto')} FROM registro")[0][0]
    r["tasa_convocatoria"] = q(f"SELECT {tasa.format(d='tiene_desierto')} FROM convocatoria")[0][0]
    r["por_numero"] = q(f"""SELECT CASE WHEN numero >= 4 THEN '4 o más' ELSE numero::VARCHAR END, count(*),
        count(*) FILTER (esta_cerrado), {tasa.format(d='tiene_desierto')} FROM convocatoria GROUP BY 1 ORDER BY 1""")
    r["compra"] = q("""SELECT count(*), 100.0 * count(*) FILTER (cerrada_primera AND desierta_primera)
            / nullif(count(*) FILTER (cerrada_primera), 0), count(*) FILTER (cerrada_ultima),
        100.0 * count(*) FILTER (cerrada_ultima AND desierta_ultima) / nullif(count(*) FILTER (cerrada_ultima), 0),
        count(*) FILTER (desierta_primera), count(*) FILTER (desierta_primera AND ultima > 1),
        count(*) FILTER (desierta_primera AND ultima > 1 AND cerrada_ultima AND NOT desierta_ultima) FROM compra""")[0]
    r["combustible"] = q("""SELECT CASE WHEN left(codigo_cubso, 2) = '15' THEN 'Combustibles y lubricantes'
            ELSE 'Los demás con código' END, CASE WHEN numero = 1 THEN 'Primera' ELSE 'Segunda o posterior' END, count(*),
        100.0 * count(*) FILTER (es_desierto) / count(*)
        FROM oro.fct_item JOIN convocatoria USING (ocid) WHERE esta_cerrado AND codigo_cubso IS NOT NULL
        GROUP BY ALL ORDER BY 1, 2""")
    # Mismo todo (entidad, nomenclatura, descripcion y monto) con otro ocid: es la misma convocatoria otra vez
    r["monto"], r["monto_repetido"] = q("""SELECT sum(monto_pen * k) / 1e6, sum(monto_pen * (k - 1)) / 1e6 FROM (
        SELECT monto_pen, count(*) AS k FROM registro WHERE monto_pen IS NOT NULL
        GROUP BY id_entidad, nomenclatura, descripcion, monto_pen)""")[0]
    r["adjudicado_repetido"] = q("""SELECT coalesce(sum(m * (k - 1)), 0) / 1e6 FROM (
        SELECT monto_adjudicado_pen AS m, count(DISTINCT ocid) AS k FROM oro.fct_adjudicacion a JOIN registro USING (ocid)
        WHERE es_vigente GROUP BY a.id_entidad, nomenclatura, descripcion, id_proveedor, fecha_adjudicacion, m)""")[0][0]
    r["sin_monto_con_gemelo"] = q("""SELECT count(*) FROM registro r WHERE monto_pen IS NULL AND EXISTS (
        SELECT 1 FROM registro s WHERE s.id_entidad = r.id_entidad AND s.nomenclatura = r.nomenclatura
        AND s.monto_pen IS NOT NULL)""")[0][0]
    return r


def tabla(cabecera, filas):
    def f(x):
        return f"{x:,}" if isinstance(x, int) else f"{x:,.1f}" if isinstance(x, float) else str(x)
    return "\n".join(["| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera)]
                     + ["| " + " | ".join(map(f, x)) + " |" for x in filas])


def redactar(r):
    seguidas, t_primera, cerradas, t_final, desiertas, reconvocadas, resueltas = r["compra"]
    return f"""# ¿Cuántas veces se cuenta la misma compra?

Generado por `src/09_reconvocatorias.py`.

La nomenclatura de un proceso termina en su número de convocatoria. Si una compra queda desierta y se convoca otra vez,
aparece como **otro proceso**, con el mismo nombre y el número siguiente. Por eso la tasa de desiertos del proyecto es **por
convocatoria, no por compra**.

## Qué cambia

- **{r["registros_posteriores"]:,} de {r["registros"]:,} procesos** son segunda convocatoria o posterior.
- Las siguientes convocatorias quedan desiertas con más frecuencia que la primera:

{tabla(["Convocatoria", "Total", "Cerradas", "Tasa de desiertos %"], r["por_numero"])}

- **Vista por compra, la tasa baja mucho.** Se pueden seguir {seguidas:,} compras desde su primera convocatoria. En ese primer
  intento quedó desierto el {t_primera:.1f} %. Tomando la última convocatoria conocida, sigue desierto el {t_final:.1f} %
  ({cerradas:,} compras con esa última convocatoria cerrada).
- De {desiertas:,} compras desiertas en el primer intento, {reconvocadas:,} ya se volvieron a convocar y {resueltas:,}
  terminaron sin ítems desiertos. Las recientes han tenido menos tiempo, así que ambos números quedan cortos.

## ¿Altera el hallazgo de los combustibles?

La diferencia se mantiene en los dos casos, así que no se debe a que se convoquen más veces:

{tabla(["Grupo", "Convocatoria", "Ítems cerrados", "Tasa por ítem %"], r["combustible"])}

## Registros repetidos de una misma convocatoria

Además, una convocatoria anulada o retrotraída puede volver a registrarse con otro código y **la misma nomenclatura**. Los
{r["registros"]:,} procesos corresponden a {r["convocatorias"]:,} convocatorias distintas con número.

- **El monto convocado está inflado.** De S/ {r["monto"]:,.0f} millones, S/ {r["monto_repetido"]:,.0f} millones repiten entidad,
  nomenclatura, descripción y monto de otro registro. No debe leerse como gasto ni como demanda total.
- **El monto adjudicado casi no se ve afectado:** solo S/ {r["adjudicado_repetido"]:,.1f} millones coinciden también en ganador,
  fecha y monto.
- {r["sin_monto_con_gemelo"]:,} procesos sin monto tienen otro registro de la misma convocatoria que sí lo publica.
- Contando cada convocatoria una sola vez, la tasa de desiertos pasa de {r["tasa_registro"]:.1f} % a {r["tasa_convocatoria"]:.1f} %.

## Límites

- La relación se deduce del nombre; la fuente no publica un campo que una las convocatorias.
- No se pueden seguir las compras cuya primera convocatoria fue en 2025, ni las que cambiaron de nombre o de procedimiento.
- De los registros repetidos se toma el cerrado y, si hay varios, el actualizado al final. Es una decisión nuestra.
"""  # noqa: E501  (texto en Markdown)


def main():
    with duckdb.connect(str(c.BASE), read_only=True, config=c.LIMITES) as con:
        texto = redactar(medir(con))
    (c.DOCS / "reconvocatorias.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
