"""Pantalla web de mi app. La abro con:  streamlit run app.py

Los colores y las fuentes están en estilos.css y en .streamlit/config.toml.
"""

import re
from html import escape
from pathlib import Path

import streamlit as st

from ats_check.analysis import analizar
from ats_check.extract import ErrorLectura, leer_cv, leer_oferta
from ats_check.format_checks import AVISO, BIEN, INFO
from ats_check.report import NOTA, SIN_NOTA, aviso_techo, aviso_titular, crear_informe, cuenta_final, sugerencias
from ats_check.requirements_check import CUMPLE, MENCIONADO, PARCIAL, REVISAR
from ats_check.scoring import numero, peso_requisito, puntos_requisito

CARPETA = Path(__file__).parent
EJEMPLOS = CARPETA / "samples"

# Clase de estilos.css para cada estado. Lo que no está aquí se pinta como "mal".
CLASE_ESTADO = {
    CUMPLE: "bien", BIEN: "bien", INFO: "bien",
    PARCIAL: "duda", MENCIONADO: "duda", REVISAR: "duda", AVISO: "duda",
}


# --- Analizar ---------------------------------------------------------------------------------

def cargar_ejemplo():
    """Carga la oferta y el CV que me inventé para enseñar la app sin usar datos reales."""
    st.session_state.oferta = leer_oferta(EJEMPLOS / "oferta_ejemplo.txt")
    ejecutar((EJEMPLOS / "cv_ejemplo.pdf").read_bytes(), st.session_state.oferta, "CV de ejemplo")


def ejecutar(pdf, oferta, nombre):
    """Analiza y guarda el resultado en la sesión.

    Streamlit vuelve a ejecutar todo el archivo con cada clic; si no lo guardo, se pierde.
    """
    st.session_state.pop("analisis", None)
    st.session_state.pop("error", None)
    if re.fullmatch(r"\s*(?:https?://|www\.)\S+\s*", oferta):
        st.session_state.error = "Has pegado un enlace. Abre la oferta, copia su texto y pégalo aquí."
        return
    try:
        st.session_state.analisis = analizar(leer_cv(pdf), oferta)
        st.session_state.nombre = nombre
        st.session_state.bajar = True
    except ErrorLectura as error:
        st.session_state.error = str(error)


# --- Piezas que repito ------------------------------------------------------------------------

def seccion(nombre):
    """Franja de color a todo el ancho. Su fondo está en estilos.css (.st-key-seccion_...)."""
    return st.container(key=f"seccion_{nombre}")


def titular(texto, clases="", nivel=2):
    """Titular grande. Lo que va entre <em> sale en cursiva y en rosa: solo palabras sueltas."""
    st.html(f'<h{nivel} class="titular {clases}">{texto}</h{nivel}>')


def filas(datos):
    """Lista de tarjetas. Cada dato es (estado, título, líneas de detalle).

    Uso escape() porque parte del texto viene del CV y de la oferta.
    """
    tarjetas = []
    for estado, nombre, detalles in datos:
        parrafos = "".join(f"<p>{escape(d)}</p>" for d in detalles if d)
        tarjetas.append(
            f'<div class="fila"><span class="estado {CLASE_ESTADO.get(estado, "mal")}">{escape(estado)}</span>'
            f"<div><strong>{escape(nombre)}</strong>{parrafos}</div></div>"
        )
    st.html(f'<div class="filas">{"".join(tarjetas)}</div>')


def tabla(columnas, datos):
    """Tabla propia: en la de Streamlit no puedo controlar el contraste de la cabecera."""
    cabecera = "".join(f'<th scope="col">{escape(c)}</th>' for c in columnas)
    cuerpo = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in fila) + "</tr>" for fila in datos)
    st.html(f'<div class="tabla"><table><thead><tr>{cabecera}</tr></thead><tbody>{cuerpo}</tbody></table></div>')


# --- Secciones --------------------------------------------------------------------------------

