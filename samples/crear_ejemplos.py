"""Con esto genero los CV de ejemplo en PDF. Todos los datos son inventados.

Uso:  python samples/crear_ejemplos.py
"""

from pathlib import Path

from fpdf import FPDF

CARPETA = Path(__file__).parent

CONTACTO = "ana.ejemplo@example.com | +34 600 000 000 | Valencia"
PERFIL = (
    "Analista con experiencia en informes de ventas y automatización de tareas. "
    "Me gusta convertir datos desordenados en respuestas claras para el equipo."
)
EXPERIENCIA = [
    ("Analista de datos - Comercial Inventada S.L.", "03/2023 - actualidad",
     ["Informes semanales de ventas con Python y SQL.", "Cuadros de mando en Power BI para 4 departamentos.",
      "Project management de la migración de informes antiguos."]),
    ("Administrativa - Oficinas Ficticias S.A.", "09/2020 - 02/2023",
     ["Control de facturación y hojas de cálculo.", "Atención al cliente por teléfono y correo."]),
]
FORMACION = ["Grado en Administración de Empresas, Universidad Imaginaria, 2016 - 2020"]
HABILIDADES = ["Python, pandas, SQL", "Power BI, Excel", "Trabajo en equipo"]
IDIOMAS = ["Español: nativo", "Inglés: B2"]


def nuevo_pdf():
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "Ana Ejemplo", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 6, CONTACTO, new_x="LMARGIN", new_y="NEXT")
    return pdf


def titulo(pdf, texto, ancho=0):
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(ancho, 8, texto, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)


def parrafo(pdf, texto, ancho=0):
    pdf.multi_cell(ancho, 5.5, texto, new_x="LMARGIN", new_y="NEXT", align="L")


def cv_una_columna():
    """CV sencillo, fácil de leer para un ATS."""
    pdf = nuevo_pdf()
    titulo(pdf, "Perfil")
    parrafo(pdf, PERFIL)
    titulo(pdf, "Experiencia")
    for puesto, fechas, tareas in EXPERIENCIA:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(130, 6, puesto)
        pdf.set_font("Helvetica", size=10)
        pdf.cell(0, 6, fechas, align="R", new_x="LMARGIN", new_y="NEXT")
        for tarea in tareas:
            parrafo(pdf, "- " + tarea)
    for nombre, lineas in (("Formación", FORMACION), ("Habilidades", HABILIDADES), ("Idiomas", IDIOMAS)):
        titulo(pdf, nombre)
        for linea in lineas:
            parrafo(pdf, linea)
    return pdf


def cv_dos_columnas():
    """El mismo CV en dos columnas, para enseñar cómo se mezclan las líneas al leerlo."""
    pdf = nuevo_pdf()
    arriba = pdf.get_y()

    for nombre, lineas in (("Habilidades", HABILIDADES), ("Idiomas", IDIOMAS), ("Formación", FORMACION)):
        titulo(pdf, nombre, 55)
        for linea in lineas:
            parrafo(pdf, linea, 55)

    pdf.set_left_margin(80)
    pdf.set_xy(80, arriba)
    titulo(pdf, "Perfil")
    parrafo(pdf, PERFIL)
    titulo(pdf, "Experiencia")
    for puesto, fechas, tareas in EXPERIENCIA:
        parrafo(pdf, puesto)
        parrafo(pdf, fechas)
        for tarea in tareas:
            parrafo(pdf, "- " + tarea)
    return pdf


if __name__ == "__main__":
    cv_una_columna().output(CARPETA / "cv_ejemplo.pdf")
    cv_dos_columnas().output(CARPETA / "cv_dos_columnas.pdf")
    print("Creados cv_ejemplo.pdf y cv_dos_columnas.pdf en", CARPETA)
