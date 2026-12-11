"""Pruebas de las funciones principales. Las lanzo con:  python -m pytest"""

import io
from datetime import date
from pathlib import Path

import pytest
from fpdf import FPDF
from PIL import Image

from ats_check.analysis import analizar
from ats_check.dates import buscar_periodos, sumar_anios
from ats_check.evidence import citar
from ats_check.extract import DocumentoCV, ErrorLectura, leer_cv, leer_oferta
from ats_check.format_checks import AVISO, BIEN, ERROR, INFO, TELEFONO, revisar_formato
from ats_check.keywords import cargar_habilidades, comparar_palabras, otras_palabras_frecuentes
from ats_check.report import crear_informe, sugerencias
from ats_check.requirements_check import (
    CUMPLE, MENCIONADO, NO_CUMPLE, PARCIAL, REVISAR, RIESGO,
    anios_pedidos, buscar_idiomas, buscar_titulos, comprobar_requisitos, puesto_pedido,
)
from ats_check.scoring import numero, peso_requisito, puntos_requisito, puntuar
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


def test_lee_la_foto_y_los_enlaces():
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    pdf.image(Image.new("RGB", (300, 300), "gray"), x=170, y=10, w=25)
    pdf.cell(0, 10, "Ver prototipo", link="https://example.com/prototipo", new_x="LMARGIN", new_y="NEXT")
    cv = leer_cv(bytes(pdf.output()))
    assert (cv.imagenes, cv.fotos, cv.enlaces) == (1, 1, ["https://example.com/prototipo"])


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


def test_la_empresa_que_se_presenta_al_final_no_pide_nada():
    secciones = dict(dividir_oferta("Deseable\nGit\nGrupo Digital\nSomos un equipo experto en Cloud."))
    assert secciones == {
        "Deseable": "deseable", "Git": "deseable",
        "Grupo Digital": "ignorar", "Somos un equipo experto en Cloud.": "ignorar",
    }


def test_experiencia_dentro_de_condiciones():
    secciones = dict(dividir_oferta("Condiciones\nSalario: según valía\nExperiencia: entre 3 y 8 años"))
    assert secciones["Salario: según valía"] == "ignorar"
    assert secciones["Experiencia: entre 3 y 8 años"] == "requisito"


@pytest.mark.parametrize("titulo, seccion", [
    ("What We’re Looking For", "requisito"), ("Who you are", "requisito"), ("What you'll need:", "requisito"),
    ("Skills & Experience", "requisito"), ("¿Qué necesitas para encajar?", "requisito"), ("About you", "requisito"),
    ("What You'll Do", "general"), ("Your role", "general"), ("¿Cuál será tu misión?", "general"),
    ("Nice-to-haves", "deseable"), ("Preferred qualifications", "deseable"),
    ("About Acme", "ignorar"), ("Why join us?", "ignorar"), ("Perks & Benefits", "ignorar"),
    ("¿Qué podemos ofrecerte?", "ignorar"),
])
def test_titulos_de_oferta(titulo, seccion):
    # Empiezo con la sección contraria para comprobar que el título la cambia.
    antes = "Requisitos" if seccion == "ignorar" else "Sobre nosotros"
    assert dict(dividir_oferta(f"{antes}\nAlgo\n{titulo}\nPython y SQL"))["Python y SQL"] == seccion


@pytest.mark.parametrize("linea", ["Experiencia en funciones administrativas", "We are looking for someone with SQL"])
def test_una_frase_no_es_un_titulo(linea):
    assert dict(dividir_oferta(f"Requisitos\n{linea}\nPython"))["Python"] == "requisito"


def test_si_no_entiende_los_titulos_lee_la_oferta_entera():
    oferta = "About us\nAcme builds software.\nThe fun part\nExperience with Scrum and Jira.\nYou will use Excel daily."
    assert {"Scrum", "Jira", "Excel"} <= nombres(comparar_palabras("", oferta))
    assert [r.pedido for r in comprobar_requisitos("", oferta, HOY)] == ["Experience with Scrum and Jira"]


OFERTA_INGLES = """About Us
Acme is a global consultancy.
What You'll Do
Gather business requirements and write user stories.
What We're Looking For
2+ years of experience as a Business Analyst.
Strong knowledge of SQL and Jira.
Excellent communication skills.
What We Offer
Training in Azure."""


