"""Aquí compruebo los requisitos de la oferta: años, idiomas, titulación y lo que pide cada línea."""

import re
from dataclasses import dataclass

from .dates import buscar_periodos, sumar_anios
from .evidence import (
    DEMUESTRAN, NOMBRE_SECCION, buscar_linea, buscar_puestos, citar, es_el_puesto, linea_parecida, lineas_por_seccion,
)
from .keywords import (
    PERSONALES, apariciones_en_cv, buscar_grupos, habilidades_de, habilidades_parecidas, limpiar_frase,
    preparar_cv, preparar_frases,
)
from .text_utils import (
    DESEABLE, IGNORAR, REQUISITO,
    dividir_oferta, dividir_secciones, es_titulo, normalizar, quitar_tildes, quitar_titulo,
)

CUMPLE, PARCIAL, MENCIONADO = "cumple", "en parte", "solo mencionado"
NO_CUMPLE, RIESGO, REVISAR = "no cumple", "riesgo de descarte", "por confirmar"


@dataclass
class Requisito:
    tipo: str  # "Experiencia", "Idioma", "Titulación", "Habilidad" u "Otro"
    pedido: str
    estado: str  # uno de los seis de arriba
    detalle: str
    obligatorio: bool = True
    personal: bool = False  # si solo pide competencias personales, vale la mitad


def comprobar_requisitos(texto_cv, texto_oferta, hoy=None):
    frases = [(f, seccion != DESEABLE) for f, seccion in dividir_oferta(texto_oferta) if seccion != IGNORAR]
    return (
        _comprobar_experiencia(texto_cv, frases, hoy)
        + _comprobar_idiomas(texto_cv, frases)
        + _comprobar_titulacion(texto_cv, frases)
        + _comprobar_lineas(texto_cv, texto_oferta, hoy)
    )


# --- Cada línea de los requisitos ---------------------------------------------------------------

def _comprobar_lineas(texto_cv, texto_oferta, hoy):
    """Una ficha por cada línea de «Requisitos» y «Deseable»."""
    habilidades = habilidades_de(preparar_frases(texto_oferta))
    cv = preparar_cv(texto_cv)
    encontradas = {h.nombre: apariciones_en_cv(h, cv) for h in habilidades}
    personales = {h.nombre for h in habilidades if h.categoria == PERSONALES}
    lineas = lineas_por_seccion(texto_cv)

    requisitos, vistos = [], set()
    for original, seccion in dividir_oferta(texto_oferta):
        frase = quitar_titulo(original)
        if seccion not in (REQUISITO, DESEABLE) or not frase or frase in vistos:
            continue
        vistos.add(frase)
        obligatorio = seccion == REQUISITO
        puesto = puesto_pedido(frase)
        # El nombre del puesto lo compruebo aparte: que salga la palabra no demuestra que lo haya sido.
        resto = frase.replace(puesto, " ") if puesto else frase
        grupos = buscar_grupos(limpiar_frase(resto), habilidades)
        ya_mirado = anios_pedidos(frase) or buscar_idiomas(frase) or buscar_titulos(frase)

        if puesto:
            estado, detalle = _comparar_puesto(puesto, anios_pedidos(frase), texto_cv, hoy)
            if grupos:
                otro_estado, otro_detalle = _comparar_grupos(grupos, encontradas, personales, lineas)
                estado = otro_estado if estado == CUMPLE else estado
                detalle += " " + otro_detalle
            if estado == RIESGO and not obligatorio:
                estado = NO_CUMPLE  # si es deseable no te descartan por eso
                detalle = detalle.replace(" no basta: pueden descartarte por esto.", " no basta.")
            requisitos.append(Requisito("Experiencia", frase.rstrip(".;"), estado, detalle, obligatorio))
        elif grupos:
            # Si la línea ya sale arriba por los años o el idioma, aquí pongo solo las habilidades.
            pedido = ", ".join(" o ".join(sorted(g)) for g in grupos) if ya_mirado else frase.rstrip(".;")
            estado, detalle = _comparar_grupos(grupos, encontradas, personales, lineas)
            personal = all(nombre in personales for grupo in grupos for nombre in grupo)
            requisitos.append(Requisito("Habilidad", pedido, estado, detalle, obligatorio, personal))
        elif not ya_mirado:
            requisitos.append(_linea_sin_habilidades(frase.rstrip(".;"), cv, lineas, obligatorio))
    return requisitos


