"""Mi puntuación aproximada, de 0 a 100. Los pesos los he elegido yo: no es la de ningún ATS real."""

from dataclasses import dataclass

from .format_checks import AVISO, BIEN, ERROR, INFO
from .requirements_check import CUMPLE, MENCIONADO, NO_CUMPLE, PARCIAL, REVISAR, RIESGO

PESOS = {"Palabras clave": 50, "Requisitos": 30, "Formato": 20}

# Lo pendiente vale 0 hasta que tú lo confirmes. Cuánto subiría la nota se ve en el "techo".
VALOR_REQUISITO = {CUMPLE: 1, PARCIAL: 0.5, MENCIONADO: 0.5, REVISAR: 0, NO_CUMPLE: 0, RIESGO: 0}
VALOR_FORMATO = {BIEN: 1, INFO: 1, AVISO: 0.5, ERROR: 0}


@dataclass
class Parte:
    nombre: str
    conseguidos: float  # puntos que suma tu CV...
    maximo: float  # ...de los que se podían sumar; 0 si la oferta no da datos para medirla
    peso: float  # peso final, después de repartir el de las partes sin datos
    explicacion: str
    pendientes: float = 0  # puntos que no sé comprobar

    @property
    def nota(self):
        return 100 * self.conseguidos / self.maximo if self.maximo else None

    @property
    def puntos(self):
        return (self.nota or 0) * self.peso / 100


@dataclass
class Puntuacion:
    partes: list

    @property
    def comparada(self):
        """False si la oferta no daba nada que medir: la nota sería solo del formato y engañaría."""
        return any(p.maximo for p in self.partes if p.nombre != "Formato")

    @property
    def total(self):
        return round(sum(p.puntos for p in self.partes))

    @property
    def techo(self):
        """La nota que saldría si confirmas todo lo que está pendiente."""
        extra = sum(p.pendientes / p.maximo * p.peso for p in self.partes if p.maximo)
        return round(sum(p.puntos for p in self.partes) + extra)


def peso_requisito(requisito):
    """Los obligatorios cuentan el doble que los deseables, y los que solo son personales, la mitad."""
    peso = 2 if requisito.obligatorio else 1
    return peso / 2 if requisito.personal else peso


def puntos_requisito(requisito):
    return VALOR_REQUISITO[requisito.estado] * peso_requisito(requisito)


def puntuar(palabras, requisitos, formato):
    """Suma los puntos de cada parte. Son los mismos que salen en las tablas, para poder comprobarlo a mano."""
    encontradas = sum(p.encontrada for p in palabras)
    cumplidos = sum(r.estado == CUMPLE for r in requisitos)
    pendientes = [r for r in requisitos if r.estado == REVISAR]
    correctas = sum(c.estado in (BIEN, INFO) for c in formato)

    de_requisitos = f"{cumplidos} de {len(requisitos)} se cumplen del todo"
    if pendientes:
        de_requisitos += f" y {len(pendientes)} por confirmar"
    partes = [
        Parte("Palabras clave", sum(p.peso for p in palabras if p.encontrada), sum(p.peso for p in palabras), 0,
              f"{encontradas} de {len(palabras)} en tu CV; las importantes cuentan más"),
        Parte("Requisitos", sum(map(puntos_requisito, requisitos)), sum(map(peso_requisito, requisitos)), 0,
              de_requisitos, pendientes=sum(map(peso_requisito, pendientes))),
        Parte("Formato", sum(VALOR_FORMATO[c.estado] for c in formato), len(formato), 0,
              f"{correctas} de {len(formato)} comprobaciones bien; los avisos valen la mitad"),
    ]
    # Si la oferta no menciona, por ejemplo, requisitos, reparto su peso entre las demás partes.
    peso_total = sum(PESOS[p.nombre] for p in partes if p.maximo)
    for parte in partes:
        if parte.maximo:
            parte.peso = PESOS[parte.nombre] * 100 / peso_total
        else:
            parte.explicacion = "La oferta no da datos para medirlo"
    return Puntuacion(partes)


def numero(valor, decimales=1):
    """7.50 -> "7,5" y 8.0 -> "8"."""
    return f"{valor:.{decimales}f}".rstrip("0").rstrip(".").replace(".", ",") if valor % 1 else f"{valor:.0f}"
