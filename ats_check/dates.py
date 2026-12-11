"""Busco periodos de fechas ("enero 2020 - actualidad") y sumo los años de experiencia."""

import re
from dataclasses import dataclass
from datetime import date

from .text_utils import normalizar

MESES = {
    "enero": 1, "ene": 1, "january": 1, "jan": 1,
    "febrero": 2, "feb": 2, "february": 2,
    "marzo": 3, "mar": 3, "march": 3,
    "abril": 4, "abr": 4, "april": 4, "apr": 4,
    "mayo": 5, "may": 5,
    "junio": 6, "jun": 6, "june": 6,
    "julio": 7, "jul": 7, "july": 7,
    "agosto": 8, "ago": 8, "august": 8, "aug": 8,
    "septiembre": 9, "setiembre": 9, "sept": 9, "sep": 9, "september": 9,
    "octubre": 10, "oct": 10, "october": 10,
    "noviembre": 11, "nov": 11, "november": 11,
    "diciembre": 12, "dic": 12, "december": 12, "dec": 12,
}

_nombres = "|".join(sorted(MESES, key=len, reverse=True))


def _fecha(n):
    """Patrón de una fecha: "enero 2020", "01/2020", "15/01/2020" o "2020"."""
    return (
        rf"(?:(?P<mes{n}>{_nombres})[\s./'-]*(?:de\s+|del\s+)?"
        rf"|(?:\d{{1,2}}[/.-])?(?P<num{n}>\d{{1,2}})[/.-])?"
        rf"(?P<anio{n}>(?:19|20)\d{{2}})(?!\d)"
    )


PERIODO = re.compile(
    rf"(?<![a-z0-9/]){_fecha(1)}"
    r"(?:\s*-\s*|\s+(?:a|al|hasta|to|until)\s+)"
    rf"(?:(?:la\s+)?(?P<hoy>actualidad|actualmente|actual|presente|present|hoy|current|now|today)\b|{_fecha(2)})"
)


@dataclass
class Periodo:
    inicio: int  # lo guardo en meses desde el año 0, así puedo restar fechas
    fin: int
    texto: str
    estilo: str  # "texto" (enero 2020), "numero" (01/2020) o "anio" (2020)
    actual: bool = False
    mes_valido: bool = True

    @property
    def coherente(self):
        return self.mes_valido and self.fin >= self.inicio


def buscar_periodos(texto, hoy=None):
    """Devuelve todos los periodos del tipo "fecha - fecha" que aparecen en el texto."""
    hoy = hoy or date.today()
    periodos = []
    for m in PERIODO.finditer(normalizar(texto)):
        mes1, anio1 = _mes(m, 1), int(m["anio1"])
        estilo = "texto" if m["mes1"] else "numero" if m["num1"] else "anio"
        if m["hoy"]:
            mes2, anio2 = hoy.month, hoy.year
        else:
            mes2, anio2 = _mes(m, 2), int(m["anio2"])

        # Si solo hay años no sé los meses, así que cuento "2019 - 2021" como 2 años
        # (de julio a junio) y "2020 - 2020" como medio año.
        if mes1 is None:
            mes1 = 1 if anio1 == anio2 else 7
        if mes2 is None:
            mes2 = 6 if estilo == "anio" else 12

        periodos.append(
            Periodo(
                inicio=anio1 * 12 + mes1,
                fin=anio2 * 12 + mes2,
                texto=" ".join(m.group(0).split()),
                estilo=estilo,
                actual=bool(m["hoy"]),
                mes_valido=1 <= mes1 <= 12 and 1 <= mes2 <= 12,
            )
        )
    return periodos


def _mes(m, n):
    if m[f"mes{n}"]:
        return MESES[m[f"mes{n}"]]
    if m[f"num{n}"]:
        return int(m[f"num{n}"])
    return None


def sumar_anios(periodos):
    """Suma los periodos en años.

    Uso un conjunto de meses para no contar dos veces los trabajos que coinciden en el tiempo.
    """
    meses = set()
    for p in periodos:
        if p.coherente:
            meses.update(range(p.inicio, p.fin + 1))
    return round(len(meses) / 12, 1)
