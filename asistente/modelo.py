"""Cliente de los modelos de Databricks: guarda cada respuesta, mide tokens y segundos, y espera si le piden ir mas lento."""
import hashlib
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / "data" / "asistente" / "respuestas"
MODELOS = ("databricks-gpt-oss-20b", "databricks-gpt-oss-120b", "databricks-qwen3-next-80b-a3b-instruct",
           "databricks-llama-4-maverick")
A_LA_VEZ = 2  # preguntas que avanzan juntas
RITMO = 2.5  # segundos entre llamadas a un mismo modelo: la version gratuita castiga las rafagas con 60 segundos


class SinCuota(RuntimeError):
    """Se acabo la cuota gratuita del dia. No se reintenta ni se paga: se detiene."""


def conectar():
    """Devuelve una funcion que envia un pedido y entrega (estado, segundos que pide esperar, respuesta)."""
    import requests
    from databricks.sdk import WorkspaceClient  # aqui, para que las pruebas no lo necesiten
    w = WorkspaceClient(profile=os.environ.get("DATABRICKS_CONFIG_PROFILE", "radar"))

    def enviar(modelo, cuerpo):
        try:
            r = requests.post(f"{w.config.host}/serving-endpoints/{modelo}/invocations", headers=w.config.authenticate(),
                              json=cuerpo, timeout=120)
        except (requests.ConnectionError, requests.Timeout):
            return 503, 5, {"message": "se corto la conexion"}
        try:
            datos = r.json()
        except ValueError:
            datos = {"message": r.text[:300]}
        return r.status_code, int(r.headers.get("retry-after") or 0), datos
    return enviar


def texto_de(mensaje):
    """Algunos modelos devuelven una lista de partes (razonamiento y texto): solo interesa el texto."""
    contenido = mensaje.get("content") or ""
    if isinstance(contenido, list):
        contenido = "".join(p.get("text", "") for p in contenido if p.get("type") == "text")
    return contenido


class Cliente:
    def __init__(self, enviar, cache=CACHE, dormir=time.sleep):
        self.enviar, self.cache, self.dormir = enviar, cache, dormir
        self.turnos = {m: threading.Lock() for m in MODELOS}
        self.pausa = dict.fromkeys(MODELOS, 0.0)  # hasta cuando debe esperar cada modelo

    def pedir(self, modelo, mensajes, vuelta=0, **opciones):
        """vuelta: cambia la clave de lo guardado, para repetir de verdad una corrida."""
        cuerpo = {"messages": mensajes, "temperature": 0, "max_tokens": 2500, **opciones}
        clave = hashlib.sha256(json.dumps([modelo, vuelta, cuerpo], sort_keys=True).encode()).hexdigest()
        archivo = self.cache / f"{clave}.json"
        if archivo.exists():
            return json.loads(archivo.read_text(encoding="utf-8"))
        inicio = time.perf_counter()
        datos, util = self._enviar(modelo, cuerpo)
        uso = datos.get("usage") or {}
        salida = {"mensaje": datos["choices"][0]["message"], "fin": datos["choices"][0].get("finish_reason"),
                  "tokens": uso.get("total_tokens", 0), "segundos": round(util, 2),
                  "con_esperas": round(time.perf_counter() - inicio, 2)}
        self.cache.mkdir(parents=True, exist_ok=True)
        temporal = archivo.with_suffix(f".{threading.get_ident()}")
        temporal.write_text(json.dumps(salida, ensure_ascii=False), encoding="utf-8")
        temporal.replace(archivo)
        return salida

    def _enviar(self, modelo, cuerpo):
        for intento in range(12):
            with self.turnos[modelo]:
                if (falta := self.pausa[modelo] - time.monotonic()) > 0:
                    self.dormir(falta)
                self.pausa[modelo] = max(self.pausa[modelo], time.monotonic() + RITMO)
            t = time.perf_counter()
            estado, espera, datos = self.enviar(modelo, cuerpo)
            util = time.perf_counter() - t
            if estado == 200:
                return datos, util
            aviso = re.sub(r"https?://\S+", "<url>", str(datos.get("message", datos)))[:300]
            if re.search(r"daily|per day|quota|free (usage|tier)", aviso, re.I):
                raise SinCuota(aviso)
            if estado == 400 and "not in expected format" in aviso:  # el modelo escribio mal su pedido: pierde un paso
                return {"choices": [{"message": {"role": "assistant", "content": ""}, "finish_reason": "mal_formado"}]}, util
            if estado != 429 and estado < 500:
                raise RuntimeError(f"{modelo}: {estado} {aviso}")
            print(f"  {modelo}: {estado}, espero {min(espera or 5 * 2 ** intento, 65)} s", file=sys.stderr, flush=True)
            self.pausa[modelo] = time.monotonic() + min(espera or 5 * 2 ** intento, 65)
        raise RuntimeError(f"{modelo}: sigue ocupado despues de 12 intentos. {aviso}")
