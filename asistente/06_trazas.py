"""Copia a MLflow las corridas ya guardadas: una traza por pregunta y las metricas de cada corrida.

Uso:  python asistente/06_trazas.py ronda1 <carpeta de corridas>
      python asistente/06_trazas.py examen data/asistente/examen

Solo lee archivos: no llama a ningun modelo ni cambia el asistente. Necesita mlflow (pip install mlflow-skinny), que no esta
entre los requisitos del proyecto. El espacio de trabajo sale del perfil de Databricks, nunca de este archivo.
Las preguntas pasaron antes por el filtro de datos personales; se revisa otra vez aqui.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comprobaciones as k

VERSION, MODELO = "completo", "databricks-gpt-oss-120b"


def corridas(carpeta):
    """(vuelta, respuestas, notas) de la version completa. Las notas pueden no existir todavia."""
    for vuelta in (0, 1):
        nombre = f"{VERSION}{vuelta or ''}_{MODELO}.json"
        if (carpeta / nombre).exists():
            notas = carpeta / f"notas_{nombre}"
            yield (vuelta, json.loads((carpeta / nombre).read_text(encoding="utf-8")),
                   json.loads(notas.read_text(encoding="utf-8")) if notas.exists() else [])


def limpiar(r):
    """Lo que se envia. Si algo tiene forma de dato personal, esa traza no sale."""
    datos = {"pregunta": r["pregunta"], "pasos": r["pasos"], "final": r["final"], "bloqueos": r["fallos"]}
    return None if k.datos_personales(json.dumps(datos["final"], ensure_ascii=False) + r["pregunta"]) else datos


def medidas(respuestas, notas):
    m = {"tokens_promedio": sum(r["tokens"] for r in respuestas) / len(respuestas), "preguntas": len(respuestas)}
    if notas:
        m |= {"correctas": sum(n["correcta"] for n in notas), "citas": sum(n["citas"] for n in notas),
              "citas_validas": sum(n["citas_validas"] for n in notas)}
    return m


def main():
    import mlflow
    from databricks.sdk import WorkspaceClient
    nombre, carpeta = sys.argv[1], Path(sys.argv[2])
    perfil = os.environ.get("DATABRICKS_CONFIG_PROFILE", "radar")
    mlflow.set_tracking_uri(f"databricks://{perfil}")
    yo = WorkspaceClient(profile=perfil).current_user.me().user_name
    experimento = mlflow.set_experiment(f"/Users/{yo}/radar-asistente").experiment_id
    for vuelta, respuestas, notas in corridas(carpeta):
        por_id, titulo = {n["id"]: n for n in notas}, f"{nombre}, corrida {vuelta + 1}"
        anterior = mlflow.search_runs([experimento], f"attributes.run_name = '{titulo}'", output_format="list")
        ya = {t.info.tags.get("mlflow.traceName") for r in anterior for t in mlflow.search_traces(
            locations=[experimento], run_id=r.info.run_id, max_results=500, include_spans=False, return_type="list")}
        with mlflow.start_run(run_id=anterior[0].info.run_id if anterior else None, run_name=titulo):
            mlflow.log_params({"modelo": MODELO, "version": VERSION, "ronda": nombre})
            mlflow.log_metrics(medidas(respuestas, notas))
            enviadas = 0
            for r in respuestas:
                if r["id"] in ya or not (datos := limpiar(r)):  # si se corto, solo envia las que faltan
                    continue
                with mlflow.start_span(name=r["id"]) as traza:
                    traza.set_inputs({"pregunta": datos["pregunta"]})
                    for paso in datos["pasos"]:
                        with mlflow.start_span(name=paso.get("herramienta", "texto")) as s:
                            s.set_inputs(paso.get("pedido", {}))
                            s.set_outputs(paso.get("resultado", paso.get("texto", ""))[:1500])
                    traza.set_outputs(datos["final"])
                    traza.set_attributes({"tokens": r["tokens"], "segundos": r["segundos"], "bloqueos": len(r["fallos"]),
                                          "correcta": str(por_id.get(r["id"], {}).get("correcta", "sin nota"))})
                enviadas += 1
        mlflow.flush_trace_async_logging()
        print(f"{nombre}, corrida {vuelta + 1}: {enviadas} trazas nuevas, {len(ya)} ya estaban", flush=True)


if __name__ == "__main__":
    main()