def _comparar_grupos(grupos, encontradas, personales, lineas):
    """Devuelve (estado, detalle). De cada grupo de alternativas basta con tener una."""
    demostradas, mencionadas, dichas, faltan = [], [], [], []
    for grupo in grupos:
        tienes = sorted(n for n in grupo if encontradas[n])
        con_prueba = [n for n in tienes if any(s in DEMUESTRAN for s, _ in encontradas[n])]
        if con_prueba:
            demostradas.append(con_prueba[0])
        elif tienes:
            # A "soy proactiva" no le pido pruebas: con que el CV lo diga me vale.
            (dichas if tienes[0] in personales else mencionadas).append(tienes[0])
        else:
            faltan.append(grupo)

    detalle = []
    if demostradas:
        detalle.append(f"Con experiencia: {', '.join(demostradas)}. Por ejemplo: "
                       f"{buscar_linea(encontradas[demostradas[0]], lineas)}.")
    for intro, nombres in (("En tu CV", dichas), ("Mencionado, sin ejemplo en tu experiencia", mencionadas)):
        if nombres:
            detalle.append(f"{intro}: {', '.join(_con_sitio(n, encontradas[n]) for n in nombres)}.")
    if faltan:
        detalle.append(f"No aparece: {', '.join(' o '.join(sorted(g)) for g in faltan)}.")

    if not faltan and not mencionadas:
        estado = CUMPLE
    elif len(mencionadas) == len(grupos):
        estado = MENCIONADO
    elif demostradas or mencionadas or dichas:
        estado = PARCIAL
    elif all(n in personales for g in faltan for n in g):
        estado = REVISAR  # que el CV no diga "soy creativa" no significa que no lo sea
    else:
        estado = NO_CUMPLE
    return estado, " ".join(detalle)


def _con_sitio(nombre, apariciones):
    """"Java (en Habilidades)"."""
    return f"{nombre} (en {', '.join(dict.fromkeys(NOMBRE_SECCION[s] for s, _ in apariciones))})"


def _linea_sin_habilidades(frase, cv, lineas, obligatorio):
    """No reconozco nada concreto. Si tu experiencia tiene algo muy parecido, vale la mitad; si no, queda pendiente."""
    parecida, clara = linea_parecida(frase, lineas)
    cita = citar(parecida) if parecida else ""
    for patron, habilidad in habilidades_parecidas():
        en_cv = apariciones_en_cv(habilidad, cv)
        if patron.search(quitar_tildes(frase)) and en_cv and en_cv[0][0] in DEMUESTRAN:
            cita, clara = buscar_linea(en_cv, lineas), True
            break
    if clara:
        return Requisito("Otro", frase, PARCIAL, f"Tu experiencia tiene algo parecido: {cita}. Comprueba que encaja.",
                         obligatorio)
    detalle = "No lo sé comprobar por ti: queda pendiente."
    if cita:
        detalle += f" Lo más parecido en tu CV: {cita}."
    return Requisito("Otro", frase, REVISAR, detalle, obligatorio)


# --- Experiencia en un puesto -------------------------------------------------------------------

PUESTO = re.compile(
    r"\b(?:experiencia|experience|anos|years)"
    r"(?: (?:previa|demostrable|laboral|profesional|minima|minimo|solida|contrastada|probada|relevante|trabajando|"
    r"de|al|menos|anos?|years?|of|experience|experiencia|working|proven|\d+))*"
    r" (?:como|as an?|as) (?:un |una )?(.+?)"
    r"(?= (?:en|con|de al menos|para|in|with|at|for|trabajando|desarrollando|gestionando)\b|[,.;:()]|$)",
    re.IGNORECASE,
)


