"""Para usarlo desde la terminal:  python -m ats_check mi_cv.pdf oferta.txt"""

import argparse
import sys
from pathlib import Path

from .analysis import analizar
from .extract import ErrorLectura, leer_cv, leer_oferta
from .report import crear_informe


def main():
    opciones = argparse.ArgumentParser(prog="ats_check", description="Compara un CV en PDF con una oferta.")
    opciones.add_argument("cv", help="CV en PDF")
    opciones.add_argument("oferta", nargs="?", help="oferta en un archivo .txt")
    opciones.add_argument("--salida", default="informe.md", help="dónde guardar el informe (informe.md)")
    opciones.add_argument("--ver-texto", action="store_true", help="solo muestra el texto que se lee del PDF")
    args = opciones.parse_args()

    # Fuerzo UTF-8 porque la terminal de Windows puede fallar con los iconos del informe.
    sys.stdout.reconfigure(encoding="utf-8")

    try:
        documento = leer_cv(args.cv)
        if args.ver_texto:
            print(documento.texto or "(El PDF no tiene texto)")
            return
        if not args.oferta:
            opciones.error("falta el archivo de la oferta")
        oferta = leer_oferta(args.oferta)
    except ErrorLectura as error:
        sys.exit(f"Error: {error}")

    informe = crear_informe(analizar(documento, oferta))
    print(informe)
    Path(args.salida).write_text(informe, encoding="utf-8")
    print(f"Informe guardado en {args.salida}")


if __name__ == "__main__":
    main()
