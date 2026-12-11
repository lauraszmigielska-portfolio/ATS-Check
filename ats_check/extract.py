"""Aquí leo el PDF del CV y detecto problemas de lectura (escaneado, columnas, tablas, imágenes)."""

import io
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

# Con menos letras que estas doy por hecho que el PDF es una imagen escaneada.
MINIMO_LETRAS = 100
# Ignoro las imágenes más pequeñas (en puntos): suelen ser iconos o adornos, no fotos.
LADO_MINIMO_IMAGEN = 40
# Una foto de carné ocupa poco y va arriba: hasta este trozo de la página la doy por buena.
AREA_MAXIMA_FOTO = 0.06


class ErrorLectura(Exception):
    """El archivo no se puede abrir. El mensaje lo enseño tal cual en pantalla."""


@dataclass
class DocumentoCV:
    texto: str
    paginas: int = 1
    tablas: int = 0
    imagenes: int = 0
    columnas: bool = False
    fotos: int = 0  # de esas imágenes, cuántas parecen la foto de la cabecera
    enlaces: list = field(default_factory=list)  # direcciones a las que lleva algún enlace

    @property
    def tiene_texto(self):
        return len(re.findall(r"[^\W\d_]", self.texto)) >= MINIMO_LETRAS


def leer_cv(origen):
    """Lee un PDF. `origen` puede ser una ruta o el contenido del archivo en bytes."""
    if isinstance(origen, bytes):
        archivo = io.BytesIO(origen)
    else:
        archivo = Path(origen)
        if not archivo.is_file():
            raise ErrorLectura(f"No encuentro el archivo: {archivo}")

    try:
        with pdfplumber.open(archivo) as pdf:
            # Uso x_tolerance_ratio para que no salgan palabras pegadas si la letra es pequeña.
            textos = [pagina.extract_text(x_tolerance_ratio=0.15) or "" for pagina in pdf.pages]
            return DocumentoCV(
                texto="\n".join(textos).strip(),
                paginas=len(pdf.pages),
                tablas=sum(_contar_tablas(pagina) for pagina in pdf.pages),
                imagenes=sum(len(_imagenes_grandes(pagina)) for pagina in pdf.pages),
                columnas=any(_tiene_columnas(pagina) for pagina in pdf.pages),
                fotos=sum(_es_foto(imagen, pdf.pages[0]) for imagen in _imagenes_grandes(pdf.pages[0])),
                enlaces=list(dict.fromkeys(e["uri"] for pagina in pdf.pages for e in pagina.hyperlinks if e.get("uri"))),
            )
    except Exception as error:  # los capturo todos: pdfplumber lanza errores muy distintos
        if "password" in repr(error).lower():
            mensaje = "El PDF está protegido con contraseña. Guárdalo sin contraseña y prueba otra vez."
        else:
            mensaje = "No se puede abrir el archivo. Comprueba que es un PDF y que no está dañado."
        raise ErrorLectura(mensaje) from error


def leer_oferta(ruta):
    """Lee la oferta desde un archivo de texto."""
    ruta = Path(ruta)
    if not ruta.is_file():
        raise ErrorLectura(f"No encuentro el archivo: {ruta}")
    return decodificar(ruta.read_bytes())


def decodificar(contenido):
    """Convierte bytes en texto. Pruebo dos formatos porque algunos .txt de Windows no están en UTF-8."""
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("cp1252", errors="replace")


def _contar_tablas(pagina):
    """Cuenta solo tablas de verdad: pido al menos 2 filas y 2 columnas con contenido."""
    total = 0
    for tabla in pagina.extract_tables():
        filas_llenas = [fila for fila in tabla if sum(bool(celda and celda.strip()) for celda in fila) >= 2]
        if len(filas_llenas) >= 2:
            total += 1
    return total


def _imagenes_grandes(pagina):
    return [
        imagen for imagen in pagina.images
        if imagen["width"] >= LADO_MINIMO_IMAGEN and imagen["height"] >= LADO_MINIMO_IMAGEN
    ]


def _es_foto(imagen, pagina):
    """Pequeña y en el tercio de arriba: casi seguro que es la foto."""
    area = imagen["width"] * imagen["height"] / float(pagina.width * pagina.height)
    return area <= AREA_MAXIMA_FOTO and imagen["top"] < float(pagina.height) / 3


def _tiene_columnas(pagina):
    """Detecta si el CV tiene dos columnas. Mi idea: buscar un pasillo vertical vacío entre el texto.

    1. Junto las palabras seguidas en trozos de línea.
    2. Pruebo posiciones del pasillo, de izquierda a derecha.
    3. Digo que hay columnas si casi ningún trozo cruza el pasillo y hay bastante texto a los dos lados,
       con los trozos de la derecha alineados entre sí.
    """
    trozos = _trozos_de_linea(pagina)
    # Quito las fechas alineadas a la derecha ("Empresa X      2020 - 2022"): no son una columna.
    trozos = [t for t in trozos if not re.search(r"\b(19|20)\d{2}\b", t["text"])]
    if len(trozos) < 12:
        return False

    ancho = float(pagina.width)
    for porcentaje in range(20, 81, 2):
        pasillo = ancho * porcentaje / 100
        izquierda = [t for t in trozos if t["x1"] <= pasillo]
        derecha = [t for t in trozos if t["x0"] >= pasillo]
        cruzan = len(trozos) - len(izquierda) - len(derecha)
        if len(izquierda) < 5 or len(derecha) < 5 or cruzan > len(trozos) * 0.25:
            continue
        inicios = Counter(round(t["x0"] / 5) for t in derecha)
        if inicios.most_common(1)[0][1] >= len(derecha) * 0.4:
            return True
    return False


def _trozos_de_linea(pagina, hueco=12):
    """Une las palabras de una misma línea mientras el hueco entre ellas sea pequeño."""
    palabras = pagina.extract_words(x_tolerance_ratio=0.15)
    palabras.sort(key=lambda p: (round(p["top"] / 3), p["x0"]))
    trozos = []
    for palabra in palabras:
        anterior = trozos[-1] if trozos else None
        if (
            anterior
            and abs(anterior["top"] - palabra["top"]) <= 3
            and 0 <= palabra["x0"] - anterior["x1"] + 1 <= hueco
        ):
            anterior["x1"] = palabra["x1"]
            anterior["text"] += " " + palabra["text"]
        else:
            trozos.append({k: palabra[k] for k in ("text", "x0", "x1", "top")})
    return trozos