def puesto_pedido(frase):
    """De "Experiencia previa como Analista Funcional en banca" saca "Analista Funcional"."""
    m = PUESTO.search(quitar_tildes(frase))
    if not m or len(m.group(1).split()) > 8:
        return None
    return frase[m.start(1):m.end(1)].strip()


def _opciones(puesto):
    """"Desarrollador/a o Analista" -> ["Desarrollador", "Analista"]."""
    return re.split(r" o | or | [–—-] |/", re.sub(r"/(?:as?|os?)\b", "", puesto))


def _comparar_puesto(puesto, anios, texto_cv, hoy):
    """Miro si el CV tiene un trabajo con ese nombre, no si la palabra aparece en cualquier sitio."""
    opciones = _opciones(puesto)
    puestos = buscar_puestos(texto_cv, hoy)
    if not puestos:
        return REVISAR, "No encuentro puestos con fechas en tu sección de «Experiencia»."
    iguales = [p for p in puestos if any(es_el_puesto(o, linea) for o in opciones for linea in p.lineas)]
    if not iguales:
        return RIESGO, (
            f"Ningún puesto de tu experiencia se llama «{puesto}». Que la palabra salga en otra parte del CV "
            "no basta: pueden descartarte por esto."
        )
    tuyos = sumar_anios([periodo for p in iguales for periodo in p.periodos])
    numero = f"{tuyos:g}".replace(".", ",")
    detalle = f"En ese puesto sumas {numero} {'año' if tuyos == 1 else 'años'}: {citar(iguales[0].lineas[0])}."
    if anios and tuyos < anios:
        return RIESGO, f"{detalle} Piden {anios}."
    if all(p.practicas for p in iguales):
        return PARCIAL, f"{detalle} Son prácticas, y puede que no las cuenten como experiencia."
    return CUMPLE, detalle


# --- El titular ---------------------------------------------------------------------------------

def puesto_de_la_oferta(texto_oferta):
    """El título del puesto: la primera línea si lo parece, "As a..., you will" o "experiencia como..."."""
    for linea in filter(None, map(str.strip, texto_oferta.splitlines())):
        linea = re.sub(r"\(.*?\)", "", linea).strip(" -*•#")
        if es_titulo(linea) or re.match(r"(?:acerca|sobre|about|oferta|informacion|job description)\b", normalizar(linea)):
            continue  # "Acerca del empleo" no es el puesto
        if 1 < len(linea.split()) <= 8 and linea[-1] not in ".:;!?,":
            return linea
        break
    como = re.search(r"^As an? ([^,.]{3,60}), you\b", texto_oferta, re.MULTILINE)
    if como:
        return como.group(1).strip()
    for frase, seccion in dividir_oferta(texto_oferta):
        if seccion == REQUISITO and puesto_pedido(frase):
            return puesto_pedido(frase)
    return None


def titular_tiene(puesto, texto_cv):
    """Miro el puesto en la cabecera del CV, que es lo primero que se lee."""
    cabecera = lineas_por_seccion(texto_cv)["inicio"][:5]
    return any(es_el_puesto(opcion, linea) for opcion in _opciones(puesto) for linea in cabecera)


# --- Años de experiencia ----------------------------------------------------------------------

NUMEROS = {
    "un": 1, "uno": 1, "one": 1, "dos": 2, "two": 2, "tres": 3, "three": 3, "cuatro": 4, "four": 4,
    "cinco": 5, "five": 5, "seis": 6, "six": 6, "siete": 7, "seven": 7, "ocho": 8, "eight": 8,
    "diez": 10, "ten": 10,
}
_num = r"(?:\d{1,2}|" + "|".join(NUMEROS) + r")"
# Me quedo con el primer número: en "2-4 años" o "entre 2 y 4 años" el mínimo es 2.
ANIOS = re.compile(
    rf"(?<![\w.,])({_num})\s*\+?\s*(?:(?:-|a|y|o|to|or)\s*{_num}\s*)?"
    r"(?:o mas |or more )?(?:anos?|years?)\b"
)


