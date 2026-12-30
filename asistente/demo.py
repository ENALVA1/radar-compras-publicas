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
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
         "diciembre")
# Lo que Streamlit no deja elegir: la respuesta en grande, el aviso fijo al pie y una sola columna en pantallas angostas
ESTILO = """
[data-testid=stMainBlockContainer] {padding: 1.4rem 2rem 4rem}
[data-testid=stHeader] {background: transparent}
h1 {font-size: 1.9rem !important; padding-top: 0 !important}
h3 {font-size: 1.35rem !important}
h4 {font-size: 1.2rem !important; padding: .3rem 0 1rem !important}
.st-key-cuerpo [data-testid=stVerticalBlock] {gap: .7rem}
.st-key-cuerpo [data-testid=stAlert] p {font-size: 1.3rem; line-height: 1.45}
.st-key-ejemplos button {padding: .3rem .2rem}
.st-key-ejemplos button p {font-size: .8rem; white-space: nowrap}
.st-key-pie {position: fixed; inset: auto 0 0 0; z-index: 9; padding: .4rem 2rem}
@media (max-width: 900px) {
  .st-key-cuerpo > div > [data-testid=stHorizontalBlock] {flex-direction: column}
  .st-key-cuerpo > div > [data-testid=stHorizontalBlock] > div {width: 100%; flex: 1 1 auto}
  .st-key-ejemplos [data-testid=stHorizontalBlock] {flex-wrap: wrap}
  .st-key-ejemplos [data-testid=stColumn] {min-width: 40%; flex: 1 1 40%}
  .st-key-pie {position: static; padding: 0}
  :has(> .st-key-pie), .st-key-pie {order: 99}
}
"""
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
def fecha_larga(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def mostrar_respuesta(st, v):
    st.subheader(v["pregunta"])
    (st.warning if v["no_se"] else st.success)(v["respuesta"].replace("$", r"\$"))


def mostrar_origen(st, v):
    """La prueba de lo que dice: la frase de la norma, o la consulta con su resultado."""
    st.markdown("#### De dónde sale")
    for c in v["citas"]:
        st.markdown(f"**{c['lugar']}**\n> {c['frase']}")
    for t in v["tablas"]:
        st.code(t["sql"], language="sql", wrap_lines=True)
        st.table([dict(zip(t["columnas"], f, strict=True)) for f in t["filas"]])
    if not v["citas"] and not v["tablas"]:
        st.markdown("Sin cita ni consulta: el asistente no respondió." if v["no_se"] else "El asistente no dio respaldo.")


def pagina():
    import streamlit as st
    st.set_page_config(page_title="Radar de Compras Públicas", page_icon="🔎", layout="wide")
    fondo = "#0e1117" if st.context.theme.type == "dark" else "#ffffff"
    st.html(f"<style>{ESTILO} .st-key-pie {{background: {fondo}}}</style>")

    guardadas = json.loads(GUARDADAS.read_text(encoding="utf-8"))
    agente = None
    if os.environ.get("RADAR_DEMO") != "guardada":
        try:
            with st.spinner("Conectando con los modelos…"):
                agente = st.cache_resource(preparar, show_spinner=False)()
        except Exception:  # sin sesion, sin internet o sin los datos: la pagina debe abrir igual
            pass
    with st.container(key="pie"):  # siempre a la vista, en el borde de abajo
        st.caption(("" if agente else f"**Respuestas guardadas del {fecha_larga(guardadas['fecha'])}.** ") + AVISO)

    st.title("Pregúntale a la ley de compras públicas")
    with st.container(key="cuerpo"):
        izquierda, derecha = st.columns([11, 9], gap="medium")
    elegida = None
    with izquierda:
        with st.form("pregunta", border=False):
            caja, boton = st.columns([4, 1], vertical_alignment="bottom")
            escrita = caja.text_input("Tu pregunta", disabled=agente is None, max_chars=400, label_visibility="collapsed",
                                      placeholder="¿Qué quieres saber?" if agente else "Sin conexión: prueba un ejemplo")
            enviada = boton.form_submit_button("Preguntar", disabled=agente is None, width="stretch")
        with st.container(key="ejemplos"):
            for columna, (tipo, texto) in zip(st.columns([5, 5, 5, 7], gap="xsmall"), EJEMPLOS.items(), strict=True):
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
        mostrar_respuesta(st, v)
    with derecha:
        mostrar_origen(st, v)
    st.caption(f"{' → '.join(v['pasos'])} · {v['segundos']:.1f} segundos del modelo · {v['tokens']:,} tokens")


if __name__ == "__main__":
    if sys.argv[1:] == ["guardar"]:
        guardar()
    else:
        pagina()
