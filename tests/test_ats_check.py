"""Pruebas de las funciones principales. Las lanzo con:  python -m pytest"""

import io
from datetime import date
from pathlib import Path

import pytest
from fpdf import FPDF
from PIL import Image

from ats_check.analysis import analizar
from ats_check.dates import buscar_periodos, sumar_anios
from ats_check.extract import DocumentoCV, ErrorLectura, leer_cv, leer_oferta
from ats_check.format_checks import AVISO, BIEN, ERROR, TELEFONO, revisar_formato
from ats_check.keywords import cargar_habilidades, comparar_palabras
from ats_check.report import crear_informe, sugerencias
from ats_check.requirements_check import (
    CUMPLE, NO_CUMPLE, REVISAR, anios_pedidos, buscar_idiomas, buscar_titulos, comprobar_requisitos,
)
from ats_check.scoring import puntuar
from ats_check.text_utils import dividir_oferta, limpiar_palabras

EJEMPLOS = Path(__file__).parent.parent / "samples"
HOY = date(2026, 1, 15)


@pytest.fixture
def ejemplo():
    return analizar(leer_cv(EJEMPLOS / "cv_ejemplo.pdf"), leer_oferta(EJEMPLOS / "oferta_ejemplo.txt"), HOY)


def nombres(palabras):
    return {p.nombre for p in palabras}


def formato_de(texto, **datos):
    """Revisa el formato de un CV escrito a mano y devuelve {nombre: estado}."""
    documento = DocumentoCV(texto + "\n" + "texto de relleno " * 10, **datos)
    return {c.nombre: c.estado for c in revisar_formato(documento, HOY)}


# --- Leer el PDF ---

def test_lee_el_pdf_de_ejemplo():
    cv = leer_cv(EJEMPLOS / "cv_ejemplo.pdf")
    assert "Ana Ejemplo" in cv.texto
    assert (cv.paginas, cv.tablas, cv.imagenes, cv.columnas) == (1, 0, 0, False)


def test_detecta_dos_columnas():
    assert leer_cv(EJEMPLOS / "cv_dos_columnas.pdf").columnas


def test_pdf_escaneado():
    pdf = FPDF()
    pdf.add_page()
    pdf.image(Image.new("RGB", (300, 300), "gray"), w=100)
    escaneado = leer_cv(bytes(pdf.output()))
    assert not escaneado.tiene_texto
    assert escaneado.imagenes == 1
    assert [c.estado for c in revisar_formato(escaneado)] == [ERROR]


def test_cuenta_tablas():
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    with pdf.table() as tabla:
        for fila in (("Idioma", "Nivel"), ("Inglés", "B2")):
            tabla.row(fila)
    assert leer_cv(bytes(pdf.output())).tablas == 1


def test_pdf_con_contrasena():
    pdf = FPDF()
    pdf.add_page()
    pdf.set_encryption(owner_password="a", user_password="b")
    with pytest.raises(ErrorLectura, match="contraseña"):
        leer_cv(bytes(pdf.output()))


@pytest.mark.parametrize("origen", [b"esto no es un pdf", b"", "no_existe.pdf"])
def test_archivo_que_no_se_puede_leer(origen):
    with pytest.raises(ErrorLectura):
        leer_cv(origen)


# --- Texto y oferta ---

def test_limpiar_palabras():
    assert limpiar_palabras("La Gestión de los PROYECTOS") == ["gestion", "proyectos"]


def test_secciones_de_la_oferta():
    oferta = "Requisitos:\nPython. Se valorará Docker.\nSQL\nQué ofrecemos\nFormación en Azure"
    secciones = {frase: seccion for frase, seccion in dividir_oferta(oferta)}
    assert secciones["Python."] == "requisito"
    assert secciones["Se valorará Docker."] == "deseable"
    assert secciones["SQL"] == "requisito"
    assert secciones["Formación en Azure"] == "ignorar"


# --- Palabras clave ---

def test_todos_los_sinonimos_apuntan_a_una_habilidad():
    import json
    from ats_check.keywords import CARPETA_DATOS
    sinonimos = json.loads((CARPETA_DATOS / "synonyms.json").read_text(encoding="utf-8"))
    conocidas = {h.nombre for h in cargar_habilidades()}
    usadas = {c for c in sinonimos if not c.startswith("_")}
    usadas |= set(sinonimos["_distinguir_mayusculas"]) | set(sinonimos["_solo_variantes"])
    assert usadas <= conocidas