def anios_pedidos(frase):
    """Años mínimos que pide una frase, o None. "Al menos 3 años de experiencia" -> 3."""
    frase = normalizar(frase)
    if not re.search(r"experien|minimo|al menos|at least", frase):
        return None
    # Descarto "Somos una empresa con 10 años de experiencia": habla de la empresa.
    if re.search(r"\b(somos|llevamos|empresa con|compania con|contamos con|we are|we have)\b", frase):
        return None
    numeros = [int(n) if n.isdigit() else NUMEROS[n] for n in ANIOS.findall(frase)]
    return max((n for n in numeros if 0 < n <= 15), default=None)


def anios_en_cv(texto_cv, hoy=None):
    """Calcula los años de experiencia del CV. Devuelve (años, explicación, es_fiable)."""
    secciones = dividir_secciones(texto_cv)
    if "experiencia" in secciones:
        periodos = buscar_periodos(secciones["experiencia"], hoy)
        if periodos:
            return sumar_anios(periodos), "sumando las fechas de tu sección de experiencia", True

    # Si no hay fechas, miro si el CV lo dice con palabras ("5 años de experiencia").
    for linea in texto_cv.splitlines():
        if "experien" in normalizar(linea):
            numeros = ANIOS.findall(normalizar(linea))
            if numeros:
                anios = int(numeros[0]) if numeros[0].isdigit() else NUMEROS[numeros[0]]
                return anios, "según lo que dices en el texto, porque no hay fechas claras", True

    return None, "no encuentro fechas dentro de una sección «Experiencia»", False


def _comprobar_experiencia(texto_cv, frases, hoy):
    pedidos = [(anios_pedidos(f), obligatorio) for f, obligatorio in frases]
    pedidos = [(n, obligatorio) for n, obligatorio in pedidos if n]
    if not pedidos:
        return []
    obligatorio = any(o for _, o in pedidos)
    minimo = max(n for n, o in pedidos if o == obligatorio)
    texto = f"{minimo} año{'s' if minimo != 1 else ''} de experiencia"

    anios, explicacion, fiable = anios_en_cv(texto_cv, hoy)
    if not fiable:
        return [Requisito("Experiencia", texto, REVISAR, f"No se puede calcular: {explicacion}.", obligatorio)]
    estado = CUMPLE if anios >= minimo else NO_CUMPLE
    numero = f"{anios:g}".replace(".", ",")
    unidad = "año" if anios == 1 else "años"
    detalle = f"Tu CV suma {numero} {unidad} ({explicacion}). Cuenta toda tu experiencia, sea o no del mismo puesto."
    if any(p.practicas for p in buscar_puestos(texto_cv, hoy)):
        detalle += " Incluye prácticas, que algunas empresas no cuentan."
    return [Requisito("Experiencia", texto, estado, detalle, obligatorio)]


# --- Idiomas ----------------------------------------------------------------------------------

IDIOMAS = {
    "Inglés": "ingles|english", "Francés": "frances|french", "Alemán": "aleman|german",
    "Italiano": "italiano|italian", "Portugués": "portugues|portuguese", "Español": "espanol|castellano|spanish",
    "Catalán": "catalan", "Euskera": "euskera|vasco|basque", "Gallego": "gallego|galician",
    "Chino": "chino|mandarin|chinese", "Japonés": "japones|japanese", "Árabe": "arabe|arabic",
    "Ruso": "ruso|russian", "Neerlandés": "neerlandes|holandes|dutch",
}
NIVELES = ["A1", "A2", "B1", "B2", "C1", "C2"]
# Paso las palabras a un nivel aproximado del Marco Europeo (el criterio es mío).
PALABRAS_NIVEL = [
    ("C2", r"nativ[oa]s?|native|bilingues?|bilingual|lengua materna|mother tongue|proficiency"),
    ("C1", r"avanzad[oa]|advanced|fluid[oa]|fluidez|fluent|nivel (?:muy )?alto|alto nivel|nivel profesional|fluently"),
    ("B2", r"upper[ -]intermediate|intermedio[ -]alto|medio[ -]alto|first certificate"),
    ("B1", r"intermedi[oa]|intermediate|nivel medio|conversacion\w*"),
    ("A2", r"basic[oa]|basic|elemental|nociones"),
]
NIVEL = "[abc][12]|" + "|".join(p for _, p in PALABRAS_NIVEL)
MENCION = re.compile(r"(?<!corte )\b(" + "|".join(IDIOMAS.values()) + r")\b")
CONTEXTO_IDIOMA = re.compile(
    r"idioma|nivel|dominio|hablar|hablad|language|speak|conocimientos? de|imprescindible|valora|requerid|required|"
    r"fluent|necesari|knowledge|plus\b|preferred|desirable|proficien|bilingual"
)


