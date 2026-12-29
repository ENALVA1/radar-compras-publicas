"""Una compra INVENTADA: que riesgo le da el modelo, por que, y que pasaria si cambiara. Escribe docs/modelo_ejemplo.md

Uso:  python -I modelo/11_ejemplo.py   (despues de congelar el examen)
"""
import importlib
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import aprender as a
import numpy as np
from reglas import aprende

import config as c

examen, comprobar, seguimiento = (importlib.import_module(n) for n in ("09_examen", "06_comprobar", "10_seguimiento"))
RUBRO, PROCEDIMIENTO = "15", "Subasta Inversa Electrónica"  # 15 es combustibles y lubricantes
CATEGORIAS = ("goods", PROCEDIMIENTO, RUBRO, "LIMA", "municipalidad distrital")
TEXTO = "ADQUISICIÓN DE COMBUSTIBLE DIÉSEL PARA LA MAQUINARIA PESADA DE LA MUNICIPALIDAD"
ITEMS = 3


def compra(tipicos, numero=1, items=ITEMS):
    """Una fila con la misma forma que las reales. Los historiales son los tipicos de su rubro, no los de una entidad."""
    fila = {n: np.array([v]) for n, v in tipicos.items()} | {
        "numero": np.array([float(numero)]), "items": np.array([np.log(items)]),
        "categorias": np.array([CATEGORIAS], dtype=object), "texto": [TEXTO]}
    if numero == 1:  # sin convocatoria anterior, estos dos datos no existen
        fila |= {"anterior_dias": np.array([np.nan]), "anterior_participantes": np.array([np.nan])}
    return fila


def razones(ajustado, matriz, fila):
    """Cuanto suma o resta cada dato, en la escala donde el modelo suma (logaritmo de la razon desierta / no desierta).

    Devuelve el punto de partida y los aportes. Partida + aportes = riesgo, exacto.
    """
    *aportes, partida = ajustado.booster_.predict(matriz(fila, True), pred_contrib=True).toarray()[0]
    columnas = matriz.categorias.get_feature_names_out(a.CATEGORIAS)
    nombres = [n for n in a.CATEGORIAS for x in columnas if x.startswith(f"{n}_")]
    nombres += matriz.numeros + matriz.vacios + ["texto"] * matriz.temas.n_components
    juntos = {}
    for n, v in zip(nombres, aportes, strict=True):
        juntos[n] = juntos.get(n, 0) + v
    return partida, dict(sorted(juntos.items(), key=lambda f: -abs(f[1])))


def riesgo_de(z):
    return 1 / (1 + np.exp(-z))


def texto(r, partida, tres, tipicos, parecidas):
    nombres = {**seguimiento.VARIABLES, "texto": "texto del objeto"}
    explica = {"items": f"{ITEMS} ítems: basta que uno quede sin proveedor", "texto": "combustible diésel para maquinaria",
               "tasa_clase": "ese bien queda desierto más que el promedio"}
    if set(explica) != {n for n, _ in tres}:
        raise SystemExit("Cambiaron las tres razones: hay que volver a redactarlas.")
    tabla = "\n".join(f"| {i}. {nombres[n].capitalize()} | {explica[n]} | {'sube' if v > 0 else 'baja'} | {v:+.2f} |"
                      for i, (n, v) in enumerate(tres, 1))
    dias, antes = (round(float(np.expm1(tipicos[n]))) for n in ("anterior_dias", "anterior_participantes"))
    alguna = 1 - (1 - r["un_item"]) ** ITEMS
    return f"""# Fase 2: un ejemplo inventado

Generado por `modelo/11_ejemplo.py` con el modelo del examen final. **La compra no existe y no representa a ninguna entidad.** Sus historiales
son los valores típicos (medianas) de las compras de combustible por subasta inversa.

> Una municipalidad distrital de Lima convoca por primera vez una subasta inversa, con {ITEMS} ítems: "{TEXTO.capitalize()}".

**Riesgo de quedar desierta: {100 * r["base"]:.0f} %.** El punto de partida del modelo, antes de mirar la compra, es {100 * partida:.0f} %. Como referencia, el
{100 * parecidas.mean():.0f} % de las {len(parecidas):,} compras de combustible por subasta inversa con las que aprendió quedó desierta.

## Las tres razones principales

| Razón | En esta compra | Efecto | Aporte |
|---|---|---|---|
{tabla}

El modelo suma aportes, como cuando se suman energías, y al final convierte el total en una probabilidad entre 0 y 100 %. Por eso los
aportes no son puntos porcentuales. El programa comprueba que el punto de partida más todos los aportes den exactamente el riesgo.

## ¿Qué pasaría si...?

| Cambio | Riesgo |
|---|---|
| La compra tal como está | {100 * r["base"]:.0f} % |
| Es la segunda convocatoria, {dias} días después de la primera, que tuvo {antes} participantes | {100 * r["segunda"]:.0f} % |
| Tiene un solo ítem | {100 * r["un_item"]:.0f} % |

**Es lo que el modelo asocia, no una causa.** Que una segunda convocatoria tenga más riesgo no significa que volver a convocar lo provoque:
esa compra ya era difícil desde el principio.

**Separar los ítems tampoco es una receta.** Con un solo ítem hay menos formas de contar como desierta. Pero al separar quedan {ITEMS}
compras: si cada una tuviera {100 * r["un_item"]:.0f} % de riesgo y no dependieran entre sí, la probabilidad de que falle al menos una sería {100 * alguna:.0f} %.
"""  # noqa: E501  (texto en Markdown)


def main():
    e = json.loads((AQUI / "elegido.json").read_text(encoding="utf-8"))
    with comprobar.abrir() as con:
        entrena = a.leer(con, aprende(examen.ENTRENA, examen.EXAMEN))
    riesgo, ajustado, matriz = a.entrenar(e["modelo"], e["ajuste"], e["grupo"], entrena)
    if examen.sha(ajustado.booster_.model_to_string().encode()) != \
            json.loads(examen.CONGELADO.read_text(encoding="utf-8"))["modelo"]:
        raise SystemExit("No es el modelo que se congelo para el examen.")
    iguales = (entrena["categorias"][:, 1] == PROCEDIMIENTO) & (entrena["categorias"][:, 2] == RUBRO)
    tipicos = {n: float(np.nanmedian(entrena[n][iguales])) for g in a.NUMEROS.values() for n in g}
    casos = {n: compra(tipicos, **k) for n, k in
             (("base", {}), ("segunda", {"numero": 2}), ("un_item", {"items": 1}))}
    r = {n: float(riesgo(f)[0]) for n, f in casos.items()}
    partida, aportes = razones(ajustado, matriz, casos["base"])
    if abs(riesgo_de(partida + sum(aportes.values())) - r["base"]) > 1e-9:
        raise SystemExit("Las razones no suman el riesgo.")
    salida = texto(r, riesgo_de(partida), list(aportes.items())[:3], tipicos, entrena["y"][iguales])
    (c.RAIZ / "docs" / "modelo_ejemplo.md").write_text(salida, encoding="utf-8", newline="\n")
    print(json.dumps(r))


if __name__ == "__main__":
    main()
