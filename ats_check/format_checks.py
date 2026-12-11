"""Aquí reviso el formato: todo lo que puede hacer que un ATS lea mal el CV."""

import re
from dataclasses import dataclass
from datetime import date

from .dates import buscar_periodos
from .text_utils import dividir_secciones

BIEN, AVISO, ERROR = "bien", "aviso", "error"

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
TELEFONO = re.compile(
    r"(?<![\d/])(?:"
    r"(?:\+|00)\d{1,3}[\s.()-]*\d(?:[\s.()-]{0,2}\d){6,11}"  # con prefijo: +34 600 000 000
    r"|[6-9]\d{2}(?:[\s.-]?\d{3}){2}"  # 600 000 000
    r"|[6-9]\d{2}(?:[\s.-]?\d{2}){3}"  # 600 00 00 00
    r")(?!\d)"
)


@dataclass
class Comprobacion:
    nombre: str
    estado: str  # BIEN, AVISO o ERROR
    detalle: str
    sugerencia: str = ""


def revisar_formato(documento, hoy=None):
    """Devuelve la lista de comprobaciones de un DocumentoCV."""
    if not documento.tiene_texto:
        # Si no hay texto paro aquí, porque no puedo comprobar nada más.
        return [
            Comprobacion(
                "Texto legible", ERROR,
                "El PDF casi no tiene texto: parece escaneado o guardado como imagen.",
                "Vuelve a exportar el CV desde Word, Google Docs o similar con «Guardar como PDF».",
            )
        ]
    return [
        _texto(documento),
        _orden(documento),
        _secciones(documento),
        _email(documento),
        _telefono(documento),
        _fechas(documento, hoy or date.today()),
        _paginas(documento),
        _tablas(documento),
        _imagenes(documento),
    ]


def _texto(doc):
    # Busco "(cid:12)" y caracteres de uso privado: son letras o iconos que el PDF no sabe traducir.
    raros = len(re.findall(r"\(cid:\d+\)|[-�]", doc.texto))
    if raros > 5:
        return Comprobacion(
            "Texto legible", AVISO, f"Hay {raros} caracteres que no se leen bien (iconos o letras especiales).",
            "Usa una letra normal (Arial, Calibri...) y cambia los iconos por palabras, como «Teléfono:».",
        )
    return Comprobacion("Texto legible", BIEN, "El texto del PDF se puede leer.")


def _orden(doc):
    if doc.columnas:
        return Comprobacion(
            "Orden de lectura", AVISO, "El CV parece tener columnas. Un ATS puede mezclar las líneas de las dos.",
            "Pasa el CV a una sola columna y mira cómo queda el texto extraído.",
        )
    return Comprobacion("Orden de lectura", BIEN, "El CV se lee en una sola columna.")


def _secciones(doc):
    nombres = {"experiencia": "Experiencia", "formacion": "Formación", "habilidades": "Habilidades"}
    encontradas = dividir_secciones(doc.texto)
    faltan = [nombre for clave, nombre in nombres.items() if clave not in encontradas]
    if not faltan:
        return Comprobacion("Títulos de sección", BIEN, "Están Experiencia, Formación y Habilidades.")
    return Comprobacion(
        "Títulos de sección", ERROR if len(faltan) == 3 else AVISO,
        f"No encuentro estos títulos: {', '.join(faltan)}.",
        "Usa títulos estándar, cada uno solo en su línea: " + ", ".join(f"«{n}»" for n in faltan) + ".",
    )


def _email(doc):
    if EMAIL.search(doc.texto):
        return Comprobacion("Email", BIEN, "Se lee bien.")
    return Comprobacion("Email", ERROR, "No encuentro ningún email.",
                        "Escribe tu email como texto, no dentro de una imagen o un icono.")


def _telefono(doc):
    if TELEFONO.search(doc.texto):
        return Comprobacion("Teléfono", BIEN, "Se lee bien.")
    return Comprobacion("Teléfono", ERROR, "No encuentro ningún teléfono.",
                        "Escribe tu teléfono como texto, por ejemplo +34 600 000 000.")


def _fechas(doc, hoy):
    periodos = buscar_periodos(doc.texto, hoy)
    if not periodos:
        return Comprobacion("Fechas", AVISO, "No encuentro periodos con inicio y fin.",
                            "Pon las fechas de cada puesto así: «03/2021 - 06/2023» o «03/2021 - actualidad».")
    mes_actual = hoy.year * 12 + hoy.month
    malos = [p.texto for p in periodos if not p.coherente or p.inicio > mes_actual]
    if malos:
        return Comprobacion("Fechas", ERROR, f"Hay fechas que no cuadran: {'; '.join(malos)}.",
                            "Revisa que el inicio sea anterior al fin y que el mes exista.")
    if {"texto", "numero"} <= {p.estilo for p in periodos}:
        return Comprobacion("Fechas", AVISO, "Mezclas formatos (por ejemplo, «enero 2020» y «01/2020»).",
                            "Usa el mismo formato de fecha en todo el CV.")
    return Comprobacion("Fechas", BIEN, f"Los {len(periodos)} periodos que encuentro son coherentes."
                        if len(periodos) > 1 else "El periodo que encuentro es coherente.")


def _paginas(doc):
    if doc.paginas <= 2:
        return Comprobacion("Páginas", BIEN, "1 página." if doc.paginas == 1 else "2 páginas.")
    return Comprobacion("Páginas", AVISO, f"Tiene {doc.paginas} páginas.", "Intenta dejarlo en 1 o 2 páginas.")


def _tablas(doc):
    if not doc.tablas:
        return Comprobacion("Tablas", BIEN, "No hay tablas.")
    return Comprobacion("Tablas", AVISO, f"Tablas encontradas: {doc.tablas}. Algunos ATS no las leen bien.",
                        "Cambia las tablas por listas sencillas.")


def _imagenes(doc):
    if not doc.imagenes:
        return Comprobacion("Imágenes", BIEN, "No hay imágenes.")
    return Comprobacion("Imágenes", AVISO, f"Imágenes encontradas: {doc.imagenes}. Un ATS no lee lo que hay dentro.",
                        "Comprueba que no haya información importante solo en una imagen.")
