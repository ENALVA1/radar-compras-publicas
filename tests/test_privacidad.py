"""Revisa TODOS los archivos versionados: ninguno puede llevar datos personales, rutas personales ni accesos.

Limite: aqui no se buscan nombres de personas, porque la lista real no puede publicarse. Esa revision es local.
"""
import re
import struct
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
PATRONES = {
    "RUC de persona": r"(?<!\d)1[057]\d{9}(?!\d)",
    "DNI": r"(?<![\d.,/=-])\d{8}(?![\d.,/-])",
    "celular": r"(?<![\d.,])(?:\+?51[ -]?)?9\d{2}[ -]?\d{3}[ -]?\d{3}(?![\d.,])",
    "correo": r"[\w.+-]+@(?!ejemplo\.test\b)[\w-]+\.[A-Za-z][\w.]*",
    "ruta personal": r"(?i)[a-z]:[\\/]+users[\\/]+\w|(?<!\w)/(?:home|users)/\w",
    "direccion de Databricks": r"(?i)\b(?:dbc|adb)-[\w.-]+\.(?:cloud\.databricks\.com|azuredatabricks\.net)",
    "token": r"dapi[0-9a-f]{20,}|gh[pousr]_\w{20,}|sk-\w{20,}|AKIA\w{16}|BEGIN [A-Z ]*PRIVATE KEY",
}
HUELLA = r"(?<!\w)[0-9a-f]{64}(?!\w)"  # un SHA-256 completo puede llevar 8 digitos seguidos: no es un DNI
# En una consulta, un numero comparado con una columna de monto es dinero: los 10 millones de soles tienen 8 digitos
MONTO = r"(\bmonto_\w+ *[<>]=? *)(\d+)"
PNG = b"\x89PNG\r\n\x1a\n"


def buscar(texto):
    texto = re.sub(HUELLA, "x" * 64, texto)  # mismo largo: no mueve las lineas
    texto = re.sub(MONTO, lambda m: m[1] + "x" * len(m[2]), texto)
    return [(nombre, m.start()) for nombre, p in PATRONES.items() for m in re.finditer(p, texto)]


def trozos_png(datos):
    """Nombres de las secciones de un PNG: las de texto o EXIF podrian guardar autor o ruta."""
    i, nombres = len(PNG), set()
    while i < len(datos):
        largo, nombre = struct.unpack(">I4s", datos[i:i + 8])
        nombres.add(nombre.decode())
        i += largo + 12
    return nombres


def versionados():
    salida = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=RAIZ,
                            capture_output=True, check=True).stdout
    return [RAIZ / n for n in salida.decode("utf-8").split("\0") if n and (RAIZ / n).is_file()]


def test_ningun_archivo_versionado_lleva_datos_personales_ni_accesos():
    archivos, problemas = versionados(), []
    assert len(archivos) > 50
    for ruta in archivos:
        datos, nombre = ruta.read_bytes(), ruta.relative_to(RAIZ).as_posix()
        if datos.startswith(PNG):
            if malos := trozos_png(datos) & {"tEXt", "iTXt", "zTXt", "eXIf"}:
                problemas.append((nombre, sorted(malos)))
            continue
        texto = datos.decode("utf-8")  # un binario desconocido falla aqui, a proposito
        # Se informa la linea y el tipo, nunca el valor encontrado
        problemas += [(nombre, texto.count("\n", 0, i) + 1, tipo) for tipo, i in buscar(texto)]
    assert problemas == []


@pytest.mark.parametrize(("tipo", "texto"), [
    ("RUC de persona", "ruc 10" + "1" * 9), ("DNI", "dni " + "4" * 8), ("celular", "llama al 9" + "8" * 8),
    ("celular", "+51 9" + "88 777 666"), ("correo", "ana" + "@" + "dominio.pe"), ("ruta personal", "C:" + r"\Users\ana"),
    ("ruta personal", "/ho" + "me/ana"), ("direccion de Databricks", "https://dbc-" + "123a-4b.cloud.databricks.com"),
    ("token", "dapi" + "0a" * 16),
])
def test_el_detector_reconoce_cada_tipo(tipo, texto):
    assert tipo in [t for t, _ in buscar(texto)]


def test_solo_se_ignora_una_huella_completa():
    dni = "4" * 8
    huella = "a" * 28 + dni + "b" * 28
    assert buscar(f'"{huella}"') == []
    for texto in (f"{huella} {dni}", huella[1:], huella + "c", f"a{dni}b"):  # al lado, incompleta, mas larga o suelta
        assert [t for t, _ in buscar(texto)] == ["DNI"]


def test_solo_se_ignora_un_monto_comparado():
    dni = "4" * 8
    assert buscar("WHERE monto_soles >= 10" + "0" * 6) == []
    for texto in (f"monto_soles >= 5 AND dni = {dni}", f"monto_soles = {dni}", f"dni >= {dni}", f"monto {dni}"):
        assert [t for t, _ in buscar(texto)] == ["DNI"]