def test_oferta_y_cv_en_ingles():
    """Con una oferta así la app no leía nada y aun así ponía un 90."""
    cv = "Profile\nInitiative and communication\nWork experience\nBusiness Analyst 01/2022 - 12/2024\n- Reports in SQL"
    analisis = analizar(DocumentoCV(cv), OFERTA_INGLES, HOY)
    assert analisis.puntuacion.comparada
    assert [r.estado for r in analisis.requisitos] == [CUMPLE, CUMPLE, PARCIAL, CUMPLE]
    assert "Azure" not in nombres(analisis.palabras)
    assert "Training in Azure." in analisis.ignoradas


OFERTA_BANCO = """Acerca del empleo
About Banco Inventado
We are Banco Inventado, a bank in 64 countries. We provide the expertise to handle reforms.
MISSION
As an IT Project Owner – Business Analyst, you will lead the delivery of solutions.
What You’ll Do
Translate business requirements into functional specifications, user stories, and process maps.
What You’ll Bring
Master’s degree in Accounting/Finance or an Engineering degree with finance knowledge.
2 years of experience in Finance or Project Management within the banking sector.
Proven experience implementing International Financial Reporting Standards (IFRS).
Fluent English (B2 minimum); French knowledge is a plus.
Proficiency in Microsoft Office, SharePoint, and Jira (or similar Agile tools).
Experience as a BA in Finance systems or accounting interfaces (preferred).
Ability to simplify complex data and interact with different hierarchical levels.
OUR PERKS
31 vacation days.
Diversity and inclusion commitment
We foster creativity and efficiency."""


def test_oferta_de_banco_en_ingles():
    """La oferta que se quedaba sin leer, con el nombre de la empresa cambiado."""
    cv = "Business Analyst\nExperience\nBusiness Analyst 01/2023 - 12/2025\n- Link between teams\nLanguages\nEnglish B2"
    analisis = analizar(DocumentoCV(cv), OFERTA_BANCO, HOY)
    pedidos = {r.pedido: (r.estado, r.obligatorio) for r in analisis.requisitos}
    assert pedidos["Inglés B2"] == (CUMPLE, True)
    assert pedidos["Francés"] == (NO_CUMPLE, False)
    assert {"IFRS", "SharePoint", "Jira", "Finanzas", "Mapas de procesos"} <= nombres(analisis.palabras)
    assert not {"You", "Bring", "BA", "Creatividad"} & nombres(analisis.palabras)
    assert (analisis.puesto, analisis.puesto_en_titular) == ("IT Project Owner – Business Analyst", True)
    de_ba = next(r for r in analisis.requisitos if "as a BA" in r.pedido)
    assert "En ese puesto sumas 3 años" in de_ba.detalle  # BA = Business Analyst


def test_unas_siglas_y_su_nombre_son_lo_mismo():
    oferta = "Requisitos\nExperiencia con Global Widget Framework (GWF)"
    assert nombres(comparar_palabras("", oferta)) == {"Global Widget Framework"}
    assert comparar_palabras("GWF", oferta)[0].encontrada


def test_sin_nada_que_comparar_no_hay_nota():
    analisis = analizar(DocumentoCV("Python " * 30), "Hola, esto no es una oferta.", HOY)
    assert not analisis.puntuacion.comparada
    informe = crear_informe(analisis)
    assert "No hay nota" in informe and "/ 100" not in informe


# --- Palabras clave ---

def test_todos_los_sinonimos_apuntan_a_una_habilidad():
    import json
    from ats_check.keywords import CARPETA_DATOS
    sinonimos = json.loads((CARPETA_DATOS / "synonyms.json").read_text(encoding="utf-8"))
    conocidas = {h.nombre for h in cargar_habilidades()}
    usadas = {c for c in sinonimos if not c.startswith("_")}
    usadas |= set(sinonimos["_distinguir_mayusculas"]) | set(sinonimos["_solo_variantes"])
    usadas |= set(sinonimos["_solo_en_el_cv"]) | set(sinonimos["_parecidas"])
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


@pytest.mark.parametrize("linea, esperadas", [
    ("Experiencia con Git y Quarkus", {"Git", "Quarkus"}),  # Quarkus no está en skills.json
    ("Experience with Apache Iceberg", {"Apache Iceberg"}),
    ("Manejo de A3ERP", {"A3ERP"}),
    ("Manejo de A3ERP y Sage 50", {"A3ERP", "Sage"}),
    ("FP Grado Superior en Administración y Finanzas", set()),
    ("Residencia en Getafe", set()),
    ("Inglés - Nivel Avanzado", set()),
    ("Puntualidad", set()),
    ("Strong Planning and Writing Skills", set()),
])
def test_detecta_herramientas_que_no_conoce(linea, esperadas):
    assert nombres(comparar_palabras("", "Requisitos:\n" + linea)) == esperadas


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
    ("Fluent English (B2 minimum)", {"Inglés": "B2"}),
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


