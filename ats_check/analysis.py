"""Aquí junto todos los pasos, para no repetirlos en la app (app.py) y en la terminal (__main__.py)."""

from dataclasses import dataclass

from .extract import DocumentoCV
from .format_checks import revisar_formato
from .keywords import comparar_palabras, otras_palabras_frecuentes
from .requirements_check import comprobar_requisitos
from .scoring import Puntuacion, puntuar


@dataclass
class Analisis:
    documento: DocumentoCV
    palabras: list
    otras_palabras: list
    requisitos: list
    formato: list
    puntuacion: Puntuacion

    @property
    def faltan(self):
        return [p for p in self.palabras if not p.encontrada]

    @property
    def encontradas(self):
        return [p for p in self.palabras if p.encontrada]


def analizar(documento, texto_oferta, hoy=None):
    """Compara un DocumentoCV con el texto de una oferta."""
    palabras = comparar_palabras(documento.texto, texto_oferta)
    requisitos = comprobar_requisitos(documento.texto, texto_oferta, hoy)
    formato = revisar_formato(documento, hoy)
    return Analisis(
        documento=documento,
        palabras=palabras,
        otras_palabras=otras_palabras_frecuentes(documento.texto, texto_oferta),
        requisitos=requisitos,
        formato=formato,
        puntuacion=puntuar(palabras, requisitos, formato),
    )
