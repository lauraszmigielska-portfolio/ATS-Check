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
        "experiencia relevante", "experiencia y practicas", "practicas", "practicas profesionales",
    ],
    "formacion": [
        "formacion", "formacion academica", "educacion", "estudios", "education", "academic background",
        "formacion y certificaciones", "educacion y formacion", "formacion reglada",
    ],
    "habilidades": [
        "habilidades", "competencias", "aptitudes", "skills", "technical skills", "key skills",
        "habilidades tecnicas", "competencias tecnicas", "conocimientos", "conocimientos tecnicos",
        "conocimientos informaticos", "herramientas", "tecnologias", "habilidades y competencias",
        "habilidades y herramientas", "competencias digitales", "competencias profesionales",
        "habilidades personales", "competencias personales", "soft skills",
    ],
    "perfil": [
        "perfil", "perfil profesional", "resumen", "resumen profesional", "sobre mi", "extracto",
        "objetivo", "profile", "summary", "about me",
    ],
    "proyectos": ["proyectos", "projects", "proyectos personales", "personal projects", "proyectos destacados"],
    "otras": [
        "idiomas", "languages", "certificaciones", "certifications", "cursos", "cursos y certificaciones",
        "formacion complementaria", "voluntariado", "volunteering", "intereses", "aficiones", "interests",
        "datos personales", "contacto", "contact", "datos de interes", "otros datos", "referencias",
        "publicaciones", "logros", "premios", "informacion adicional",
    ],
}


TITULO_A_SECCION = {t: seccion for seccion, titulos in TITULOS_CV.items() for t in titulos}


def _solo_letras(linea):
    return " ".join(re.findall(r"[a-z]+", normalizar(linea)))


def titulo_combinado(linea):
    """"Competencias, idiomas y certificaciones" -> ["competencias", "idiomas", "certificaciones"].

    Devuelve una lista vacía si la línea no es un título que mezcla varias secciones.
    """
    if _solo_letras(linea) in TITULO_A_SECCION or len(linea.split()) > 8:
        return []
    partes = [_solo_letras(p) for p in re.split(r"[,/&+|·]| [ye] | and ", normalizar(linea)) if _solo_letras(p)]
    return partes if len(partes) > 1 and all(p in TITULO_A_SECCION for p in partes) else []


def _seccion_del_titulo(linea):
    """La sección que abre esta línea del CV, o None si no es un título."""
    titulo = _solo_letras(linea)
    if titulo in TITULO_A_SECCION:
        return TITULO_A_SECCION[titulo]
    # En un título combinado me quedo con la sección principal que nombre.
    mezcla = [TITULO_A_SECCION[p] for p in titulo_combinado(linea)]
    return next((s for s in ("experiencia", "habilidades", "formacion") if s in mezcla), mezcla[0] if mezcla else None)


def dividir_secciones(texto):
    """Reparte el texto del CV por secciones.

    Devuelve un diccionario como {"inicio": "...", "experiencia": "...", "formacion": "..."}.
    Solo cuento como título una línea que contiene el título y nada más.
    """
    secciones = {"inicio": []}
    actual = "inicio"
    for linea in texto.splitlines():
        nueva = _seccion_del_titulo(linea)
        if nueva:
            actual = nueva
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
    (REQUISITO, r"requisitos?|imprescindibles?|requerid\w+|se requieren?|obligatori\w+|indispensables?|necesari\w+|"
                r"requirements?|required|must have|minimo|al menos|at least|"
                r"que buscamos|que pedimos|que necesit\w+|que esperamos|"
                r"perfil buscado|tu perfil|qualifications"),
    (IGNORAR, r"(?:te )?ofrecemos|se ofrece|beneficios|condiciones|benefits|we offer|what we offer|"
              r"sobre nosotros|quienes somos|sobre la empresa|about us|who we are"),
    (GENERAL, r"funciones|responsabilidades|tareas|descripcion|responsibilities|que haras|"
              r"tu mision|the role|what you will do"),
]

# Dentro de una frase soy más estricta que en un título: "documentar requisitos" es una tarea, no un requisito.
MARCAS_FRASE = [
    MARCAS_OFERTA[0],
    (REQUISITO, r"imprescindibles?|requerid[oa]s?|se requieren?|obligatori[oa]s?|indispensables?|es necesari[oa]|"
                r"must have|required|minimo \d+ anos?|al menos \d+ anos?|at least \d+ years?"),
]