@pytest.mark.parametrize("cv, linea, estado", [
    ("Experiencia\nAPI con Java y SQL", "Conocimientos de Java y SQL", CUMPLE),
    ("Proyectos\nAPI con Java y SQL", "Conocimientos de Java y SQL", CUMPLE),
    ("Habilidades\nJava y SQL", "Conocimientos de Java y SQL", MENCIONADO),
    ("Analista Java y SQL", "Conocimientos de Java y SQL", MENCIONADO),  # solo en el titular
    ("Experiencia\nJava\nHabilidades\nSQL", "Conocimientos de Java y SQL", PARCIAL),
    ("Experiencia\nJava", "Conocimientos de Java y SQL", PARCIAL),
    ("Cocina", "Conocimientos de Java y SQL", NO_CUMPLE),
    ("Experiencia\nTableau", "Power BI o Tableau", CUMPLE),
    ("Habilidades\nCreativa", "Persona creativa", CUMPLE),  # a las personales no les pido ejemplo
    ("Cocina", "Persona creativa", REVISAR),
])
def test_cada_linea_es_un_requisito(cv, linea, estado):
    [requisito] = comprobar_requisitos(cv, "Requisitos\n" + linea, HOY)
    assert (requisito.pedido, requisito.estado) == (linea, estado)


def test_lo_pendiente_no_suma_pero_se_ve_en_el_techo():
    requisitos = comprobar_requisitos("Experiencia\nJava", "Requisitos\nJava\nCarnet de conducir", HOY)
    assert [r.estado for r in requisitos] == [CUMPLE, REVISAR]
    resultado = puntuar([], requisitos, [])
    assert (resultado.total, resultado.techo) == (50, 100)


@pytest.mark.parametrize("frase, puesto", [
    ("Experiencia previa como Analista Funcional en proyectos de software", "Analista Funcional"),
    ("3+ years of experience as a Data Engineer", "Data Engineer"),
    ("Al menos 2 años de experiencia como Desarrollador/a Java", "Desarrollador/a Java"),
    ("Experiencia en herramientas como Jira", None),
])
def test_puesto_pedido(frase, puesto):
    assert puesto_pedido(frase) == puesto


@pytest.mark.parametrize("cv, estado", [
    ("Analista Funcional\nExperiencia\nDependienta · Tienda 01/2020 - 12/2023", RIESGO),  # solo en el titular
    ("Experiencia\nAnalista funcional · Empresa 01/2020 - 12/2023", CUMPLE),
    ("Experiencia\nEmpresa 01/2020 - 12/2023\nFunctional Analyst", CUMPLE),
    ("Experiencia\nAnalista funcional (prácticas) · Empresa 01/2023 - 12/2023", PARCIAL),
    ("Experiencia\nCosas sin fecha", REVISAR),
])
def test_haber_tenido_el_puesto(cv, estado):
    [requisito] = comprobar_requisitos(cv, "Requisitos\nExperiencia previa como Analista Funcional", HOY)
    assert requisito.estado == estado


def test_pocos_anios_en_el_puesto():
    cv = "Experiencia\nAnalista funcional 01/2025 - 12/2025\nDependienta 01/2015 - 12/2024"
    requisitos = comprobar_requisitos(cv, "Requisitos\n3 años de experiencia como Analista Funcional", HOY)
    assert [r.estado for r in requisitos] == [CUMPLE, RIESGO]  # 11 años en total, pero 1 de analista


def test_oferta_con_requisitos_en_lista():
    """Una oferta real de Product Owner de la que antes solo salía un requisito."""
    oferta = """Requisitos
Imprescindible
Experiencia de al menos 3 años en funciones relacionadas con Product Owner Proxy.
Conocimientos de Java J2EE, XML, XSL, CSS y JavaScript.
Conocimientos de SQL, SOAP, APIs REST y webservices.
Deseable
Experiencia con Git y Nexus.
Conocimientos de DevOps, ALM y Robot Framework."""
    requisitos = comprobar_requisitos("SQL", oferta, HOY)
    assert [r.obligatorio for r in requisitos] == [True] * 4 + [False] * 2
    assert {"Java EE", "XML", "XSL", "SOAP", "Servicios web", "Nexus", "ALM", "Robot Framework"} <= nombres(
        comparar_palabras("", oferta)
    )