def mostrar_portada():
    with seccion("portada"):
        izquierda, derecha = st.columns([3, 2], gap="large")
        with izquierda:
            st.html('<p class="marca">ATS-Check</p>')
            titular("Tu CV, antes de pasar el <em>filtro</em>", "claro", nivel=1)
            st.html(
                '<p class="entradilla">Compáralo con una oferta: qué palabras faltan, qué requisitos cumples '
                "y si el PDF se lee bien.</p>"
            )
        with derecha:
            # El CV de una persona inventada, escrito como código y corregido a mano.
            # El 76 es simbólico: la nota que tomo como buena. Es el mismo número del icono.
            lineas = [
                "<i>class</i> <b>Ana</b>(Analista):",
                "    experiencia = [",
                "        <mark>\"Power BI\"</mark>,",
                "        <mark>\"SQL\"</mark>,",
                "    ]",
                "    habilidades = {",
                "        <mark>\"Python\"</mark>: <i>True</i>,",
                "        <mark>\"Excel\"</mark>: <i>True</i>,",
                '        <span class="rodeado">"Tableau": <i>False</i></span>',
                "    }",
                "    formacion = <mark>\"Estadística\"</mark>",
                "    idiomas = [<mark>\"Inglés\"</mark>]",
            ]
            codigo = "".join(f"<li>{linea}</li>" for linea in lineas)
            st.html(
                '<div class="hoja" aria-hidden="true"><div class="anillo mini" style="--nota: 76"><b>76</b></div>'
                f'<p class="archivo">cv_ana.py</p><ol>{codigo}</ol><p class="a-mano">te falta esta</p></div>'
            )


def mostrar_entrada():
    with seccion("entrada"), st.container(key="panel"):
        izquierda, derecha = st.columns(2, gap="large")
        with izquierda:
            archivo = st.file_uploader("Tu CV en PDF", type="pdf")
            st.caption("El CV se analiza en memoria. No se guarda ni se envía a ningún servicio externo.")
        with derecha:
            oferta = st.text_area("Texto de la oferta", key="oferta", height=220,
                                  placeholder="Pega aquí la oferta completa, con sus requisitos")

        with st.container(horizontal=True):
            if st.button("Analizar", type="primary"):
                if archivo is None or not oferta.strip():
                    st.session_state.pop("analisis", None)
                    st.session_state.error = "Sube tu CV en PDF y pega el texto de la oferta."
                else:
                    ejecutar(archivo.getvalue(), oferta, archivo.name)
            st.button("Probar con un ejemplo", on_click=cargar_ejemplo)

        if "error" in st.session_state:
            st.error(st.session_state.error)


def _puntos_parte(parte):
    if not parte.maximo:
        return ""
    return f"Consigues {numero(parte.conseguidos)} de {numero(parte.maximo)}. Peso: {numero(parte.peso)} %."


def mostrar_resumen(analisis, nombre):
    partes = []
    for parte in analisis.puntuacion.partes:
        nota = '<b class="sin">Sin datos</b>' if parte.nota is None else f"<b>{parte.nota:.0f}</b>"
        partes.append(
            f'<div class="parte"><h3>{parte.nombre}</h3>{nota}'
            f"<p>{escape(parte.explicacion)}. {_puntos_parte(parte)}</p></div>"
        )
    if analisis.puntuacion.comparada:
        total, pie = analisis.puntuacion.total, "sobre 100, aproximado"
        cuenta = f"Puntos: {cuenta_final(analisis.puntuacion)}. {aviso_techo(analisis.puntuacion)}"
    else:
        total, pie, cuenta = "–", "sin nota", SIN_NOTA
    with seccion("resultado"):
        titular("Tu <em>resultado</em>", "claro")
        st.html(
            f'<div class="resumen"><p class="total"><strong>{total}</strong>'
            f'{pie}<br>{escape(nombre)}</p><div class="partes">{"".join(partes)}</div></div>'
            f'<p class="cuenta">{escape(cuenta)}</p>'
        )


def mostrar_sugerencias(analisis):
    with seccion("sugerencias"):
        titular("Cambios <em>sugeridos</em>")
        lista = sugerencias(analisis)
        if lista:
            # En HTML y con escape(): las sugerencias citan el CV, y un "*" o un enlace rompería el Markdown.
            st.html(f'<ol>{"".join(f"<li><span>{escape(s)}</span></li>" for s in lista)}</ol>')
        else:
            st.write("No hay cambios que sugerir.")
        st.download_button("Descargar informe", crear_informe(analisis), "informe.md", "text/markdown")