# Títulos que abren los requisitos solo si ocupan toda la línea ("Conocimientos técnicos").
TITULO_REQUISITOS = re.compile(
    r"(?:(?:tu|el|your) )?(?:perfil|conocimientos|habilidades|competencias|aptitudes|skills|estudios|experiencia|idiomas?)"
    r"(?: (?:minim[oa]s?|requerid[oa]s?|necesari[oa]s?|tecnic[oa]s|profesionales|personales|y (?:experiencia|competencias|habilidades|aptitudes)))?"
)
# "Experiencia: entre 3 y 8 años" es un requisito aunque esté dentro de "Condiciones".
DATO_REQUISITO = re.compile(
    r"(?:experiencia|idiomas?|estudios|titulacion|experience|languages?|education)"
    r"(?: (?:minim[oa]s?|requerid[oa]s?|laboral|profesional))?\s*:\s*\S"
)
# Frases que piden algo aunque la oferta no tenga un título de "Requisitos".
PIDE_ALGO = re.compile(
    r"\b(?:experiencia (?:previa |demostrable |minima )?(?:en|con|como)|(?:conocimientos?|dominio|manejo) (?:de|en|sobre)|"
    r"experience (?:in|with|as|working)|years of experience|knowledge of)\b"
)
# Así suele empezar la presentación de la empresa. "We are looking for..." no: ahí ya está pidiendo.
HABLA_LA_EMPRESA = re.compile(
    r"(?:en [^,.]{1,40},? )?(?:somos|nos comprometemos|we are(?! (?:looking|searching|seeking|hiring)))\b"
)

# Títulos que ocupan la línea entera. Los busco después de quitar signos y de abrir "you'll" en "you will".
_req = r"(?:requirements|qualifications|skills|experience|criteria|knowledge|competencies)"
TITULOS_OFERTA = [
    (DESEABLE, r"nice to haves?|good to have|bonus(?: points| skills)?|pluses|"
               rf"(?:preferred|additional|desired|desirable)(?: {_req})?(?: and {_req})?|(?:it )?would be a plus|"
               r"(?:lo )?que (?:te hara destacar|suma(?: puntos)?)|puntos extra"),
    (GENERAL, r"(?:about )?(?:the |this |your |tu |el )?(?:role|job|position|opportunity|puesto|rol|mission|mision)"
              r"(?: (?:overview|description|summary|purpose))?|"
              r"(?:your |the |key |main |core |primary )*(?:responsibilities|duties|tasks|activities)(?: and \w+)?|"
              r"what (?:you will|will you) (?:do|be doing)(?: .*)?|your (?:day to day|impact)|day to day|"
              r"que (?:vas a hacer|haras)(?: .*)?|(?:cual|cuales) (?:es|sera|son|seran) tus? .*|tu dia a dia|"
              r"tus (?:funciones|retos|responsabilidades)"),
    (REQUISITO, r"(?:what|who) (?:are we|we are) looking for|what we (?:need|expect|look for)(?: .*)?|"
                r"who (?:you are|are you)|about you|you (?:have|bring|are)|"
                r"what (?:you|do you|you will|will you) (?:need|bring|have|should have)(?: .*)?|"
                rf"(?:your |the |our |key |minimum |basic |required |technical |essential |core |professional )*{_req}"
                rf"(?: (?:and|or) {_req})*(?: (?:required|needed))?|your (?:profile|background)|"
                r"(?:the |our )?(?:ideal |successful )?candidate(?: profile)?|must haves?|"
                r"(?:lo )?que (?:necesitas|buscamos|pedimos|esperamos|traes|debes tener|te pedimos)(?: .*)?|"
                r"(?:a )?quien (?:eres|buscamos)|como eres|eres tu si.*"),
    (IGNORAR, r"who we are|our (?:company|team|culture|values|story)|what we (?:can )?offer(?: .*)?|"
              r"what is in it for you|why (?:join )?(?:us|[\w ]{2,25})|compensation(?: and \w+)?|how to apply|"
              r"(?:our |your |the |employee )*(?:perks|benefits)(?: and \w+)?|equal opportunit.*|"
              r"que (?:te )?(?:podemos )?ofrec\w+(?: .*)?|(?:nuestros|tus) beneficios|por que .*|"
              r"sobre (?:la |nuestra )?(?:empresa|compania)|about (?:us|the company|the team|[\w.]+(?: [\w.]+)?)"),
]
CONTRACCIONES = [(r"\b(you|we|they)'ll\b", r"\1 will"), (r"\b(you|we|they)'re\b", r"\1 are"),
                 (r"\b(what|who|it)'s\b", r"\1 is"), (r"\b(you|we)'ve\b", r"\1 have")]


def _marca(texto, marcas=MARCAS_OFERTA):
    for seccion, patron in marcas:
        if re.search(rf"\b(?:{patron})\b", texto):
            return seccion
    return None