# --- Caso de la oferta de analista funcional (con un CV inventado) ---

OFERTA_ANALISTA = """Buscamos un profesional con experiencia en análisis funcional en entornos Java, participando en la
definición de requisitos, documentación funcional y validación de soluciones.
Responsabilidades
Documentar requisitos funcionales junto a usuarios y negocio.
Elaborar historias de usuario y criterios de aceptación.
Participar en el refinamiento y en las ceremonias Agile.
Asegurar el cumplimiento de los requisitos definidos.
Requisitos
Experiencia previa como Analista Funcional en proyectos de desarrollo de software.
Experiencia en análisis, documentación y gestión de requisitos funcionales.
Experiencia trabajando en entornos tecnológicos basados en Java.
Experiencia en proyectos gestionados mediante metodologías Agile/Scrum.
Capacidad para interactuar con usuarios, áreas de negocio y equipos técnicos.
Perfil proactivo, resolutivo, con buenas habilidades de comunicación y orientación al cliente.
Ofrecemos
Contrato indefinido."""

CV_ANALISTA = """Marta Inventada
Análisis funcional · Consultoría IT
Experiencia
Prácticas en consultoría · Empresa Ficticia 01/2025 - 07/2025
- Toma de requisitos en un equipo Scrum.
- Nexo entre usuarios, negocio y el equipo de desarrollo.
Representante de startup · Startup Imaginaria · Feria Inventada
- Presentación del producto a inversores.
Dependienta · Tienda Ejemplo 01/2022 - 12/2023
- Atención al cliente.
Competencias, idiomas y certificaciones
Java, SQL
Iniciativa y autonomía. Comunicación y adaptación."""


@pytest.fixture
def analista():
    return analizar(DocumentoCV(CV_ANALISTA, enlaces=["https://example.com/prototipo"]), OFERTA_ANALISTA, HOY)


def test_solo_puntua_la_lista_de_requisitos(analista):
    estados = [r.estado for r in analista.requisitos]
    assert estados == [RIESGO, CUMPLE, MENCIONADO, CUMPLE, PARCIAL, CUMPLE]
    assert "Nexo entre usuarios" in analista.requisitos[4].detalle  # enseña la línea más parecida


def test_saca_expresiones_y_no_verbos(analista):
    assert {"Historias de usuario", "Criterios de aceptación", "Refinamiento", "Ceremonias ágiles"} <= nombres(
        analista.faltan
    )
    texto = "Colaborar con equipos técnicos, participando en la documentación. Colaborar con equipos técnicos."
    assert otras_palabras_frecuentes("", texto) == [("equipos técnicos", 2)]  # con su tilde y sin verbos
    assert otras_palabras_frecuentes("", "Buscar soluciones. Definir soluciones.") == []  # suelta no dice nada


def test_reconoce_lo_mismo_con_otras_palabras(analista):
    assert {"Proactividad", "Habilidades de comunicación", "Orientación al cliente"} <= nombres(analista.encontradas)


def test_lo_personal_pesa_menos(analista):
    peso = {p.nombre: p.peso for p in analista.palabras}
    assert peso["Proactividad"] < peso["Criterios de aceptación"] < peso["Requisitos funcionales"]
    assert [peso_requisito(r) for r in analista.requisitos] == [2, 2, 2, 2, 2, 1]  # el último es "proactivo..."


@pytest.mark.parametrize("linea, estado", [
    ("Nexo entre una ONG y el equipo de desarrollo", PARCIAL),
    ("Enlace entre una ONG y el equipo de desarrollo", PARCIAL),
    ("Presenté informes a usuarios, negocio y equipos", PARCIAL),  # tres palabras en común
    ("Cajera en un supermercado", REVISAR),
])
def test_algo_parecido_en_la_experiencia_vale_la_mitad(linea, estado):
    oferta = "Requisitos\nCapacidad para interactuar con usuarios, áreas de negocio y equipos técnicos"
    [requisito] = comprobar_requisitos("Experiencia\n- " + linea, oferta, HOY)
    assert requisito.estado == estado
    assert (linea in requisito.detalle) == (estado == PARCIAL)
    # Lo mismo, pero dicho en el perfil, no demuestra nada.
    [en_perfil] = comprobar_requisitos("Perfil\n" + linea, oferta, HOY)
    assert en_perfil.estado == REVISAR