def mostrar_palabras(analisis):
    if not analisis.palabras:
        st.info("No reconozco habilidades en la oferta. Puedes añadir las de tu sector en data/skills.json.")
    if analisis.faltan:
        st.subheader("Faltan en tu CV", anchor=False)
        tabla(
            ["Palabra", "En la oferta", "Importancia", "Puntos", "Categoría"],
            [(p.nombre, p.en_oferta, p.importancia, f"0 de {numero(p.peso)}", p.categoria) for p in analisis.faltan],
        )
    if analisis.encontradas:
        st.subheader("Ya están en tu CV", anchor=False)
        tabla(
            ["Palabra", "En tu CV", "Secciones", "Importancia", "Puntos"],
            [(p.nombre, p.frase, p.sitios, p.importancia, numero(p.peso)) for p in analisis.encontradas],
        )
    if analisis.otras_palabras:
        st.subheader("Otros temas repetidos en la oferta", anchor=False)
        st.write(", ".join(f"{palabra} ({veces})" for palabra, veces in analisis.otras_palabras))
        st.caption("No cuentan para la puntuación. Mira si alguno describe algo que haces.")


def mostrar_requisitos(analisis):
    if not analisis.requisitos:
        st.info("No encuentro requisitos en la oferta.")
    filas(
        (r.estado, r.pedido, [
            r.detalle,
            f"{'Obligatorio' if r.obligatorio else 'Deseable'}: "
            f"{numero(puntos_requisito(r))} de {numero(peso_requisito(r))} puntos.",
        ])
        for r in analisis.requisitos
    )
    if aviso_titular(analisis):
        st.caption(aviso_titular(analisis))
    if analisis.ignoradas:
        with st.expander(f"Frases de la oferta que no he tenido en cuenta ({len(analisis.ignoradas)})"):
            st.caption("Creo que hablan de la empresa o de lo que ofrece. Si ves un requisito, la app se ha equivocado.")
            st.html(f'<ul>{"".join(f"<li>{escape(frase)}</li>" for frase in analisis.ignoradas)}</ul>')


def mostrar_formato(analisis):
    filas((c.estado, c.nombre, [c.detalle, c.sugerencia]) for c in analisis.formato)


def mostrar_texto(analisis):
    st.write("Este es el texto que se extrae de tu PDF. Si aquí sale desordenado, es probable que a un ATS también.")
    st.code(analisis.documento.texto or "(El PDF no tiene texto)", language=None, wrap_lines=True)


def mostrar_detalle(analisis):
    apartados = {
        "Palabras clave": mostrar_palabras,
        "Requisitos": mostrar_requisitos,
        "Formato": mostrar_formato,
        "Lo que lee el ATS": mostrar_texto,
    }
    with seccion("detalle"):
        titular("Todo el <em>detalle</em>")
        for pestana, mostrar in zip(st.tabs(list(apartados)), apartados.values()):
            with pestana:
                mostrar(analisis)


def mostrar_pie():
    with seccion("pie"):
        izquierda, derecha = st.columns([1, 1], gap="large", vertical_alignment="center")
        with izquierda:
            titular("Diseñado y programado por <em>Laura</em>", "claro")
            st.html(
                f'<p class="nota">{NOTA}</p>'
                '<p class="nota">Añade a tu CV solo palabras que sean verdad en tu caso.</p>'
            )
        with derecha:
            st.html(
                '<div class="autora"><p class="autora-cabecera">Hecho por</p>'
                '<p class="autora-nombre">Laura Szmigielska</p><p>Graduada en Sistemas de Información</p>'
                "<dl><div><dt>proyecto</dt><dd>ATS-Check</dd></div><div><dt>lenguaje</dt><dd>Python</dd></div></dl></div>"
            )


def bajar_al_resultado():
    """Baja la página hasta el resultado, que si no queda fuera de la pantalla."""
    st.html(
        "<script>document.querySelector('.st-key-seccion_resultado')?.scrollIntoView()</script>",
        unsafe_allow_javascript=True,
    )


# --- Página -----------------------------------------------------------------------------------

st.set_page_config(page_title="ATS-Check", page_icon=CARPETA / "static" / "icono.png", layout="wide")
st.html(CARPETA / "estilos.css")

mostrar_portada()
mostrar_entrada()
if "analisis" in st.session_state:
    mostrar_resumen(st.session_state.analisis, st.session_state.nombre)
    mostrar_sugerencias(st.session_state.analisis)
    mostrar_detalle(st.session_state.analisis)
mostrar_pie()
if st.session_state.pop("bajar", False):
    bajar_al_resultado()
