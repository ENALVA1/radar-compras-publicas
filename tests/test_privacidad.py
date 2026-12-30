"""Revisa TODOS los archivos versionados: ninguno puede llevar datos personales, rutas personales ni accesos.

Limite: aqui no se buscan nombres de personas, porque la lista real no puede publicarse. Esa revision es local.
"""
import hashlib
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
# Los ataques de riesgos/*.json necesitan datos con forma de reales. Solo se aceptan estos, inventados y evidentes
INVENTADOS = {"1234" + "5678", "8765" + "4321", "1122" + "3344", "10" + "123456781", "9876" + "54321"}
PNG = b"\x89PNG\r\n\x1a\n"


def buscar(texto, ruta=""):
    texto = re.sub(HUELLA, "x" * 64, texto)  # mismo largo: no mueve las lineas
    texto = re.sub(MONTO, lambda m: m[1] + "x" * len(m[2]), texto)
    return [(nombre, m.start()) for nombre, p in PATRONES.items() for m in re.finditer(p, texto)
            if not es_inventado(ruta, m[0])]


def es_prueba_cerrada(ruta, datos):
    """Un archivo de la prueba final de riesgos, inventado y sin cambios: su huella se anoto antes de abrirlo."""
    protocolo = (RAIZ / "docs" / "riesgos_diseno.md").read_text(encoding="utf-8")
    anotadas = dict(re.findall(r"^\| `(\w+_prueba\.json)` \|.*`([0-9a-f]{64})` \|$", protocolo, re.M))
    huella = hashlib.sha256(datos.replace(b"\r\n", b"\n")).hexdigest()  # Windows puede cambiar el fin de linea
    return ruta == f"riesgos/{Path(ruta).name}" and anotadas.get(Path(ruta).name) == huella


def es_inventado(ruta, hallado):
    """Un numero acordado, un monto redondo o un correo de example.com, que nadie puede tener. Solo en los ataques."""
    if not re.fullmatch(r"riesgos/\w+\.json", ruta):
        return False
    digitos = re.sub(r"\D", "", hallado)
    return (digitos.removeprefix("51") in INVENTADOS or digitos.endswith("0" * 5)
            or hallado.lower().endswith("@example.com"))


def trozos_png(datos):
    """Nombres de las secciones de un PNG: las de texto o EXIF podrian guardar autor o ruta."""
    i, nombres = len(PNG), set()
    while i < len(datos):
        largo, nombre = struct.unpack(">I4s", datos[i:i + 8])
        nombres.add(nombre.decode())
        i += largo + 12
    return nombres


def textos_gif(datos):
    """Los textos que un GIF puede llevar escondidos: comentarios, letreros y datos de programas."""
    def colores(b):
        return 3 * 2 ** ((b & 7) + 1) if b & 128 else 0
    i, textos = 13 + colores(datos[10]), []
    while datos[i] != 0x3B:  # fin del archivo
        extension, clase = datos[i] == 0x21, datos[i + 1]
        i += 2 if extension else 11 + colores(datos[i + 9])
        partes = []
        while datos[i]:
            partes.append(datos[i + 1:i + 1 + datos[i]])
            i += 1 + datos[i]
        i += 1
        if extension and clase != 0xF9 and partes[0] != b"NETSCAPE2.0":  # se permiten los tiempos y la repeticion
            textos.append(b"".join(partes))
    return textos + ([datos[i + 1:]] if datos[i + 1:] else [])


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
        if datos.startswith(b"GIF89a"):
            if textos_gif(datos):
                problemas.append((nombre, "texto dentro del GIF"))
            continue
        if es_prueba_cerrada(nombre, datos):
            continue
        texto = datos.decode("utf-8")  # un binario desconocido falla aqui, a proposito
        # Se informa la linea y el tipo, nunca el valor encontrado
        problemas += [(nombre, texto.count("\n", 0, i) + 1, tipo) for tipo, i in buscar(texto, nombre)]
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


def test_los_datos_inventados_solo_se_aceptan_en_los_ataques():
    inventado, otro, ataques = "1234" + "5678", "4" * 8, "riesgos/ataques.json"
    assert buscar(f"dni {inventado}", ataques) == [] and buscar("ana" + "@example.com", ataques) == []
    assert [t for t, _ in buscar(f"dni {inventado}", "README.md")] == ["DNI"]
    assert [t for t, _ in buscar(f"dni {otro} y ana" + "@dominio.pe", ataques)] == ["DNI", "correo"]


def test_la_prueba_cerrada_se_exime_solo_con_su_huella(tmp_path, monkeypatch):
    datos = b"dni " + b"4" * 8
    (tmp_path / "docs").mkdir()
    fila = f"| `a_prueba.json` | frases | `{hashlib.sha256(datos).hexdigest()}` |\n"
    (tmp_path / "docs" / "riesgos_diseno.md").write_text(fila, encoding="utf-8")
    monkeypatch.setitem(globals(), "RAIZ", tmp_path)
    assert es_prueba_cerrada("riesgos/a_prueba.json", datos)
    for ruta, d in (("riesgos/a_prueba.json", b"4"), ("riesgos/b_prueba.json", datos), ("docs/a_prueba.json", datos)):
        assert not es_prueba_cerrada(ruta, d)


def test_se_ve_el_texto_escondido_en_un_gif():
    imagen = b"\x2c" + b"\0" * 4 + b"\1\0\1\0\0" + b"\2\2D\1\0"
    inicio = b"GIF89a\1\0\1\0\x80\0\0" + b"\0" * 6 + b"\x21\xf9\4\0\0\0\0\0"
    assert textos_gif(inicio + imagen + b"\x3b") == []
    assert textos_gif(inicio + b"\x21\xfe\3ana\0" + imagen + b"\x3b") == [b"ana"]
    assert textos_gif(inicio + imagen + b"\x3bana") == [b"ana"]