def test_repetir_una_palabra_no_sube_la_nota():
    oferta = "Requisitos\nConocimientos de Java"
    una = analizar(DocumentoCV("Habilidades\nJava"), oferta, HOY)
    tres = analizar(DocumentoCV("Perfil\nJava\nFormación\nJava\nHabilidades\nJava"), oferta, HOY)
    for antes, despues in zip(una.puntuacion.partes[:2], tres.puntuacion.partes[:2]):
        assert antes.nota == despues.nota


def test_la_cita_ensena_la_palabra_que_demuestra():
    larga = "Resolver incidencias de campañas. Trabajar con " + "muchas cosas distintas, " * 8 + "todo con Scrum y Jira."
    cita = citar(larga, "Scrum")
    assert "Scrum" in cita and "incidencias" not in cita and len(cita) < 120


def test_ensena_la_frase_entera():
    [palabra] = comparar_palabras("Experiencia\n- Enlace entre una ONG y el equipo.", "Trato con stakeholders")
    assert (palabra.en_cv, palabra.frase) == ("Enlace entre", "«Enlace entre una ONG y el equipo»")


def test_la_cita_del_titular_no_arrastra_el_correo():
    [palabra] = comparar_palabras("Ana\nAnálisis funcional\nana@example.com | 600 000 000", "Análisis funcional")
    assert palabra.frase == "«Análisis funcional»"


def test_el_informe_dice_si_el_titular_nombra_el_puesto(analista):
    assert "la cabecera de tu CV no lo dice" in crear_informe(analista)
    con_titular = DocumentoCV(CV_ANALISTA.replace("Análisis funcional ·", "Analista Funcional ·"))
    assert "la cabecera de tu CV sí lo dice" in crear_informe(analizar(con_titular, OFERTA_ANALISTA, HOY))


def test_avisos_de_titulo_fecha_y_enlace(analista):
    formato = {c.nombre: c for c in analista.formato}
    assert "mezcla" in formato["Títulos de sección"].detalle
    assert "Startup Imaginaria" in formato["Fechas"].detalle
    assert formato["Enlaces"].estado == AVISO


def test_la_direccion_visible_no_da_aviso():
    assert formato_de("www.example.com/Prototipo", enlaces=["https://example.com/prototipo/"])["Enlaces"] == BIEN


def test_enlace_escondido_con_otro_a_la_vista_solo_informa():
    """El aviso completo, sin ninguna dirección escrita, está en test_avisos_de_titulo_fecha_y_enlace."""
    enlaces = ["https://example.com/prototipo", "https://linkedin.com/in/inventada"]
    assert formato_de("linkedin.com/in/inventada\nVer prototipo", enlaces=enlaces)["Enlaces"] == INFO
    assert formato_de("ana@example.com\nVer prototipo", enlaces=enlaces)["Enlaces"] == AVISO


def test_foto_pequena_no_da_aviso():
    assert formato_de("hola", imagenes=1, fotos=1)["Imágenes"] == BIEN


def test_sugiere_el_titular_y_no_repite(analista):
    lista = sugerencias(analista)
    assert any("Analista Funcional" in s and "cabecera" in s for s in lista)
    assert len(lista) == len(set(lista))


def test_la_nota_se_puede_repetir_a_mano(analista):
    """Sumo los puntos de cada fila, como haría alguien con el informe delante."""
    requisitos = 100 * sum(map(puntos_requisito, analista.requisitos)) / sum(map(peso_requisito, analista.requisitos))
    palabras = 100 * sum(p.peso for p in analista.encontradas) / sum(p.peso for p in analista.palabras)
    formato = 100 * sum({BIEN: 1, INFO: 1, AVISO: 0.5, ERROR: 0}[c.estado] for c in analista.formato) / len(analista.formato)
    assert analista.puntuacion.total == round(palabras * 0.5 + requisitos * 0.3 + formato * 0.2)
    assert numero(requisitos) in crear_informe(analista)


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
        "Análisis de datos": (CUMPLE, True),
        "Python y SQL": (CUMPLE, True),
        "Power BI o Tableau": (CUMPLE, True),
        "Excel avanzado": (CUMPLE, True),
        "Control de versiones con Git": (NO_CUMPLE, True),
        "Conocimientos de AWS y Docker": (NO_CUMPLE, False),
        "Experiencia con metodologías ágiles": (NO_CUMPLE, False),
    }
    assert all(c.estado == BIEN for c in ejemplo.formato)


def test_informe(ejemplo):
    informe = crear_informe(ejemplo)
    assert f"{ejemplo.puntuacion.total} / 100" in informe
    assert "no la puntuación de un ATS real" in informe
    assert any("de verdad" in s for s in sugerencias(ejemplo))