def test_encuentra_sinonimos_en_otro_idioma():
    [palabra] = comparar_palabras("Project\nmanagement", "Gestión de proyectos")
    assert palabra.encontrada and palabra.escrita_distinto
    assert (palabra.en_oferta, palabra.en_cv) == ("Gestión de proyectos", "Project management")


@pytest.mark.parametrize("texto, esperadas", [
    ("JavaScript", {"JavaScript"}),
    ("C++ y C#", {"C++", "C#"}),
    ("Vivo en C/ Mayor 5", set()),
    ("departamento de R&D", set()),
    ("Python, R y Go", {"Python", "R", "Go"}),
    ("HTML+CSS", {"HTML", "CSS"}),
    ("front-end con Node.js y .NET", {"Frontend", "Node.js", ".NET"}),
    ("escribe a laura@excel.com", set()),
])
def test_no_confunde_palabras_parecidas(texto, esperadas):
    assert nombres(comparar_palabras("", texto)) == esperadas


def test_alternativas_en_la_oferta():
    oferta = "Requisitos:\nPower BI o Tableau"
    con_una = {p.nombre: p.importancia for p in comparar_palabras("Power BI", oferta)}
    sin_ninguna = {p.nombre: p.importancia for p in comparar_palabras("", oferta)}
    assert con_una == {"Power BI": "alta", "Tableau": "baja"}
    assert sin_ninguna == {"Power BI": "alta", "Tableau": "alta"}


def test_los_estudios_no_son_habilidades():
    palabras = comparar_palabras("", "Grado en Estadística o similar. Conocimientos de Python")
    assert nombres(palabras) == {"Python"}


def test_ordena_por_importancia():
    palabras = comparar_palabras("", "Requisitos:\nPython\nDeseable:\nDocker, Docker, Docker")
    assert [(p.nombre, p.importancia) for p in palabras] == [("Python", "alta"), ("Docker", "baja")]


# --- Requisitos ---

@pytest.mark.parametrize("frase, esperado", [
    ("3 años de experiencia", 3),
    ("Al menos tres años de experiencia", 3),
    ("Experiencia de 2-4 años", 2),
    ("entre 2 y 4 años de experiencia", 2),
    ("5+ years of experience", 5),
    ("Mínimo 1 año en un puesto similar", 1),
    ("Somos una empresa con 12 años de experiencia", None),
    ("Edad mínima: 18 años", None),
    ("Contrato de 2 años", None),
])
def test_anios_pedidos(frase, esperado):
    assert anios_pedidos(frase) == esperado


@pytest.mark.parametrize("texto, esperado", [
    ("Inglés B2, francés", {"Inglés": "B2", "Francés": None}),
    ("Nivel alto de inglés", {"Inglés": "C1"}),
    ("B2 de inglés y C1 de francés", {"Inglés": "B2", "Francés": "C1"}),
    ("Fluent English and basic French", {"Inglés": "C1", "Francés": "A2"}),
    ("Español: nativo\nInglés\nB1", {"Español": "C2", "Inglés": "B1"}),
    ("Trabajé en El Corte Inglés", {}),
])
def test_buscar_idiomas(texto, esperado):
    assert buscar_idiomas(texto) == esperado


@pytest.mark.parametrize("texto, esperado", [
    ("FP de grado superior o Grado en Informática", {3, 4}),
    ("FP grado medio", {2}),
    ("Certificación Scrum Master", set()),
    ("Máster en Big Data", {5}),
    ("Todo eso y más", set()),
    ("Título de la ESO", {1}),
])
def test_buscar_titulos(texto, esperado):
    assert buscar_titulos(texto) == esperado


def test_estados_de_los_requisitos():
    cv = "Experiencia\nDependienta 01/2024 - 12/2024\nFormación\nBachillerato\nIdiomas\nInglés"
    oferta = "Requisitos:\n3 años de experiencia\nInglés B2\nFP o Grado en Turismo"
    estados = {r.tipo: r.estado for r in comprobar_requisitos(cv, oferta, HOY)}
    assert estados == {"Experiencia": NO_CUMPLE, "Idioma": REVISAR, "Titulación": CUMPLE}


