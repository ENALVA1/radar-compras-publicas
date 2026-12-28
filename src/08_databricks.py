"""Publica el proyecto en Databricks desde la laptop.

Uso:  python -I src/08_databricks.py desplegar   crea esquemas, volumen y job (repetible)
      python -I src/08_databricks.py subir       regenera data/nube, pasa la barrera y la sube
      python -I src/08_databricks.py ejecutar    corre el job y espera el resultado

La direccion del espacio de trabajo y el inicio de sesion se leen del perfil "radar" de
~/.databrickscfg, fuera del repositorio. Solo se sube data/nube.
"""
import hashlib
import importlib
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as c

CODIGO = c.RAIZ / "databricks"
VOLUMEN = "/Volumes/workspace/radar_bronce/entrada"
PERMITIDOS = ("procesos_????-??.jsonl.gz", "totales_esperados.json")


def cliente():
    from databricks.sdk import WorkspaceClient  # aqui, para que las pruebas no lo necesiten
    return WorkspaceClient(profile=os.environ.get("DATABRICKS_CONFIG_PROFILE", "radar"))


def definicion_job(carpeta, warehouse):
    texto = (CODIGO / "job.json").read_text(encoding="utf-8")
    return json.loads(texto.replace("{CARPETA}", carpeta).replace("{WAREHOUSE}", warehouse))


def buscar_job(w, nombre):
    return next((j.job_id for j in w.jobs.list(name=nombre)), None)


def desplegar(w):
    from databricks.sdk.service.catalog import VolumeType
    from databricks.sdk.service.workspace import ImportFormat
    # Solo se crea lo que falta; no se modifica nada que ya exista
    existentes = {s.name for s in w.schemas.list("workspace")}
    for esquema in ("radar_bronce", "radar_plata", "radar_oro"):
        if esquema not in existentes:
            w.schemas.create(esquema, "workspace", comment="Proyecto radar-compras-publicas")
    if "entrada" not in {v.name for v in w.volumes.list("workspace", "radar_bronce")}:
        w.volumes.create("workspace", "radar_bronce", "entrada", VolumeType.MANAGED)
    carpeta = f"/Workspace/Users/{w.current_user.me().user_name}/radar-compras-publicas"
    w.workspace.mkdirs(carpeta)
    for archivo in sorted(CODIGO.glob("0*")):
        w.workspace.upload(f"{carpeta}/{archivo.name}", archivo.read_bytes(), format=ImportFormat.RAW, overwrite=True)
    job = definicion_job(carpeta, next(iter(w.warehouses.list())).id)
    actual = buscar_job(w, job["name"])
    if actual:
        w.api_client.do("POST", "/api/2.2/jobs/reset", body={"job_id": actual, "new_settings": job})
    else:
        w.api_client.do("POST", "/api/2.2/jobs/create", body=job)
    print("Job actualizado." if actual else "Job creado.")


def archivos_a_subir(carpeta):
    """Los archivos permitidos, con los totales AL FINAL: su llegada indica que el lote esta completo."""
    archivos = [a for patron in PERMITIDOS for a in sorted(carpeta.glob(patron))]
    if sorted(archivos) != sorted(carpeta.iterdir()) or len(archivos) < 2:
        raise SystemExit("DETENIDO: data/nube no contiene exactamente lo esperado.")
    return archivos


def nombre_lote(archivos):
    """Mismo contenido, mismo nombre: volver a subir lo mismo no crea otro lote."""
    huella = hashlib.sha256(b"".join(hashlib.sha256(a.read_bytes()).digest() for a in archivos)).hexdigest()
    return f"{c.fecha_recoleccion():%Y-%m-%d}_{huella[:8]}"


def subir(w):
    importlib.import_module("06_preparar_nube").main()  # si la barrera falla, termina aqui
    archivos = archivos_a_subir(c.NUBE)
    destino = f"{VOLUMEN}/{nombre_lote(archivos)}"
    w.files.create_directory(destino)
    if archivos[-1].name in {f.name for f in w.files.list_directory_contents(destino)}:
        print("Este lote ya estaba subido. No se hizo nada.")
        return
    for a in archivos:
        with open(a, "rb") as f:
            w.files.upload(f"{destino}/{a.name}", f, overwrite=True)
    print(f"Subidos {len(archivos)} archivos a {destino}")


def ejecutar(w):
    r = w.jobs.run_now(buscar_job(w, definicion_job("", "")["name"])).result(timeout=timedelta(minutes=30))
    for t in r.tasks:
        print(f"{t.task_key:<18}{t.state.result_state}  {(t.end_time - t.start_time) / 1000:.0f} s")


if __name__ == "__main__":
    accion = {"desplegar": desplegar, "subir": subir, "ejecutar": ejecutar}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if not accion:
        raise SystemExit(__doc__)
    accion(cliente())
