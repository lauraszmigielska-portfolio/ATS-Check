"""Aquí busco las habilidades que pide la oferta y miro cuáles aparecen en el CV."""

import json
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .evidence import DEMUESTRAN, NOMBRE_SECCION, buscar_linea, lineas_por_seccion
from .text_utils import (
    DESEABLE, GENERAL, IGNORAR, PALABRAS_VACIAS, REQUISITO,
    dividir_oferta, dividir_secciones, es_titulo, limpiar_palabras, normalizar, quitar_tildes, unificar_espacios,
)

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "data"

# Doy más peso a una palabra según dónde aparece en la oferta.
PESO_SECCION = {REQUISITO: 3, GENERAL: 2, DESEABLE: 1}
IMPORTANCIA = {3: "alta", 2: "media", 1: "baja"}

# Las descarto porque salen en casi todas las ofertas y no dicen nada del puesto.
RELLENO_OFERTAS = set(
    """
    experiencia empresa puesto trabajo equipo buscamos candidato candidata persona personas ofrecemos
    requisitos funciones contrato jornada horario salario incorporacion anos conocimientos nivel capacidad
    valorable valorara imprescindible minimo oferta empleo perfil sector cliente clientes proyecto proyectos
    desarrollo desarrollar realizar formacion grado superior titulacion similar area areas departamento
    ingles espanol frances aleman idioma idiomas madrid barcelona remoto hibrido presencial
    experience company team role position looking candidate years work working skills knowledge requirements
    english spanish salary benefits degree ability strong join
    """.split()
)

DETECTADA = "Detectada en la oferta"
PERSONALES = "Competencias personales"

# Palabras con mayúscula que no son una herramienta ni una tecnología.
NO_SON_TERMINOS = set(
    """
    espana europa madrid barcelona valencia sevilla bilbao malaga zaragoza alicante murcia galicia andalucia
    cataluna spain europe enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre
    lunes martes miercoles jueves viernes sabado domingo ingles frances aleman italiano portugues espanol
    castellano catalan euskera gallego chino japones arabe ruso neerlandes english french german spanish
    fp eso ade cfgs cfgm cv it ti tic ue ett b2b b2c a1 a2 b1 b2 c1 c2 universidad grado master ingenieria
    bachillerato licenciatura diplomatura carnet senior junior grupo superior nivel avanzado alto medio basico nativo
    bachelor bachelors masters degree engineering phd ba pm po
    """.split()
)


@dataclass
class Habilidad:
    """Una habilidad de skills.json con todas sus formas de escribirla."""
    nombre: str
    categoria: str
    patron: re.Pattern
    # Formas que solo acepto en el CV: "iniciativa propia" vale por "proactividad".
    patron_cv: re.Pattern | None = None


@dataclass
class PalabraClave:
    """Una habilidad que pide la oferta."""
    nombre: str
    categoria: str
    importancia: str  # alta, media o baja
    peso: float
    veces: int
    en_oferta: str  # cómo está escrita en la oferta
    en_cv: str | None  # cómo está escrita en el CV (None si falta)
    donde: list  # secciones del CV en las que aparece
    frase: str = ""  # la frase del CV donde está

    @property
    def encontrada(self):
        return self.en_cv is not None

    @property
    def demostrada(self):
        """Está en la experiencia o en los proyectos, no solo en la lista de habilidades."""
        return any(s in DEMUESTRAN for s in self.donde)

    @property
    def sitios(self):
        return ", ".join(NOMBRE_SECCION[s] for s in self.donde)

    @property
    def personal(self):
        return self.categoria == PERSONALES

    @property
    def escrita_distinto(self):
        """El CV usa otra forma ("project management" en lugar de "gestión de proyectos")."""
        return self.encontrada and _simple(self.en_cv) != _simple(self.en_oferta)


def _simple(texto):
    return re.sub(r"[\W_]+", "", quitar_tildes(texto).lower()).rstrip("s")


def _crear_patron(formas, distinguir_mayusculas):
    """Crea una expresión regular que encuentra cualquiera de las formas como palabra completa."""
    partes = []
    for forma in sorted(formas, key=len, reverse=True):
        forma = quitar_tildes(forma)
        # Hago que un espacio también acepte guion: "front end" = "front-end".
        patron = r"[\s-]+".join(re.escape(trozo) for trozo in re.split(r"[\s-]+", forma))
        if len(forma) >= 3 and forma[-1].isalpha():
            patron += "s?"  # plural sencillo: KPI / KPIs
        partes.append(patron)
    # Pongo límites para no encontrar "Java" en "JavaScript", "JS" en "Node.js" o "R" en "R&D".
    return re.compile(
        r"(?<![A-Za-z0-9&])(?<![A-Za-z0-9]\.)(?:" + "|".join(partes) + r")(?![A-Za-z0-9#&]|\+\+)",
        0 if distinguir_mayusculas else re.IGNORECASE,
    )


