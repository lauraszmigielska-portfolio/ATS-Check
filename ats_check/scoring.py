"""Mi puntuación aproximada, de 0 a 100. Los pesos los he elegido yo: no es la de ningún ATS real."""

from dataclasses import dataclass

from .format_checks import AVISO, BIEN, ERROR
from .requirements_check import CUMPLE, NO_CUMPLE, REVISAR

PESOS = {"Palabras clave": 50, "Requisitos": 30, "Formato": 20}

VALOR_REQUISITO = {CUMPLE: 1, REVISAR: 0.5, NO_CUMPLE: 0}
VALOR_FORMATO = {BIEN: 1, AVISO: 0.5, ERROR: 0}


@dataclass
class Parte:
    nombre: str
    nota: float | None  # de 0 a 100; None si la oferta no da datos para medirla
    peso: float  # peso final, después de repartir el de las partes sin datos
    explicacion: str

    @property
    def puntos(self):
        return (self.nota or 0) * self.peso / 100


@dataclass
class Puntuacion:
    total: int
    partes: list


def puntuar(palabras, requisitos, formato):
    """Calcula la nota de cada parte y la media ponderada."""
    encontradas = sum(p.encontrada for p in palabras)
    cumplidos = sum(r.estado == CUMPLE for r in requisitos)
    correctas = sum(c.estado == BIEN for c in formato)

    notas = {
        "Palabras clave": (
            _media([(p.encontrada, p.peso) for p in palabras]),
            f"{encontradas} de {len(palabras)} en tu CV; las importantes cuentan más",
        ),
        "Requisitos": (
            # Cuento el doble los requisitos obligatorios que los deseables.
            _media([(VALOR_REQUISITO[r.estado], 2 if r.obligatorio else 1) for r in requisitos]),
            f"{cumplidos} de {len(requisitos)} se cumplen",
        ),
        "Formato": (
            _media([(VALOR_FORMATO[c.estado], 1) for c in formato]),
            f"{correctas} de {len(formato)} comprobaciones correctas",
        ),
    }

    # Si la oferta no menciona, por ejemplo, requisitos, reparto su peso entre las demás partes.
    peso_total = sum(PESOS[nombre] for nombre, (nota, _) in notas.items() if nota is not None)
    partes = []
    for nombre, (nota, explicacion) in notas.items():
        if nota is None:
            partes.append(Parte(nombre, None, 0, "La oferta no da datos para medirlo"))
        else:
            partes.append(Parte(nombre, nota, PESOS[nombre] * 100 / peso_total, explicacion))
    return Puntuacion(total=round(sum(p.puntos for p in partes)), partes=partes)


def _media(valores_y_pesos):
    """Media ponderada de 0 a 100, o None si no hay nada que medir."""
    total = sum(peso for _, peso in valores_y_pesos)
    if not total:
        return None
    return 100 * sum(valor * peso for valor, peso in valores_y_pesos) / total
