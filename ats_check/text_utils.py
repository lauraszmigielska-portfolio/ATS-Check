"""Funciones de texto que reutilizo en los demás módulos: limpiar, separar palabras y secciones."""

import re
import unicodedata

# Palabras vacías que quito porque no dicen nada del puesto (español e inglés).
PALABRAS_VACIAS = set(
    """
    a al algo ante antes como con contra cual cuando de del desde donde dos e el ella ellos en entre era
    es esa ese eso esta estas este esto estos fue ha han hasta hay la las le les lo los mas me mi mis
    muy nada ni no nos nosotros nuestra nuestras nuestro nuestros o os otra otro otros para pero por
    porque que quien se sea ser si sin sobre son su sus tambien te tener tiene toda todas todo todos tu
    tus un una unas uno unos y ya yo vas
    about all an and any are as at be been but by can do for from has have if in into is it its more
    no not of on or our out over per so such than that the their them they this to up us was we what
    when which who will with within you your
    """.split()
)


def unificar_espacios(texto):
    """Deja un solo espacio entre palabras y arregla caracteres unidos típicos de los PDF (ﬁ -> fi)."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", texto)).strip()


def quitar_tildes(texto):
    """'Gestión' -> 'Gestion'. También convierte la ñ en n."""
    separado = unicodedata.normalize("NFD", texto)
    return "".join(letra for letra in separado if unicodedata.category(letra) != "Mn")


def normalizar(texto):
    """Minúsculas, sin tildes y con todos los guiones iguales. Conserva los saltos de línea."""
    texto = quitar_tildes(unicodedata.normalize("NFKC", texto)).lower()
    texto = re.sub(r"[‐‑‒–—−]", "-", texto)
    return re.sub(r"[^\S\n]+", " ", texto)


def limpiar_palabras(texto):
    """Devuelve la lista de palabras del texto, limpia y sin palabras vacías."""
    palabras = re.findall(r"[a-z][a-z0-9+#]*", normalizar(texto))
    return [p for p in palabras if len(p) > 1 and p not in PALABRAS_VACIAS]


# --- Secciones del CV -------------------------------------------------------------------------

TITULOS_CV = {
    "experiencia": [
        "experiencia", "experiencia profesional", "experiencia laboral", "experience",
        "work experience", "professional experience", "employment history", "trayectoria profesional",
    ],
    "formacion": [
        "formacion", "formacion academica", "educacion", "estudios", "education", "academic background",
        "formacion y certificaciones", "educacion y formacion", "formacion reglada",
    ],
    "habilidades": [
        "habilidades", "competencias", "aptitudes", "skills", "technical skills", "key skills",
        "habilidades tecnicas", "competencias tecnicas", "conocimientos", "conocimientos tecnicos",
        "conocimientos informaticos", "herramientas", "tecnologias", "habilidades y competencias",
        "habilidades y herramientas", "competencias digitales",
    ],
    "otras": [
        "perfil", "perfil profesional", "resumen", "resumen profesional", "sobre mi", "extracto",
        "objetivo", "profile", "summary", "about me", "idiomas", "languages", "proyectos", "projects",
        "proyectos personales", "certificaciones", "certifications", "cursos", "cursos y certificaciones",
        "formacion complementaria", "voluntariado", "volunteering", "intereses", "aficiones", "interests",
        "datos personales", "contacto", "contact", "datos de interes", "otros datos", "referencias",
        "publicaciones", "logros", "premios", "informacion adicional",
    ],
}


def dividir_secciones(texto):
    """Reparte el texto del CV por secciones.

    Devuelve un diccionario como {"inicio": "...", "experiencia": "...", "formacion": "..."}.
    Solo cuento como título una línea que contiene el título y nada más.
    """
    titulo_a_seccion = {t: seccion for seccion, titulos in TITULOS_CV.items() for t in titulos}
    secciones = {"inicio": []}
    actual = "inicio"
    for linea in texto.splitlines():
        posible_titulo = " ".join(re.findall(r"[a-z]+", normalizar(linea)))
        if posible_titulo in titulo_a_seccion:
            actual = titulo_a_seccion[posible_titulo]
            secciones.setdefault(actual, [])
        else:
            secciones[actual].append(linea)
    return {nombre: "\n".join(lineas) for nombre, lineas in secciones.items()}


# --- Secciones de la oferta -------------------------------------------------------------------

REQUISITO, DESEABLE, GENERAL, IGNORAR = "requisito", "deseable", "general", "ignorar"

# El orden importa: "requisitos deseables" debe salir como deseable.
MARCAS_OFERTA = [
    (DESEABLE, r"desea\w+|valora\w+|nice to have|preferi\w+|preferred|bonus|opcional\w*|is a plus|"
               r"a plus|es un plus|sera un plus|nos encantaria"),
    (REQUISITO, r"requisitos?|imprescindibles?|requerid\w+|obligatori\w+|indispensables?|necesari\w+|"
                r"requirements?|required|must have|minimo|al menos|at least|"
                r"que buscamos|que pedimos|que necesit\w+|que esperamos|"
                r"perfil buscado|tu perfil|qualifications"),
    (IGNORAR, r"ofrecemos|se ofrece|beneficios|condiciones|benefits|we offer|what we offer|"
              r"sobre nosotros|quienes somos|sobre la empresa|about us|who we are"),
    (GENERAL, r"funciones|responsabilidades|tareas|descripcion|responsibilities|que haras|"
              r"tu mision|the role|what you will do"),
]


def _marca(texto, solo=None):
    for seccion, patron in MARCAS_OFERTA:
        if (solo is None or seccion in solo) and re.search(rf"\b(?:{patron})\b", texto):
            return seccion
    return None


def _titulo_oferta(linea):
    """Si la línea es (o empieza por) un título, devuelve la sección que abre. Si no, None."""
    limpia = normalizar(linea).strip(" -*•#¿?¡!_")
    if ":" in limpia:
        antes = limpia.split(":")[0]
        return _marca(antes) if len(antes.split()) <= 8 else None
    # Sin dos puntos solo lo acepto si el título es casi toda la línea ("Qué ofrecemos").
    for seccion, patron in MARCAS_OFERTA:
        extra = r"(?: (?:minimos?|del puesto|principales|tecnicos|deseables?|laborales))?"
        if re.fullmatch(rf"(?:(?:lo|tus|your|the|se|es) )?(?:que )?(?:{patron}){extra}", limpia):
            return seccion
    return None


def dividir_oferta(texto):
    """Parte la oferta en frases y marca si cada una es requisito, deseable, general o a ignorar."""
    # Uno las líneas que se cortan a mitad de frase al copiar y pegar la oferta.
    lineas = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea:
            lineas.append("")
        elif (
            lineas and lineas[-1] and lineas[-1][-1] not in ".:;!?"
            and linea[0].islower()
            and not _titulo_oferta(linea) and not _titulo_oferta(lineas[-1])
        ):
            lineas[-1] += " " + linea
        else:
            lineas.append(linea)

    resultado = []
    actual = GENERAL
    for linea in filter(None, lineas):
        actual = _titulo_oferta(linea) or actual
        for frase in re.split(r"(?<=[.;!?])\s+", linea):
            # Marco "Se valorará Docker" como deseable aunque esté dentro de los requisitos.
            propia = None if actual == IGNORAR else _marca(normalizar(frase), solo=(DESEABLE, REQUISITO))
            resultado.append((frase, propia or actual))
    return resultado