@lru_cache
def cargar_habilidades():
    """Une skills.json y synonyms.json en una lista de habilidades."""
    categorias = json.loads((CARPETA_DATOS / "skills.json").read_text(encoding="utf-8"))
    sinonimos = json.loads((CARPETA_DATOS / "synonyms.json").read_text(encoding="utf-8"))
    distinguir = set(sinonimos["_distinguir_mayusculas"])
    solo_variantes = set(sinonimos["_solo_variantes"])
    solo_cv = sinonimos["_solo_en_el_cv"]

    habilidades = []
    for categoria, nombres in categorias.items():
        for nombre in nombres:
            formas = list(sinonimos.get(nombre, []))
            if nombre not in solo_variantes:
                formas.append(nombre)
            habilidades.append(Habilidad(
                nombre, categoria, _crear_patron(formas, nombre in distinguir),
                _crear_patron(formas + solo_cv[nombre], False) if nombre in solo_cv else None,
            ))
    return habilidades


@lru_cache
def habilidades_parecidas():
    """Pares (patrón, habilidad): "interactuar con" se acerca a la interlocución, aunque no es lo mismo."""
    sinonimos = json.loads((CARPETA_DATOS / "synonyms.json").read_text(encoding="utf-8"))
    por_nombre = {h.nombre: h for h in cargar_habilidades()}
    return [(_crear_patron(formas, False), por_nombre[nombre]) for nombre, formas in sinonimos["_parecidas"].items()]


def preparar_cv(texto_cv):
    """El CV por secciones, listo para buscar. Primero las secciones que demuestran algo."""
    secciones = {nombre: _preparar(texto) for nombre, texto in dividir_secciones(texto_cv).items()}
    return dict(sorted(secciones.items(), key=lambda s: s[0] not in DEMUESTRAN))


def apariciones_en_cv(habilidad, cv):
    """Dónde sale la habilidad en el CV: [(sección, cómo está escrita), ...]."""
    patron = habilidad.patron_cv or habilidad.patron
    return [
        (seccion, texto[m.start():m.end()].removesuffix(" y"))  # "iniciativa y" -> "iniciativa"
        for seccion, texto in cv.items()
        # "Grado en Comunicación" no quiere decir que tengas habilidades de comunicación.
        if not (habilidad.categoria == PERSONALES and seccion == "formacion")
        for m in patron.finditer(quitar_tildes(texto))
    ]


def _preparar(texto):
    """Quita los correos (para no leer "excel" en laura@excel.com) y unifica los espacios."""
    return unificar_espacios(re.sub(r"\S+@\S+", " ", texto))


def _quitar_estudios(frase):
    """Borra "Grado en Estadística, Informática o similar": son estudios, no habilidades."""
    return re.sub(
        r"\b(?:grado(?: superior| medio| universitario)?|m[aá]ster|licenciatura|ingenier[ií]a|titulaci[oó]n|fp|degree|bachelor)\s+(?:en|in)\b"
        r"[^.;]*?(?=similar|experiencia|conocimiento|experience|knowledge|[.;]|$)",
        " ", frase, flags=re.IGNORECASE,
    )


def _detectar_terminos(frase):
    """Saca los nombres propios que no están en skills.json: "Experiencia con Git y Nexus" -> ["Nexus"].

    Así no se pierde una herramienta solo porque yo no la haya apuntado en la lista.
    """
    texto = quitar_tildes(frase)
    if texto.isupper() and len(texto.split()) > 3:
        return []  # la frase entera va en mayúsculas: no me dicen nada
    if re.search(r"\b(?:residencia|residir|residente|vivir|viajar|desplaza\w+|ubicad\w+|located|based in)\b", texto, re.I):
        return []  # "Residencia en Getafe": es un sitio, no una herramienta
    for habilidad in cargar_habilidades():
        # Tapo lo que ya conozco con el mismo número de letras, para no mover las posiciones.
        texto = habilidad.patron.sub(lambda m: "|" * len(m.group()), texto)
    if "," not in texto and "|" not in texto:
        palabras = [p for p in re.findall(r"[A-Za-z]\w*", texto) if p not in ("and", "or", "of", "the")]
        if len(palabras) > 3 and all(p[0].isupper() for p in palabras):
            return []  # "Strong Planning and Writing Skills": todo en mayúscula por estilo

    terminos, anterior = [], None
    inicio = re.search(r"[A-Za-z|]", texto)
    for m in re.finditer(r"[A-Za-z][\w+#]*(?:[.-]\w+)*", texto):
        palabra = m.group()
        # La primera palabra de la frase lleva mayúscula siempre, así que pido algo más (SAP, iOS, S3).
        es_primera = m.start() == inicio.start() or re.search(r"[:.]\s*$", texto[:m.start()])
        rara = re.search(r"[A-Z0-9]", palabra[1:])
        parece_nombre = rara or (palabra[0].isupper() and not es_primera)
        if len(palabra) < 2 or palabra.lower() in NO_SON_TERMINOS or not parece_nombre:
            continue
        if anterior and texto[anterior:m.start()] == " ":
            terminos[-1] += " " + frase[m.start():m.end()]  # "Robot" + "Framework"
        else:
            terminos.append(frase[m.start():m.end()])  # lo cojo de la frase original, con sus tildes
        anterior = m.end()
    return terminos


