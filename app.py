"""Pantalla web de mi app. La abro con:  streamlit run app.py"""

from pathlib import Path

import streamlit as st

from ats_check.analysis import analizar
from ats_check.extract import ErrorLectura, leer_cv, leer_oferta
from ats_check.report import ICONOS, NOTA, crear_informe, sugerencias

EJEMPLOS = Path(__file__).parent / "samples"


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
    try:
        st.session_state.analisis = analizar(leer_cv(pdf), oferta)
        st.session_state.nombre = nombre
    except ErrorLectura as error:
        st.session_state.error = str(error)


def mostrar_entrada():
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


def mostrar_resumen(analisis):
    total, *columnas = st.columns(4)
    total.metric("Puntuación aproximada", f"{analisis.puntuacion.total} / 100", border=True)
    for columna, parte in zip(columnas, analisis.puntuacion.partes):
        nota = "Sin datos" if parte.nota is None else f"{parte.nota:.0f} / 100"
        columna.metric(f"{parte.nombre} (peso {parte.peso:.0f} %)", nota, border=True, help=parte.explicacion)
    st.caption(NOTA)


def mostrar_sugerencias(analisis):
    lista = sugerencias(analisis)
    if lista:
        st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(lista, 1)))
    else:
        st.success("No hay cambios que sugerir.")


def mostrar_palabras(analisis):
    if not analisis.palabras:
        st.info("No reconozco habilidades en la oferta. Puedes añadir las de tu sector en data/skills.json.")
    if analisis.faltan:
        st.subheader("Faltan en tu CV")
        st.dataframe(
            [{"Palabra": p.en_oferta, "Importancia": p.importancia, "Veces en la oferta": p.veces,
              "Categoría": p.categoria} for p in analisis.faltan],
            hide_index=True,
        )
    if analisis.encontradas:
        st.subheader("Ya están en tu CV")
        st.dataframe(
            [{"En la oferta": p.en_oferta, "En tu CV": p.en_cv, "Importancia": p.importancia}
             for p in analisis.encontradas],
            hide_index=True,
        )
    if analisis.otras_palabras:
        st.subheader("Otras palabras repetidas en la oferta")
        st.write(", ".join(f"{palabra} ({veces})" for palabra, veces in analisis.otras_palabras))
        st.caption("No cuentan para la puntuación. Mira si alguna describe algo que haces.")


def mostrar_requisitos(analisis):
    if not analisis.requisitos:
        st.info("No encuentro años de experiencia, idiomas ni titulación en la oferta.")
    for r in analisis.requisitos:
        tipo = "obligatorio" if r.obligatorio else "deseable"
        st.markdown(f"{ICONOS[r.estado]} **{r.pedido}** ({tipo}): {r.estado}  \n{r.detalle}")


def mostrar_formato(analisis):
    for c in analisis.formato:
        extra = f"  \n{c.sugerencia}" if c.sugerencia else ""
        st.markdown(f"{ICONOS[c.estado]} **{c.nombre}**: {c.detalle}{extra}")


def mostrar_texto(analisis):
    st.write("Este es el texto que se extrae de tu PDF. Si aquí sale desordenado, es probable que a un ATS también.")
    st.code(analisis.documento.texto or "(El PDF no tiene texto)", language=None, wrap_lines=True)


st.set_page_config(page_title="ATS-Check", page_icon="📄", layout="wide")
st.title("ATS-Check")
st.write("Compara tu CV con una oferta: qué palabras faltan, qué requisitos cumples y si el PDF se lee bien.")

mostrar_entrada()

if "error" in st.session_state:
    st.error(st.session_state.error)

if "analisis" in st.session_state:
    resultado = st.session_state.analisis
    st.divider()
    st.header(f"Resultado: {st.session_state.nombre}")
    mostrar_resumen(resultado)

    apartados = {
        "Cambios sugeridos": mostrar_sugerencias,
        "Palabras clave": mostrar_palabras,
        "Requisitos": mostrar_requisitos,
        "Formato": mostrar_formato,
        "Lo que lee el ATS": mostrar_texto,
    }
    for pestana, mostrar in zip(st.tabs(list(apartados)), apartados.values()):
        with pestana:
            mostrar(resultado)

    st.download_button("Descargar informe", crear_informe(resultado), "informe.md", "text/markdown")
