"""Abro la app sin navegador y compruebo que los botones funcionan."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from ats_check.analysis import analizar
from ats_check.extract import DocumentoCV

APP = str(Path(__file__).parent.parent / "app.py")


def pulsar(app, texto):
    next(b for b in app.button if b.label == texto).click().run()


def test_boton_de_ejemplo():
    app = AppTest.from_file(APP, default_timeout=180).run()
    assert not app.tabs  # sin analizar no hay resultado
    pulsar(app, "Probar con un ejemplo")
    assert not app.exception
    assert app.session_state.analisis.puntuacion.total > 0
    assert [t.label for t in app.tabs] == ["Palabras clave", "Requisitos", "Formato", "Lo que lee el ATS"]


def test_sin_nada_que_comparar_no_pone_nota():
    app = AppTest.from_file(APP, default_timeout=180).run()
    pulsar(app, "Probar con un ejemplo")
    app.session_state.analisis = analizar(DocumentoCV("Python " * 30), "Hola, esto no es una oferta.")
    app.run()
    assert not app.exception
    resumen = next(h.proto.body for h in app.get("html") if 'class="resumen"' in h.proto.body)
    assert "sin nota" in resumen and "sobre 100" not in resumen


def test_avisa_si_faltan_datos():
    app = AppTest.from_file(APP, default_timeout=180).run()
    pulsar(app, "Analizar")
    assert not app.exception
    assert "Sube tu CV" in app.error[0].value
