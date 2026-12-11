"""Aquí miro en qué parte del CV está cada cosa: nombrar Java no es lo mismo que haber trabajado con Java."""

import re
from dataclasses import dataclass, field

from .dates import buscar_periodos
from .text_utils import dividir_secciones, limpiar_palabras, normalizar, unificar_espacios

# Solo estas secciones demuestran algo. Las demás (titular, perfil, habilidades...) solo lo mencionan.
DEMUESTRAN = ("experiencia", "proyectos")

NOMBRE_SECCION = {
    "inicio": "la cabecera", "perfil": "el perfil", "experiencia": "Experiencia", "proyectos": "Proyectos",
    "habilidades": "Habilidades", "formacion": "Formación", "otras": "otros apartados",
}

VINETA = re.compile(r"^\s*[-–—*•·▪►✓✔○●]\s*")


def lineas_por_seccion(texto_cv):
    """Las líneas del CV por sección, uniendo las que el PDF corta a mitad de frase."""
    resultado = {}
    for seccion, texto in dividir_secciones(texto_cv).items():
        lineas = []
        for linea in filter(None, map(unificar_espacios, texto.splitlines())):
            # En la cabecera no uno nada: ahí van sueltos el titular, el correo y el teléfono.
            if lineas and linea[0].islower() and seccion != "inicio":
                lineas[-1] += " " + linea
            else:
                lineas.append(linea)
        resultado[seccion] = [VINETA.sub("", linea) for linea in lineas]
    return resultado