def _a_nivel(texto):
    if re.fullmatch(r"[abc][12]", texto):
        return texto.upper()
    return next(nivel for nivel, patron in PALABRAS_NIVEL if re.fullmatch(patron, texto))


def buscar_idiomas(texto):
    """Devuelve {"Inglés": "B2", "Francés": None}. None = aparece, pero sin nivel."""
    texto = normalizar(texto)
    menciones = list(MENCION.finditer(texto))
    encontrados = {}
    for i, m in enumerate(menciones):
        idioma = next(n for n, patron in IDIOMAS.items() if re.fullmatch(patron, m.group(1)))
        # Miro solo el trozo entre este idioma y sus vecinos, para no robarles el nivel.
        desde = menciones[i - 1].end() if i else 0
        hasta = menciones[i + 1].start() if i + 1 < len(menciones) else len(texto)
        antes = texto[max(desde, m.start() - 40):m.start()]
        despues = texto[m.end():min(hasta, m.end() + 40)]
        despues = "\n".join(despues.split("\n")[:2])  # como mucho, la línea siguiente

        # "nivel alto de inglés", "fluent English" -> "inglés: B2" -> "B2 inglés"
        encontrado = (
            # "Fluent English (B2 minimum)": si justo detrás viene la letra, manda la letra.
            re.search(r"^[\s(:,-]*(?:nivel |level )?([abc][12])\b", despues)
            or re.search(rf"\b({NIVEL})(?: hablado| escrito| y|/)* (?:de|en|in|of)(?: idioma)? $", antes)
            or re.search(r"\b(fluent|advanced|native|basic|intermediate|upper[ -]intermediate) $", antes)
            or re.search(rf"\b({NIVEL})\b", despues)
            or re.search(rf"\b({NIVEL}) $", antes)
        )
        nivel = _a_nivel(encontrado.group(1)) if encontrado else None
        anterior = encontrados.get(idioma)
        if idioma not in encontrados or (nivel and (anterior is None or nivel > anterior)):
            encontrados[idioma] = nivel
    return encontrados


def _comprobar_idiomas(texto_cv, frases):
    pedidos = {}
    for frase, obligatorio in frases:
        limpia = normalizar(frase)
        # Me salto "mercado alemán" y parecidos: no son un requisito de idioma.
        if re.search(r"\b(mercado|clientes?|empresa|delegacion|oficina)\s+(" + "|".join(IDIOMAS.values()) + ")", limpia):
            continue
        for idioma, nivel in buscar_idiomas(frase).items():
            if not nivel and not CONTEXTO_IDIOMA.search(limpia) and len(limpia.split()) > 4:
                continue
            previo = pedidos.get(idioma)
            # Me quedo con lo más exigente: primero lo obligatorio, luego el nivel más alto.
            if previo is None or (obligatorio, nivel or "") > (previo[1], previo[0] or ""):
                pedidos[idioma] = (nivel, obligatorio)

    en_cv = buscar_idiomas(texto_cv)
    requisitos = []
    for idioma, (nivel, obligatorio) in pedidos.items():
        tuyo = en_cv.get(idioma)
        if idioma not in en_cv:
            # Con el español no pongo "no cumple": es fácil olvidarse de decir que lo hablas.
            estado = REVISAR if idioma == "Español" else NO_CUMPLE
            detalle = "No aparece en tu CV."
        elif nivel is None or (tuyo and tuyo >= nivel):
            estado = CUMPLE
            detalle = f"Tu CV indica un nivel {tuyo} (aprox.)." if tuyo else "Aparece en tu CV."
        elif tuyo is None:
            estado, detalle = REVISAR, "Aparece en tu CV, pero sin nivel. Añádelo (por ejemplo, B2)."
        else:
            estado, detalle = NO_CUMPLE, f"Tu CV indica un nivel {tuyo} (aprox.)."
        pedido = f"{idioma} {nivel}" if nivel else idioma
        requisitos.append(Requisito("Idioma", pedido, estado, detalle, obligatorio))
    return requisitos


