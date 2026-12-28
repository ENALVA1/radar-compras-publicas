"""Pasa el tablero entre el repositorio (powerbi/) y una copia local que Power BI puede abrir.

Uso:  python -I src/11_tablero.py preparar   crea data/powerbi_local con la ruta real de los datos
      python -I src/11_tablero.py guardar    devuelve a powerbi/ lo editado en Power BI, sin esa ruta

En git queda una ruta neutra. La copia local, con la ruta real y los datos que guarda Power BI
(.pbi/cache.abf), vive dentro de data/, que git excluye.
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as c

REPO = c.RAIZ / "powerbi"
LOCAL = c.RAIZ / "data" / "powerbi_local"
PARAMETRO = Path("radar.SemanticModel/definition/expressions.tmdl")
NEUTRA = "C:\\ruta\\al\\proyecto\\data\\tablero\\"
RUTA = re.compile(r'(expression CarpetaDatos = )"[^"]*"')


def poner_ruta(archivo, ruta):
    texto, n = RUTA.subn(lambda m: f'{m[1]}"{ruta}"', archivo.read_text(encoding="utf-8"))
    if n != 1:
        raise SystemExit("DETENIDO: no se encontro el parametro CarpetaDatos.")
    archivo.write_text(texto, encoding="utf-8")


def copiar(origen, destino):
    for a in sorted(origen.rglob("*")):
        relativa = a.relative_to(origen)
        if a.is_file() and ".pbi" not in relativa.parts and a.suffix not in (".abf", ".pbix"):
            (destino / relativa).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(a, destino / relativa)


def preparar():
    if LOCAL.exists():
        raise SystemExit(f"DETENIDO: ya existe {LOCAL}. Usa 'guardar' si tiene cambios y luego borrala.")
    copiar(REPO, LOCAL)
    poner_ruta(LOCAL / PARAMETRO, f"{c.TABLERO}\\")
    print(f"Abre {LOCAL / 'radar.pbip'} y pulsa Actualizar.")


def guardar():
    nueva = REPO.with_name("powerbi_nuevo")
    shutil.rmtree(nueva, ignore_errors=True)
    copiar(LOCAL, nueva)
    poner_ruta(nueva / PARAMETRO, NEUTRA)
    for a in nueva.rglob("*"):  # ningun archivo de texto puede llevar la carpeta personal
        if a.is_file() and str(Path.home()).lower() in a.read_text("utf-8", errors="ignore").lower().replace("\\\\", "\\"):
            shutil.rmtree(nueva)
            raise SystemExit(f"DETENIDO: {a.relative_to(nueva)} contiene una ruta personal.")
    shutil.rmtree(REPO)
    nueva.replace(REPO)
    print("powerbi/ actualizado. Revisa los cambios con git diff.")


if __name__ == "__main__":
    accion = {"preparar": preparar, "guardar": guardar}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if not accion:
        raise SystemExit(__doc__)
    accion()
