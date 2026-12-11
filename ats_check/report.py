"""Aquí escribo el informe final en Markdown y la lista de cambios sugeridos."""

from .format_checks import AVISO, BIEN, ERROR
from .requirements_check import CUMPLE, NO_CUMPLE, REVISAR

ICONOS = {CUMPLE: "✅", REVISAR: "❔", NO_CUMPLE: "❌", BIEN: "✅", AVISO: "⚠️", ERROR: "❌"}

NOTA = (
    "Es una aproximación, no la puntuación de un ATS real: cada uno funciona distinto "
    "y ninguno publica su fórmula."
)


def sugerencias(analisis):
    """Cambios sugeridos, del más al menos importante."""
    lista = []
    # 1. Empiezo por los errores de formato: si el CV no se lee, lo demás da igual.
    lista += [c.sugerencia for c in analisis.formato if c.estado == ERROR]
    if not analisis.documento.tiene_texto:
        return lista

    # 2. Palabras importantes que faltan.
    for importancia, intro in (("alta", "La oferta pide"), ("media", "La oferta menciona")):
        faltan = [p.en_oferta for p in analisis.faltan if p.importancia == importancia]
        if faltan:
            lista.append(f"{intro} {_unir(faltan)}. Añade solo lo que sepas hacer de verdad, con un ejemplo.")

    # 3. Requisitos dudosos (los que no se cumplen no se arreglan cambiando el texto).
    lista += [f"{r.pedido}: {r.detalle}" for r in analisis.requisitos if r.estado == REVISAR]

    # 4. Palabras que están, pero escritas de otra forma.
    for p in analisis.encontradas:
        if p.escrita_distinto:
            lista.append(f"La oferta dice «{p.en_oferta}» y tu CV «{p.en_cv}». Usa también la forma de la oferta.")

    # 5. Avisos de formato.
    lista += [c.sugerencia for c in analisis.formato if c.estado == AVISO]
    return lista


def crear_informe(analisis):
    """Devuelve el informe completo como texto Markdown."""
    p = analisis.puntuacion
    lineas = ["# Informe de ATS-Check", "", f"**Puntuación aproximada: {p.total} / 100**", "", f"> {NOTA}", ""]

    lineas += ["## De dónde sale la puntuación", "", "| Parte | Nota | Peso | Puntos | Por qué |", "|---|---|---|---|---|"]
    for parte in p.partes:
        nota = "-" if parte.nota is None else f"{parte.nota:.0f}"
        lineas.append(f"| {parte.nombre} | {nota} | {parte.peso:.0f} % | {parte.puntos:.0f} | {parte.explicacion} |")

    lineas += ["", "## Cambios sugeridos", ""]
    lineas += [f"{i}. {s}" for i, s in enumerate(sugerencias(analisis), 1)] or ["No hay cambios que sugerir."]

    lineas += ["", "## Palabras clave que faltan", ""]
    if analisis.faltan:
        lineas += ["| Palabra | Importancia | Veces en la oferta |", "|---|---|---|"]
        lineas += [f"| {w.en_oferta} | {w.importancia} | {w.veces} |" for w in analisis.faltan]
    elif analisis.palabras:
        lineas.append("No falta ninguna.")
    else:
        lineas.append("No reconozco habilidades en la oferta. Puedes añadir las de tu sector en `data/skills.json`.")

    if analisis.encontradas:
        lineas += ["", "## Palabras clave que ya tienes", ""]
        lineas.append(", ".join(w.en_oferta for w in analisis.encontradas) + ".")

    if analisis.otras_palabras:
        lineas += ["", "## Otras palabras repetidas en la oferta", "",
                   "No cuentan para la puntuación. Mira si alguna describe algo que haces.", ""]
        lineas.append(", ".join(f"{palabra} ({veces})" for palabra, veces in analisis.otras_palabras) + ".")

    lineas += ["", "## Requisitos", ""]
    if analisis.requisitos:
        lineas += ["| Requisito | Tipo | Resultado | Detalle |", "|---|---|---|---|"]
        for r in analisis.requisitos:
            tipo = "Obligatorio" if r.obligatorio else "Deseable"
            lineas.append(f"| {r.pedido} | {tipo} | {ICONOS[r.estado]} {r.estado} | {r.detalle} |")
    else:
        lineas.append("No encuentro años de experiencia, idiomas ni titulación en la oferta.")

    lineas += ["", "## Formato", "", "| Comprobación | Resultado | Detalle |", "|---|---|---|"]
    lineas += [f"| {c.nombre} | {ICONOS[c.estado]} {c.estado} | {c.detalle} |" for c in analisis.formato]
    return "\n".join(lineas) + "\n"


def _unir(palabras):
    """["A", "B", "C"] -> "A, B y C"."""
    if len(palabras) == 1:
        return palabras[0]
    return ", ".join(palabras[:-1]) + " y " + palabras[-1]
