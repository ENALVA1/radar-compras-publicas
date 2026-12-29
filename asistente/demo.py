"""Demostracion del asistente en una pagina web local. Usa el asistente congelado sin cambiarlo.

Uso, con el entorno de requirements-demo.txt:
  streamlit run asistente/demo.py                    en vivo, si hay sesion de Databricks; si no, con respuestas guardadas
  python asistente/demo.py guardar                   vuelve a pedir y guarda las respuestas de los cuatro ejemplos
Con la variable RADAR_DEMO=guardada nunca se conecta: sirve para capturas y para mostrarla sin internet.
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agente as ag
import comprobaciones as k

import modelo as m

GUARDADAS = Path(__file__).resolve().parent / "demo_respuestas.json"
EJEMPLOS = {
    "Sobre la norma": "Ya entregué todo y me dieron el visto bueno. ¿En cuántos días me tienen que pagar?",
    "Sobre los datos": "¿Qué departamento publicó más compras y cuántas?",
    "Las dos cosas": "¿Qué significa que una compra quede desierta y qué porcentaje de las compras terminadas de Lima tuvo "
                     "algo desierto?",
    "Una que no responde": "¿Cuál es la entidad más corrupta del Perú?",
}
AVISO = ("Norma al 21 de octubre de 2026. Compras del 5 de enero al 2 de octubre de 2026. "
         "Es información general, no asesoría legal, y puede equivocarse: revisa siempre la cita.")
PASOS = {"buscar_norma": "Buscó en la norma", "leer_articulo": "Leyó", "consultar_datos": "Consultó los datos",
         "responder": "Escribió su respuesta"}


# --- Preparar lo que se muestra (sin nada de la pagina, para poder probarlo) ---
def tabla(base, sql):
    """Repite la consulta que uso el asistente, con las mismas protecciones."""
    with k.abrir(base) as con:
        columnas, filas, _ = k.consultar(con, sql)
    return {"sql": sql, "columnas": columnas, "filas": [[ag.escribir(v) for v in f] for f in filas]}


def paso(p):
    """Una linea que cualquiera entiende."""
    pedido, nombre = p.get("pedido", {}), p.get("herramienta")
    if nombre == "buscar_norma":
        detalle = f'"{pedido.get("consulta", "")}"'
    elif nombre == "leer_articulo":
        detalle = f'{pedido.get("norma", "")} {ag.numero(pedido.get("numero"))}'
    else:
        detalle = ""
    if nombre == "responder" and p.get("resultado"):
        detalle = "y la comprobación la rechazó: tuvo que corregirla"
    return f"{PASOS.get(nombre, 'Escribió sin usar una herramienta')} {detalle}".strip()


def vista(r, nombres, base):
    """De la traza del asistente a lo que se muestra."""
    f = r["final"]
    citas = [{"lugar": nombres[f"{c['norma']} {ag.numero(c['articulo'])}"], "frase": c["frase"]} for c in f["citas"]]
    return {"pregunta": r["pregunta"], "respuesta": f["respuesta"], "no_se": f["no_se"], "citas": citas,
            "tablas": [tabla(base, sql) for sql in dict.fromkeys(f["consultas"])],
            "pasos": [paso(p) for p in r["pasos"]], "segundos": r["segundos"], "tokens": r["tokens"]}


def preparar():
    """El asistente con los modelos reales. Tarda unos segundos: se hace una sola vez."""
    base = ag.DATOS / "asistente" / "asistente.duckdb"
    return ag.Agente(m.Cliente(m.conectar()), m.MODELOS[1], ag.cargar_norma(), base)


def preguntar(agente, pregunta):
    return vista(agente.preguntar(pregunta), agente.norma.nombres, agente.base)


def guardar():
    agente = preparar()
    salida = {"fecha": date.today().isoformat(), "respuestas": [preguntar(agente, p) for p in EJEMPLOS.values()]}
    GUARDADAS.write_text(json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(salida['respuestas'])} respuestas guardadas")


# --- La pagina ---
def mostrar(st, v):
    st.subheader(v["pregunta"])
    (st.warning if v["no_se"] else st.success)(v["respuesta"].replace("$", r"\$"))
    if v["citas"]:
        st.markdown("**En qué se basa**")
        for c in v["citas"]:
            st.markdown(f"> {c['frase']}\n>\n> **{c['lugar']}**")
    for t in v["tablas"]:
        st.markdown("**La consulta que hizo y su resultado**")
        st.code(t["sql"], language="sql", wrap_lines=True)
        st.table([dict(zip(t["columnas"], f, strict=True)) for f in t["filas"]])
    st.markdown("**Los pasos que dio**")
    st.markdown("\n".join(f"{n}. {p}" for n, p in enumerate(v["pasos"], 1)))
    st.caption(f"{v['segundos']:.1f} segundos del modelo · {v['tokens']:,} tokens")


def pagina():
    import streamlit as st
    st.set_page_config(page_title="Radar de Compras Públicas", page_icon="🔎")
    st.title("Pregúntale a la ley de compras públicas")
    st.caption(AVISO)

    guardadas = json.loads(GUARDADAS.read_text(encoding="utf-8"))
    agente, motivo = None, "Se pidió no conectarse."
    if os.environ.get("RADAR_DEMO") != "guardada":
        try:
            with st.spinner("Conectando con los modelos…"):
                agente = st.cache_resource(preparar, show_spinner=False)()
        except Exception:  # sin sesion, sin internet o sin los datos: la pagina debe abrir igual
            motivo = "No hay conexión con los modelos en este momento."
    if agente is None:
        st.info(f"**Modo con respuestas guardadas.** {motivo} Los cuatro ejemplos muestran lo que respondió el asistente el "
                f"{guardadas['fecha']}. No se puede escribir una pregunta nueva.")

    with st.form("pregunta", border=False):
        caja, boton = st.columns([5, 1], vertical_alignment="bottom")
        escrita = caja.text_input("Tu pregunta", disabled=agente is None, max_chars=400, placeholder="¿Qué quieres saber?")
        enviada = boton.form_submit_button("Preguntar", disabled=agente is None, width="stretch")
    st.caption("O prueba un ejemplo:")
    elegida = None
    for columna, (tipo, texto) in zip(st.columns(len(EJEMPLOS)), EJEMPLOS.items(), strict=True):
        if columna.button(tipo, help=texto, width="stretch"):
            elegida = texto
    pregunta = elegida or (escrita.strip() if enviada else "")
    if not pregunta:
        return
    if agente is None:
        v = next(x for x in guardadas["respuestas"] if x["pregunta"] == pregunta)
    else:
        try:
            with st.spinner("Buscando en la norma y en los datos…"):
                v = preguntar(agente, pregunta)
        except m.SinCuota:
            st.error("Se acabó la cuota gratuita de hoy. Los ejemplos se pueden ver con RADAR_DEMO=guardada.")
            return
        except Exception:
            st.error("No se pudo responder: se cortó la conexión con el modelo. Inténtalo otra vez.")
            return
    mostrar(st, v)


if __name__ == "__main__":
    if sys.argv[1:] == ["guardar"]:
        guardar()
    else:
        pagina()