def test_experiencia_sin_fechas_queda_por_confirmar():
    [requisito] = comprobar_requisitos("Trabajé en una tienda", "2 años de experiencia", HOY)
    assert requisito.estado == REVISAR


# --- Fechas ---

@pytest.mark.parametrize("texto, anios", [
    ("01/2020 - 12/2021", 2),
    ("enero de 2020 – diciembre de 2021", 2),
    ("Jan 2020 to Dec 2021", 2),
    ("2019 - 2021", 2),
    ("01/2025 - actualidad", 1.1),
    ("01/2020 - 12/2020 y 07/2020 - 06/2021", 1.5),  # 6 meses a la vez: se cuentan una sola vez
    ("teléfono 600 000 000", 0),
])
def test_sumar_anios(texto, anios):
    assert sumar_anios(buscar_periodos(texto, HOY)) == anios


# --- Formato ---

def test_formato_correcto():
    estados = formato_de("ana@example.com +34 600 000 000\nExperiencia\n01/2020 - 12/2021\nFormación\nHabilidades")
    assert set(estados.values()) == {BIEN}


@pytest.mark.parametrize("fechas, estado", [
    ("05/2022 - 01/2020", ERROR),
    ("13/2020 - 01/2021", ERROR),
    ("01/2030 - actualidad", ERROR),
    ("enero 2020 - mayo 2021\n06/2021 - 08/2022", AVISO),
    ("sin fechas", AVISO),
    ("2020 - 2020", BIEN),
])
def test_fechas_coherentes(fechas, estado):
    assert formato_de(fechas)["Fechas"] == estado


def test_avisos_de_formato():
    estados = formato_de("hola", paginas=4, tablas=1, imagenes=1, columnas=True)
    assert estados["Email"] == estados["Teléfono"] == estados["Títulos de sección"] == ERROR
    for nombre in ("Páginas", "Tablas", "Imágenes", "Orden de lectura"):
        assert estados[nombre] == AVISO


@pytest.mark.parametrize("texto, valido", [
    ("600 000 000", True), ("600000000", True), ("960 00 00 00", True), ("+34 600-000-000", True),
    ("+44 20 7946 0000", True), ("2019 - 2021", False), ("01/2020 - 12/2021", False),
])
def test_telefono(texto, valido):
    assert bool(TELEFONO.search(texto)) == valido


# --- Puntuación e informe ---

def test_pesos_y_reparto_sin_requisitos():
    palabras = comparar_palabras("Python", "Python, SQL")
    formato = revisar_formato(DocumentoCV(""))
    resultado = puntuar(palabras, [], formato)
    # Sin requisitos, 50 y 20 pasan a ser 71 y 29. Palabras: 50/100. Formato: 0.
    assert [round(p.peso) for p in resultado.partes] == [71, 0, 29]
    assert resultado.total == 36


def test_oferta_vacia_no_falla():
    analisis = analizar(DocumentoCV("Python"), "", HOY)
    assert "Informe" in crear_informe(analisis)


def test_ejemplo_completo(ejemplo):
    assert {"Python", "SQL", "Power BI", "Excel", "Gestión de proyectos"} <= nombres(ejemplo.encontradas)
    assert {"Git", "Tableau", "AWS", "Docker"} <= nombres(ejemplo.faltan)
    assert "Azure" not in nombres(ejemplo.palabras)  # solo sale en "Qué ofrecemos"

    requisitos = {r.pedido: (r.estado, r.obligatorio) for r in ejemplo.requisitos}
    assert requisitos == {
        "2 años de experiencia": (CUMPLE, True),
        "Inglés B2": (CUMPLE, True),
        "Francés": (NO_CUMPLE, False),
        "Grado universitario": (CUMPLE, True),
    }
    assert all(c.estado == BIEN for c in ejemplo.formato)


def test_informe(ejemplo):
    informe = crear_informe(ejemplo)
    assert f"{ejemplo.puntuacion.total} / 100" in informe
    assert "no la puntuación de un ATS real" in informe
    assert any("de verdad" in s for s in sugerencias(ejemplo))