# --- Titulación -------------------------------------------------------------------------------

# Van de menor a mayor. Los busco en el texto sin tildes y en minúsculas.
TITULOS = [
    (1, "ESO", r"educacion secundaria|graduado escolar|secondary education"),
    (2, "Bachillerato o FP de grado medio",
     r"bachillerato|grado medio|ciclo medio|cfgm|\bfp\b|formacion profesional|high school"),
    (3, "FP de grado superior", r"grado superior|ciclo superior|cfgs|fp ?(?:ii|2|superior)\b|tecnico superior"),
    (4, "Grado universitario",
     r"grado (?:en|universitario|de)\b|\bgrado$|\bgrado(?= o |/|,)|licenciatura|licenciad[oa]|diplomatura|diplomad[oa]|"
     r"ingenieria (?:en|informatica|industrial|tecnica|superior|de telecom)|"
     r"(?:titulacion|estudios|titulo|formacion|carrera) universitari[oa]s?|titulacion superior|"
     r"bachelor|(?:university|college) degree|degree in|\bdegree\b"),
    (5, "Máster", r"(?<!scrum )(?<!web)\bmaster(?:'s)?\b(?! data| class)|posgrado|postgrado"),
    (6, "Doctorado", r"doctorado|\bph\.?d\b"),
]
NOMBRE_TITULO = {nivel: nombre for nivel, nombre, _ in TITULOS}


def buscar_titulos(texto):
    """Devuelve el conjunto de niveles de titulación que aparecen en el texto."""
    limpio = normalizar(texto)
    niveles = {nivel for nivel, _, patron in TITULOS if re.search(patron, limpio, re.MULTILINE)}
    if re.search(r"\bESO\b", quitar_tildes(texto)):  # en mayúsculas, para no confundirlo con "eso"
        niveles.add(1)
    if 3 in niveles and not re.search(r"bachillerato|grado medio|ciclo medio|cfgm", limpio):
        niveles.discard(2)  # "FP de grado superior" contiene "FP", pero no es grado medio
    return niveles


def _comprobar_titulacion(texto_cv, frases):
    pedidos = {True: 0, False: 0}
    for frase, obligatorio in frases:
        niveles = buscar_titulos(frase)
        if niveles:
            # Si pone "FP o Grado", me vale con el más bajo de los dos.
            pedidos[obligatorio] = max(pedidos[obligatorio], min(niveles))

    secciones = dividir_secciones(texto_cv)
    tuyos = buscar_titulos(secciones.get("formacion", "")) or buscar_titulos(texto_cv)
    tuyo = max(tuyos, default=0)

    requisitos = []
    for obligatorio, nivel in pedidos.items():
        if not nivel or (not obligatorio and nivel <= pedidos[True]):
            continue
        if not tuyo:
            estado, detalle = NO_CUMPLE, "No encuentro ninguna titulación en tu CV."
        else:
            estado = CUMPLE if tuyo >= nivel else NO_CUMPLE
            detalle = f"Lo más alto que veo en tu CV: {NOMBRE_TITULO[tuyo]}."
            if estado == CUMPLE:
                detalle += " Comprueba que la especialidad encaja."
        requisitos.append(Requisito("Titulación", NOMBRE_TITULO[nivel], estado, detalle, obligatorio))
    return requisitos
