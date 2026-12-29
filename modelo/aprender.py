"""Variables permitidas, matriz y los dos modelos. No decide nada: eso lo hace modelo/05_elegir.py."""
import os

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
import lightgbm as lgb
import numpy as np
from reglas import ENTRENA, RESUELTA, VALIDA, aprende, entre
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SEMILLA = 7
SUAVE = 20  # casos "prestados" de la tasa general

# "tiene_proyecto" estuvo en la primera corrida. Se quito: hay dudas de si cambia despues, y sin el valida igual.
# LISTA PERMITIDA. La consulta solo ve estas columnas: nombrar otra (estado, participantes propios...) da error.
PERMITIDAS = {
    "aviso": ("categoria", "procedimiento", "rubro", "departamento", "tipo_entidad", "numero", "n_items",
              "dias_consulta"),
    "historial": ("entidad_n", "entidad_desiertas", "rubro_n", "rubro_desiertas", "clase_n", "clase_desiertas",
                  "provincia_n", "provincia_desiertas", "rubro_ganadores", "rubro_participantes", "rubro_recientes",
                  "anterior_dias", "anterior_participantes", "tasa_general"),
}


def relativa(grupo):
    """Tasa previa del grupo, suavizada, MENOS la tasa general del mismo dia: dice si esta por encima o por debajo.

    La tasa general cambia con el tiempo (la ley de 2025 la subio). Sin restarla, el modelo confundia ese cambio con
    mas riesgo y lo exageraba. Se decidio despues de ver la validacion y antes de abrir la prueba.
    """
    return f"({grupo}_desiertas + {SUAVE} * tasa_general) / ({grupo}_n + {SUAVE}) - tasa_general"


CATEGORIAS = ("categoria", "procedimiento", "rubro", "departamento", "tipo_entidad")
# Los conteos van en logaritmo: pasar de 1 a 10 casos importa mas que pasar de 101 a 110
NUMEROS = {
    "aviso": {"numero": "least(numero, 4)", "items": "ln(n_items)",
              "consulta": "greatest(0, least(dias_consulta, 60))"},
    "historial": {**{f"tasa_{g}": relativa(g) for g in ("entidad", "rubro", "clase", "provincia")},
                  **{f"casos_{g}": f"ln(1 + {g}_n)" for g in ("entidad", "rubro", "clase", "provincia")},
                  "ganadores": "ln(1 + rubro_ganadores)", "participantes": "ln(1 + rubro_participantes)",
                  "recientes": "ln(1 + rubro_recientes)", "anterior_dias": "ln(1 + anterior_dias)",
                  "anterior_participantes": "ln(1 + anterior_participantes)"},
}
GRUPOS = {"A": ("aviso",), "A+B": ("aviso", "historial"), "A+B+C": ("aviso", "historial", "texto")}

# GRILLA, escrita antes de la primera corrida.
GRILLA = {
    "Regresión logística": [{"alpha": x} for x in (30, 3, 0.3)],
    "LightGBM": [{"num_leaves": h, "n_estimators": a} for h in (7, 31) for a in (150, 400)],
}


def leer(con, filtro, sin=()):
    """Lee las filas de un periodo. `sin` quita variables, para medir cuanto aportan."""
    columnas = [c for g in PERMITIDAS.values() for c in g]
    calculos = {n: x for g in NUMEROS.values() for n, x in g.items()}
    filas = con.execute(f"""
        WITH fila AS (SELECT id, id_entidad, (estado = 'desierta')::INT AS y FROM variables WHERE {filtro}),
        permitida AS (SELECT id, {", ".join(columnas)} FROM variables),
        x AS (SELECT id, {", ".join(CATEGORIAS)}, {", ".join(f"{x} AS {n}" for n, x in calculos.items())} FROM permitida)
        SELECT fila.*, coalesce(t.objeto, ''), x.* EXCLUDE (id)
        FROM fila JOIN x USING (id) LEFT JOIN texto t ON t.ocid = fila.id ORDER BY fila.id""").fetchall()
    c = len(CATEGORIAS)
    valores = np.array([f[4 + c:] for f in filas], dtype=float)
    return {"id": [f[0] for f in filas], "entidad": [f[1] for f in filas], "y": np.array([f[2] for f in filas]),
            "texto": [f[3] for f in filas], "categorias": np.array([f[4:4 + c] for f in filas], dtype=object),
            **{n: valores[:, i] for i, n in enumerate(calculos) if n not in sin}}


