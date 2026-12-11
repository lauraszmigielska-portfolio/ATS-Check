"""Abro la app sin navegador y compruebo que los botones funcionan."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")


def test_boton_de_ejemplo():
    app = AppTest.from_file(APP, default_timeout=180).run()
    app.button[1].click().run()
    assert not app.exception
    assert app.metric[0].label == "Puntuación aproximada"
    assert [t.label for t in app.tabs][0] == "Cambios sugeridos"


def test_avisa_si_faltan_datos():
    app = AppTest.from_file(APP, default_timeout=180).run()
    app.button[0].click().run()
    assert not app.exception
    assert "Sube tu CV" in app.error[0].value
