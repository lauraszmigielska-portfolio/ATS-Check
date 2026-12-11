"""Aquí busco las habilidades que pide la oferta y miro cuáles aparecen en el CV."""

import json
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .text_utils import (
    DESEABLE, GENERAL, IGNORAR, REQUISITO,
    dividir_oferta, limpiar_palabras, quitar_tildes, unificar_espacios,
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


@dataclass
class Habilidad:
    """Una habilidad de skills.json con todas sus formas de escribirla."""
    nombre: str
    categoria: str
    patron: re.Pattern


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

    @property
    def encontrada(self):
        return self.en_cv is not None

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

    habilidades = []
    for categoria, nombres in categorias.items():
        for nombre in nombres:
            formas = list(sinonimos.get(nombre, []))
            if nombre not in solo_variantes:
                formas.append(nombre)
            habilidades.append(Habilidad(nombre, categoria, _crear_patron(formas, nombre in distinguir)))
    return habilidades


def _preparar(texto):
    """Quita los correos (para no leer "excel" en laura@excel.com) y unifica los espacios."""
    return unificar_espacios(re.sub(r"\S+@\S+", " ", texto))


def _quitar_estudios(frase):
    """Borra "Grado en Estadística, Informática o similar": son estudios, no habilidades."""
    return re.sub(
        r"\b(?:grado|m[aá]ster|licenciatura|ingenier[ií]a|titulaci[oó]n|fp|degree|bachelor)\s+(?:en|in)\b"
        r"[^.;]*?(?=similar|experiencia|conocimiento|experience|knowledge|[.;]|$)",
        " ", frase, flags=re.IGNORECASE,
    )


def _buscar_en_oferta(frases):
    """Devuelve {nombre de habilidad: [(número de frase, inicio, fin), ...]}."""
    apariciones = {}
    for habilidad in cargar_habilidades():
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
    cv = _preparar(texto_cv)
    cv_plano = quitar_tildes(cv)
    frases = [
        (_quitar_estudios(_preparar(frase)), seccion)
        for frase, seccion in dividir_oferta(texto_oferta) if seccion != IGNORAR
    ]
    apariciones = _buscar_en_oferta(frases)
    alternativas = _buscar_alternativas(frases, apariciones)
    formas_cv = {
        h.nombre: [cv[m.start():m.end()] for m in h.patron.finditer(cv_plano)]
        for h in cargar_habilidades() if h.nombre in apariciones
    }

    resultado = []
    for habilidad in cargar_habilidades():
        nombre = habilidad.nombre
        if nombre not in apariciones:
            continue
        lugares = apariciones[nombre]
        en_cv = formas_cv[nombre]
        peso = max(PESO_SECCION[frases[i][1]] for i, _, _ in lugares)
        # Si piden "Power BI o Tableau" y el CV ya tiene una, bajo la importancia de la otra.
        if not en_cv and any(formas_cv[otra] for otra in alternativas.get(nombre, ())):
            peso = 1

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
                importancia=IMPORTANCIA[peso],
                # Si se repite en la oferta le sumo un poco, como mucho 1 punto.
                peso=peso + min(len(formas) - 1, 2) * 0.5,
                veces=len(formas),
                en_oferta=en_oferta,
                en_cv=forma_cv,
            )
        )
    orden = list(IMPORTANCIA.values())  # alta, media, baja
    return sorted(resultado, key=lambda p: (orden.index(p.importancia), -p.peso, p.nombre))


def otras_palabras_frecuentes(texto_cv, texto_oferta, maximo=8):
    """Palabras repetidas en la oferta que no están en skills.json ni en el CV.

    Las enseño solo como pista: no las cuento en la puntuación.
    """
    texto = " \n ".join(_preparar(f) for f, seccion in dividir_oferta(texto_oferta) if seccion != IGNORAR)
    texto = quitar_tildes(texto)
    for habilidad in cargar_habilidades():
        texto = habilidad.patron.sub(" ", texto)

    en_cv = {p.rstrip("s") for p in limpiar_palabras(texto_cv)}
    veces = Counter(p for p in limpiar_palabras(texto) if len(p) >= 4 and p not in RELLENO_OFERTAS)
    return [
        (palabra, n) for palabra, n in veces.most_common()
        if n >= 2 and palabra.rstrip("s") not in en_cv
    ][:maximo]