def citar(linea, forma="", maximo=110):
    """Pone la línea entre comillas y la recorta si es muy larga.

    Si digo qué forma busco ("Scrum"), me quedo con la frase que la contiene y recorto alrededor de ella.
    """
    linea = next((frase for frase in re.split(r"(?<=[.;])\s+", linea) if forma and forma in frase), linea).rstrip(".;")
    inicio = max(0, linea.find(forma) - maximo // 2) if len(linea) > maximo else 0
    if inicio:
        inicio = min(linea.find(" ", inicio) + 1, linea.find(forma))  # no corto palabras por la mitad
    trozo = linea[inicio:]
    if len(trozo) > maximo:
        trozo = trozo[:maximo].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return f"«{'…' if inicio else ''}{trozo}»"


def buscar_linea(apariciones, lineas):
    """La cita de la primera aparición de una habilidad. Las de experiencia vienen delante."""
    seccion, forma = apariciones[0]
    return citar(next((linea for linea in lineas[seccion] if forma in linea), forma), forma)


# --- La línea más parecida ---------------------------------------------------------------------

DICEN_POCO = {"experiencia", "proyecto", "proyectos", "trabajo", "trabajando", "capacidad", "experience"}


def _raices(texto):
    """Me quedo con el principio de cada palabra: "documentar" y "documentación" empiezan igual."""
    return {p.rstrip("s")[:7] for p in limpiar_palabras(texto) if len(p) > 3 and p not in DICEN_POCO}


def linea_parecida(frase, lineas):
    """Devuelve (línea del CV más parecida a la frase, si es una prueba clara).

    Primero miro la experiencia y los proyectos; el resto solo si ahí no hay nada. Pido dos palabras en
    común para enseñarla, y para darla por clara, tres y que sean al menos la mitad de la frase.
    """
    buscadas = _raices(frase)
    for grupo in (DEMUESTRAN, ("perfil", "habilidades", "otras")):
        candidatas = [(len(buscadas & _raices(linea)), linea) for s in grupo for linea in lineas.get(s, [])]
        comunes, linea = max(candidatas, key=lambda c: c[0], default=(0, None))
        if comunes >= 2:
            return linea, grupo == DEMUESTRAN and comunes >= 3 and comunes >= len(buscadas) / 2
    return None, False


# --- Puestos del CV ----------------------------------------------------------------------------

@dataclass
class Puesto:
    lineas: list  # la línea de las fechas y las de al lado, que es donde va el nombre del puesto
    periodos: list = field(default_factory=list)

    @property
    def practicas(self):
        return bool(re.search(r"\b(practicas|becari[oa]|beca|intern|internship|trainee)\b",
                              normalizar(" ".join(self.lineas))))


def _puede_ser_titulo(linea):
    return bool(linea) and linea[0].isupper() and len(linea.split()) <= 12 and not linea.endswith(".")


def buscar_puestos(texto_cv, hoy=None):
    """Busca los puestos de la sección de experiencia. Me guío por las fechas."""
    lineas = [x.strip() for x in dividir_secciones(texto_cv).get("experiencia", "").splitlines() if x.strip()]
    con_fecha = [buscar_periodos(linea, hoy) for linea in lineas]
    puestos = []
    for i, periodos in enumerate(con_fecha):
        if not periodos:
            continue
        # El puesto puede estar en la línea de las fechas, en la de antes o en la de después.
        cerca = [lineas[i]]
        for j in (i - 1, i + 1):
            if 0 <= j < len(lineas) and not con_fecha[j] and _puede_ser_titulo(lineas[j]):
                cerca.append(lineas[j])
        puestos.append(Puesto(cerca, periodos))
    return puestos


def entradas_sin_fecha(texto_cv, hoy=None):
    """Líneas con la misma forma que los puestos («Puesto · Empresa») pero sin fechas."""
    lineas = [x.strip() for x in dividir_secciones(texto_cv).get("experiencia", "").splitlines() if x.strip()]
    con_fecha = [bool(buscar_periodos(linea, hoy)) for linea in lineas]
    separador = re.compile(r"\s([·|•–—-])\s")
    usados = {s for linea, fecha in zip(lineas, con_fecha) if fecha
              for s in separador.findall(separador_sin_fechas(linea))}
    sueltas = []
    for i, linea in enumerate(lineas):
        if con_fecha[i] or not _puede_ser_titulo(linea) or not usados & set(separador.findall(linea)):
            continue
        siguiente_con_fecha = i + 1 < len(lineas) and con_fecha[i + 1]
        if not siguiente_con_fecha and not re.search(r"\b(19|20)\d{2}\b", linea):
            sueltas.append(linea)
    return sueltas


def separador_sin_fechas(linea):
    """Quita «03/2021 - 06/2023» para que su guion no parezca un separador."""
    return re.sub(r"\S*\d{4}\s*[-–—]\s*\S+", " ", linea)


# Para comparar puestos en español e inglés, y en masculino y femenino.
IGUALES = {
    "analyst": "analista", "data": "datos", "developer": "desarrollador", "programador": "desarrollador",
    "programadora": "desarrollador", "desarrolladora": "desarrollador", "functional": "funcional",
    "engineer": "ingeniero", "ingeniera": "ingeniero", "consultant": "consultor", "consultora": "consultor",
    "technician": "tecnico", "tecnica": "tecnico", "administrativa": "administrativo", "designer": "disenador",
    "disenadora": "disenador", "manager": "jefe", "jefa": "jefe", "business": "negocio", "project": "proyecto", "proyectos": "proyecto",
}
NO_CUENTAN = {"junior", "senior", "jr", "sr", "or", "similar"}


SIGLAS_PUESTO = {"BA": "Business Analyst", "PO": "Product Owner", "PM": "Project Manager"}


def _palabras_puesto(texto):
    for sigla, entero in SIGLAS_PUESTO.items():
        texto = re.sub(rf"\b{sigla}\b", entero, texto)
    return {IGUALES.get(p, p) for p in limpiar_palabras(texto) if p not in NO_CUENTAN}


def es_el_puesto(pedido, texto):
    """¿Aparecen en el texto todas las palabras del puesto? "Data Analyst" = "Analista de datos"."""
    palabras = _palabras_puesto(pedido)
    return bool(palabras) and palabras <= _palabras_puesto(texto)