def preparar_frases(texto_oferta):
    """Frases de la oferta listas para buscar habilidades: [(frase, sección), ...]."""
    return [
        (limpiar_frase(frase), seccion)
        for frase, seccion in dividir_oferta(texto_oferta) if seccion != IGNORAR and not es_titulo(frase)
    ]


def limpiar_frase(frase):
    return _quitar_estudios(_preparar(frase))


def habilidades_de(frases):
    """Las habilidades de mi lista y, además, los términos que detecto en los requisitos de esta oferta."""
    nuevas, siglas = {}, {}
    for frase, seccion in frases:
        if seccion in (REQUISITO, DESEABLE):
            siglas.update(_buscar_siglas(frase))
            for termino in _detectar_terminos(frase):
                nuevas.setdefault(termino.lower(), termino)
    for sigla in siglas:
        nuevas.pop(sigla.lower(), None)  # ya va con su nombre completo
    nombres_largos = {largo.lower(): sigla for sigla, largo in siglas.items()}
    return cargar_habilidades() + [
        Habilidad(t, DETECTADA, _crear_patron([t, nombres_largos.get(c, t)], False))
        for c, t in nuevas.items()
    ]


def _buscar_siglas(frase):
    """"General Ledger Accounting (GLA)" -> {"GLA": "General Ledger Accounting"}: son lo mismo."""
    return {
        sigla: largo for largo, sigla in re.findall(r"((?:[A-Z]\w+ )+[A-Z]\w+) \(([A-Z]{2,6})\)", frase)
        if "".join(palabra[0] for palabra in largo.split()) == sigla
    }


def buscar_grupos(frase, habilidades):
    """Agrupa las habilidades de una frase: "SQL y Power BI o Tableau" -> [{SQL}, {Power BI, Tableau}].

    Basta con tener una de cada grupo.
    """
    frases = [(frase, None)]
    apariciones = _buscar_en_oferta(frases, habilidades)
    alternativas = _buscar_alternativas(frases, apariciones)
    grupos = []
    for nombre in sorted(apariciones, key=lambda n: apariciones[n][0]):
        if not any(nombre in grupo for grupo in grupos):
            grupos.append({nombre} | alternativas.get(nombre, set()))
    return grupos


def _buscar_en_oferta(frases, habilidades):
    """Devuelve {nombre de habilidad: [(número de frase, inicio, fin), ...]}."""
    apariciones = {}
    for habilidad in habilidades:
        for i, (frase, _) in enumerate(frases):
            for m in habilidad.patron.finditer(quitar_tildes(frase)):
                apariciones.setdefault(habilidad.nombre, []).append((i, m.start(), m.end()))
    return apariciones


def _buscar_alternativas(frases, apariciones):
    """Detecta "Power BI o Tableau": devuelve {"Power BI": {"Tableau"}, "Tableau": {"Power BI"}}."""
    alternativas = {}
    todas = sorted((*lugar, nombre) for nombre, lugares in apariciones.items() for lugar in lugares)
    for (i, _, fin, uno), (j, inicio, _, otro) in zip(todas, todas[1:]):
        if i == j and uno != otro and re.fullmatch(r"\s+(?:o|u|or)\s+", frases[i][0][fin:inicio]):
            alternativas.setdefault(uno, set()).add(otro)
            alternativas.setdefault(otro, set()).add(uno)
    return alternativas