def _titulo_completo(linea):
    """La sección que abre un título que ocupa toda la línea: "What You'll Do" -> general."""
    limpia = re.sub(r"[’‘`´]", "'", linea)
    limpia = normalizar(limpia).replace("&", " and ")
    for contraida, entera in CONTRACCIONES:
        limpia = re.sub(contraida, entera, limpia)
    if len(limpia.split()) > 9 or limpia.rstrip().endswith((".", ",", ";")):
        return None
    limpia = " ".join(re.findall(r"[a-z0-9.]+", limpia))
    return next((seccion for seccion, patron in TITULOS_OFERTA if re.fullmatch(patron, limpia)), None)


def _titulo_oferta(linea):
    """Si la línea es (o empieza por) un título, devuelve la sección que abre. Si no, None."""
    limpia = normalizar(linea).strip(" -*•#¿?¡!_")
    # "Experience: 3 years" es un dato suelto, no el título de una lista.
    completo = None if DATO_REQUISITO.match(limpia) else _titulo_completo(linea.split(":")[0])
    if completo:
        return completo
    if ":" in limpia:
        antes = limpia.split(":")[0]
        return _marca(antes) if len(antes.split()) <= 8 else None
    # Sin dos puntos solo lo acepto si el título es casi toda la línea ("Qué ofrecemos").
    for seccion, patron in MARCAS_OFERTA:
        extra = r"(?: (?:minimos?|del puesto|principales|tecnicos|deseables?|laborales))?"
        if re.fullmatch(rf"(?:(?:lo|tus|your|the|se|es) )?(?:que )?(?:{patron}){extra}", limpia):
            return seccion
    return REQUISITO if TITULO_REQUISITOS.fullmatch(limpia) else None


def es_titulo(frase):
    """True si la frase solo es un título, sin nada detrás de los dos puntos."""
    return bool(_titulo_oferta(frase)) and not frase.partition(":")[2].strip()


def quitar_titulo(frase):
    """"Requisitos: Python" -> "Python". Si la frase es solo un título, devuelve ""."""
    if frase.rstrip().endswith(":"):
        return ""
    if _titulo_oferta(frase):
        return frase.partition(":")[2].strip()
    return frase.strip(" -–—*•·▪►✓✔\t")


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
    # Si la oferta tiene su lista de requisitos, me fío de ella y no busco más en la descripción.
    tiene_lista = any(_titulo_oferta(linea) == REQUISITO for linea in lineas if linea)
    for linea in filter(None, lineas):
        actual = _titulo_oferta(linea) or actual
        # Si después de los requisitos la empresa se presenta, ahí ya no se pide nada.
        if actual in (REQUISITO, DESEABLE) and HABLA_LA_EMPRESA.match(normalizar(linea)):
            actual = IGNORAR
            # La línea de antes suele ser el nombre de la empresa, haciendo de título.
            if resultado and len(resultado[-1][0].split()) <= 4 and re.match(r"[^\W\d_].*\w$", resultado[-1][0]):
                resultado[-1] = (resultado[-1][0], IGNORAR)
        for frase in re.split(r"(?<=[.;!?])\s+", linea):
            # Marco "Se valorará Docker" como deseable aunque esté dentro de los requisitos.
            propia = None if actual == IGNORAR else _marca(normalizar(frase), MARCAS_FRASE)
            limpia = normalizar(frase).strip(" -*•")
            if actual == IGNORAR and DATO_REQUISITO.match(limpia):
                propia = REQUISITO
            elif (
                actual == GENERAL and not propia and not tiene_lista
                and PIDE_ALGO.search(limpia) and not HABLA_LA_EMPRESA.match(limpia)
            ):
                propia = REQUISITO
            resultado.append((frase, propia or actual))
    return _rescatar(resultado)


def _rescatar(frases):
    """Mi red de seguridad: si he ignorado casi toda la oferta, es que no he entendido sus títulos.

    Entonces prefiero leerla entera, aunque se cuele algo de la empresa, a no leer nada.
    """
    if any(seccion in (REQUISITO, DESEABLE) for _, seccion in frases):
        return frases
    ignoradas = sum(len(frase.split()) for frase, seccion in frases if seccion == IGNORAR)
    if ignoradas < 0.6 * sum(len(frase.split()) for frase, _ in frases):
        return frases
    return [
        (frase, REQUISITO if PIDE_ALGO.search(normalizar(frase)) and not HABLA_LA_EMPRESA.match(normalizar(frase))
         else GENERAL if seccion == IGNORAR else seccion)
        for frase, seccion in frases
    ]