class Matriz:
    """Convierte las filas en numeros. Todo lo que aprende (categorias, escalas, palabras) sale de entrenamiento."""

    def __init__(self, datos, grupos):
        self.numeros = [n for g in grupos if g in NUMEROS for n in NUMEROS[g] if n in datos]
        self.vacios = [n for n in self.numeros if np.isnan(datos[n]).any()]
        # Las categorias con menos de 30 casos se juntan en una sola
        self.categorias = OneHotEncoder(min_frequency=30, handle_unknown="infrequent_if_exist").fit(datos["categorias"])
        self.escala = StandardScaler().fit(self._numeros(datos))
        self.palabras = self.temas = None
        if "texto" in grupos:
            self.palabras = TfidfVectorizer(strip_accents="unicode", token_pattern=r"(?u)\b[^\W\d_]{3,}\b", min_df=30,
                                            max_df=0.5, ngram_range=(1, 2), sublinear_tf=True).fit(datos["texto"])
            self.temas = TruncatedSVD(50, random_state=SEMILLA).fit(self.palabras.transform(datos["texto"]))

    def _numeros(self, datos):
        faltan = [np.isnan(datos[n]).astype(float) for n in self.vacios]  # que no exista tambien informa
        return np.column_stack([np.nan_to_num(datos[n]) for n in self.numeros] + faltan)

    def nombres(self):
        n = [*self.categorias.get_feature_names_out(CATEGORIAS), *self.numeros, *(f"falta_{v}" for v in self.vacios)]
        return n + (list(self.palabras.get_feature_names_out()) if self.palabras else [])

    def __call__(self, datos, resumir_texto):
        partes = [self.categorias.transform(datos["categorias"]), self.escala.transform(self._numeros(datos))]
        if self.palabras:
            t = self.palabras.transform(datos["texto"])
            partes.append(self.temas.transform(t) if resumir_texto else t)  # LightGBM recibe 50 temas, no palabras
        return sparse.hstack(partes, format="csr")


def crear(modelo, ajuste):
    """Sin pesos de clase: los pesos inflan el riesgo y rompen la calibracion."""
    if modelo == "LightGBM":
        return lgb.LGBMClassifier(learning_rate=0.03, min_child_samples=100, colsample_bytree=0.5, reg_lambda=10,
                                  random_state=SEMILLA, deterministic=True, force_row_wise=True, n_jobs=4, verbose=-1,
                                  **ajuste)
    return LogisticRegression(max_iter=3000, **ajuste)


def entrenar(modelo, ajuste, grupo, datos, matriz=None):
    """Devuelve una funcion que da el riesgo de otras filas, el modelo y su matriz."""
    matriz = matriz or Matriz(datos, GRUPOS[grupo])
    arbol = modelo == "LightGBM"
    ajustado = crear(modelo, ajuste).fit(matriz(datos, arbol), datos["y"])
    return (lambda otros: ajustado.predict_proba(matriz(otros, arbol))[:, 1]), ajustado, matriz


def periodos(con, entrena=ENTRENA, evalua=VALIDA, sin=()):
    return leer(con, aprende(entrena, evalua), sin), leer(con, f"{entre(evalua)} AND {RESUELTA}", sin)


def como_filas(riesgo, datos):
    return np.column_stack([riesgo, datos["y"], np.ones(len(riesgo))])