def comparar_palabras(texto_cv, texto_oferta):
    """Devuelve las palabras clave de la oferta, de más a menos importante."""
    cv = preparar_cv(texto_cv)
    lineas = lineas_por_seccion(texto_cv)
    frases = preparar_frases(texto_oferta)
    habilidades = habilidades_de(frases)
    apariciones = _buscar_en_oferta(frases, habilidades)
    alternativas = _buscar_alternativas(frases, apariciones)
    en_secciones = {h.nombre: apariciones_en_cv(h, cv) for h in habilidades if h.nombre in apariciones}
    formas_cv = {nombre: [forma for _, forma in sitios] for nombre, sitios in en_secciones.items()}

    resultado = []
    for habilidad in habilidades:
        nombre = habilidad.nombre
        if nombre not in apariciones:
            continue
        lugares = apariciones[nombre]
        en_cv = formas_cv[nombre]
        peso = max(PESO_SECCION[frases[i][1]] for i, _, _ in lugares)
        # Si piden "Power BI o Tableau" y el CV ya tiene una, bajo la importancia de la otra.
        if not en_cv and any(formas_cv[otra] for otra in alternativas.get(nombre, ())):
            peso = 1
        importancia = IMPORTANCIA[peso]
        # Las competencias personales valen la mitad: casi todas las ofertas piden las mismas.
        if habilidad.categoria == PERSONALES:
            importancia = IMPORTANCIA[max(1, peso - 1)]
            peso /= 2

        # Enseño la forma que coincide con el CV; si no hay, el nombre habitual; y si no, la primera.
        formas = [frases[i][0][inicio:fin] for i, inicio, fin in lugares]
        iguales = [(o, c) for o in formas for c in en_cv if _simple(o) == _simple(c)]
        if iguales:
            en_oferta, forma_cv = iguales[0]
        else:
            en_oferta = next((f for f in formas if _simple(f) == _simple(nombre)), formas[0])
            forma_cv = en_cv[0] if en_cv else None

        resultado.append(
            PalabraClave(
                nombre=nombre,
                categoria=habilidad.categoria,
                importancia=importancia,
                # Si se repite en la oferta le sumo un poco, como mucho 1 punto.
                peso=peso + min(len(formas) - 1, 2) * 0.5,
                veces=len(formas),
                en_oferta=en_oferta,
                en_cv=forma_cv,
                donde=list(dict.fromkeys(seccion for seccion, _ in en_secciones[nombre])),
                frase=buscar_linea(en_secciones[nombre], lineas) if en_cv else "",
            )
        )
    orden = list(IMPORTANCIA.values())  # alta, media, baja
    return sorted(resultado, key=lambda p: (orden.index(p.importancia), -p.peso, p.nombre))


# Finales de verbo: "participando", "colaborar", "gestionados". Los quito porque no son temas.
VERBO = re.compile(r"(?:ando|iendo|yendo|ar|er|ir|ado|ada|ados|adas|ido|ida|idos|idas|ing|mente|ara|eras|amos|emos)$")


def otras_palabras_frecuentes(texto_cv, texto_oferta, maximo=8):
    """Temas repetidos en la oferta que no cuento como palabra clave y no están en el CV.

    Solo me valen expresiones ("equipos técnicos"): una palabra suelta, como "soluciones", no dice nada.
    Las enseño como pista, sin puntuar.
    """
    frases = preparar_frases(texto_oferta)
    habilidades = habilidades_de(frases)
    veces, escrita = Counter(), {}
    for frase, _ in frases:
        plana = quitar_tildes(frase)
        for habilidad in habilidades:
            plana = habilidad.patron.sub(lambda m: "|" * len(m.group()), plana)
        palabras = list(re.finditer(r"[A-Za-z]+", plana))
        for i, m in enumerate(palabras):
            if not _es_tema(m.group()):
                continue
            # La uno con la siguiente: "equipos técnicos", "definición de soluciones".
            siguiente = i + 1
            if siguiente < len(palabras) and palabras[siguiente].group().lower() in ("de", "del"):
                siguiente += 1
            if siguiente < len(palabras) and _es_tema(palabras[siguiente].group()):
                if re.fullmatch(r"\s+(?:del?\s+)?", plana[m.end():palabras[siguiente].start()]):
                    fin = palabras[siguiente].end()
                    clave = normalizar(plana[m.start():fin])
                    veces[clave] += 1
                    escrita.setdefault(clave, frase[m.start():fin].lower())

    del_cv = normalizar(texto_cv)
    return [
        (escrita[clave], n) for clave, n in veces.most_common() if n >= 2 and clave.rstrip("s") not in del_cv
    ][:maximo]


def _es_tema(palabra):
    palabra = palabra.lower()
    return (
        len(palabra) >= 4 and palabra not in PALABRAS_VACIAS and palabra not in RELLENO_OFERTAS
        and not VERBO.search(palabra)
    )
