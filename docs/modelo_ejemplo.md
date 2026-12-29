# Fase 2: un ejemplo inventado

Generado por `modelo/11_ejemplo.py` con el modelo del examen final. **La compra no existe y no representa a ninguna entidad.** Sus historiales
son los valores típicos (medianas) de las compras de combustible por subasta inversa.

> Una municipalidad distrital de Lima convoca por primera vez una subasta inversa, con 3 ítems: "Adquisición de combustible diésel para la maquinaria pesada de la municipalidad".

**Riesgo de quedar desierta: 39 %.** El punto de partida del modelo, antes de mirar la compra, es 19 %. Como referencia, el
32 % de las 1,691 compras de combustible por subasta inversa con las que aprendió quedó desierta.

## Las tres razones principales

| Razón | En esta compra | Efecto | Aporte |
|---|---|---|---|
| 1. Número de ítems | 3 ítems: basta que uno quede sin proveedor | sube | +0.67 |
| 2. Texto del objeto | combustible diésel para maquinaria | sube | +0.32 |
| 3. Desiertas previas de esa clase de bien | ese bien queda desierto más que el promedio | sube | +0.21 |

El modelo suma aportes, como cuando se suman energías, y al final convierte el total en una probabilidad entre 0 y 100 %. Por eso los
aportes no son puntos porcentuales. El programa comprueba que el punto de partida más todos los aportes den exactamente el riesgo.

## ¿Qué pasaría si...?

| Cambio | Riesgo |
|---|---|
| La compra tal como está | 39 % |
| Es la segunda convocatoria, 20 días después de la primera, que tuvo 2 participantes | 57 % |
| Tiene un solo ítem | 31 % |

**Es lo que el modelo asocia, no una causa.** Que una segunda convocatoria tenga más riesgo no significa que volver a convocar lo provoque:
esa compra ya era difícil desde el principio.

**Separar los ítems tampoco es una receta.** Con un solo ítem hay menos formas de contar como desierta. Pero al separar quedan 3
compras: si cada una tuviera 31 % de riesgo y no dependieran entre sí, la probabilidad de que falle al menos una sería 67 %.
