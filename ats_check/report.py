"""Aquí escribo el informe final en Markdown y la lista de cambios sugeridos."""

from .format_checks import AVISO, BIEN, ERROR, INFO
from .evidence import citar
from .requirements_check import CUMPLE, MENCIONADO, NO_CUMPLE, PARCIAL, REVISAR, RIESGO
from .scoring import VALOR_FORMATO, numero, peso_requisito, puntos_requisito

ICONOS = {CUMPLE: "✅", PARCIAL: "🟡", MENCIONADO: "🟡", REVISAR: "❔", NO_CUMPLE: "❌", RIESGO: "⚠️",
          BIEN: "✅", INFO: "ℹ️", AVISO: "⚠️", ERROR: "❌"}

NOTA = (
    "Es una aproximación, no la puntuación de un ATS real: cada uno funciona distinto "
    "y ninguno publica su fórmula."
)

SIN_NOTA = (
    "No hay nota: no he encontrado en la oferta nada que comparar con tu CV. "
    "Comprueba que has pegado el texto completo, con sus requisitos. Abajo tienes solo la revisión del formato."
)


def sugerencias(analisis):
    """Cambios sugeridos, del más al menos importante."""
    lista = []
    # 1. Empiezo por los errores de formato: si el CV no se lee, lo demás da igual.
    lista += [c.sugerencia for c in analisis.formato if c.estado == ERROR]
    if not analisis.documento.tiene_texto:
        return lista

    # 2. Lo que puede dejarte fuera aunque el resto esté perfecto.
    for r in analisis.requisitos:
        if r.estado == RIESGO:
            lista.append(
                f"Ojo con «{_corta(r.pedido)}». {r.detalle} Si lo has hecho con otro nombre, dilo en Experiencia; "
                "si no, cuenta con que es un punto débil."
            )

    # 3. Palabras importantes que faltan.
    for importancia, intro in (("alta", "La oferta pide"), ("media", "La oferta menciona")):
        faltan = [p.en_oferta for p in analisis.faltan if p.importancia == importancia]
        if faltan:
            lista.append(f"{intro} {_unir(faltan)}, y no hay rastro en tu CV. "
                         "Añade solo lo que sepas hacer de verdad, con un ejemplo.")

    # 4. Palabras que están, pero sin un ejemplo que las respalde.
    sin_ejemplo = [p for p in analisis.encontradas
                   if p.importancia != "baja" and not p.demostrada and not p.personal]
    if sin_ejemplo:
        lista.append(f"{_unir([f'{p.nombre} (en {p.sitios})' for p in sin_ejemplo])}: tu CV lo nombra, pero no dice "
                     "dónde lo has usado. Nombrarlo más veces no sube la nota; lo que suma es un ejemplo en Experiencia "
                     "o Proyectos, si lo tienes.")

    # 5. Idiomas o años que no puedo confirmar. Las habilidades ya han salido antes.
    lista += [f"{r.pedido}: {r.detalle}" for r in analisis.requisitos
              if r.estado == REVISAR and r.tipo not in ("Habilidad", "Otro")]

    # 6. El titular.
    if not analisis.puesto_en_titular:
        lista.append(f"El puesto es «{analisis.puesto}» y la cabecera de tu CV no lo dice. "
                     "Ponlo en el titular si encaja con tu perfil, sin atribuirte un cargo que no has tenido.")

    # 7. Palabras que están, pero escritas de otra forma.
    distintas = [f"tú «{p.en_cv}» (en {p.sitios}), la oferta «{p.en_oferta}»"
                 for p in analisis.encontradas if p.escrita_distinto]
    if distintas:
        lista.append(f"Ya dices cosas parecidas con otras palabras: {'; '.join(distintas)}. "
                     "Si en tu caso es lo mismo, usa también la forma de la oferta.")

    # 8. Avisos de formato.
    lista += [c.sugerencia for c in analisis.formato if c.estado == AVISO]
    return list(dict.fromkeys(lista))


def aviso_titular(analisis):
    """Confirma si la cabecera nombra el puesto. Es solo información: no puntúa."""
    if not analisis.puesto:
        return ""
    si = "sí" if analisis.puesto_en_titular else "no"
    return f"Titular: la oferta busca «{analisis.puesto}» y la cabecera de tu CV {si} lo dice. No cuenta para la nota."


def cuenta_final(puntuacion):
    """La suma a la vista: "37,3 + 22,1 + 20 ≈ 79"."""
    return " + ".join(numero(p.puntos) for p in puntuacion.partes if p.maximo) + f" ≈ {puntuacion.total}"


def aviso_techo(puntuacion):
    """Explica lo pendiente, o devuelve "" si no hay nada pendiente."""
    if puntuacion.techo == puntuacion.total:
        return ""
    return f"Lo que está «por confirmar» suma 0. Si lo cumples todo, tu nota sería {puntuacion.techo}."


def crear_informe(analisis):
    """Devuelve el informe completo como texto Markdown."""
    p = analisis.puntuacion
    lineas = ["# Informe de ATS-Check", "",
              f"**Puntuación aproximada: {p.total} / 100**" if p.comparada else f"**{SIN_NOTA}**", ""]
    if aviso_techo(p):
        lineas += [aviso_techo(p), ""]
    lineas += [f"> {NOTA}", ""]

    lineas += ["## De dónde sale la puntuación", "",
               "| Parte | Consigues | Nota | Peso | Puntos | Por qué |", "|---|---|---|---|---|---|"]
    for parte in p.partes:
        if parte.maximo:
            lineas.append(
                f"| {parte.nombre} | {numero(parte.conseguidos)} de {numero(parte.maximo)} | {numero(parte.nota)} "
                f"| {numero(parte.peso)} % | {numero(parte.puntos)} | {parte.explicacion} |"
            )
        else:
            lineas.append(f"| {parte.nombre} | - | - | 0 % | 0 | {parte.explicacion} |")
    if p.comparada:
        lineas += ["", f"Nota = consigues ÷ máximo × 100. Puntos = nota × peso. Total: {cuenta_final(p)}.", "",
                   "Los puntos de cada fila están en las tablas de abajo, para que puedas repetir la cuenta."]

    lineas += ["", "## Cambios sugeridos", ""]
    lineas += [f"{i}. {s}" for i, s in enumerate(sugerencias(analisis), 1)] or ["No hay cambios que sugerir."]

    lineas += ["", "## Palabras clave que faltan", ""]
    if analisis.faltan:
        lineas += ["| Palabra | En la oferta | Importancia | Puntos |", "|---|---|---|---|"]
        lineas += [f"| {w.nombre} | {w.en_oferta} | {w.importancia} | 0 de {numero(w.peso)} |" for w in analisis.faltan]
    elif analisis.palabras:
        lineas.append("No falta ninguna.")
    else:
        lineas.append("No reconozco habilidades en la oferta. Puedes añadir las de tu sector en `data/skills.json`.")

    if analisis.encontradas:
        lineas += ["", "## Palabras clave que ya tienes", "",
                   "| Palabra | En tu CV | Secciones | Importancia | Puntos |", "|---|---|---|---|---|"]
        lineas += [f"| {w.nombre} | {_celda(w.frase)} | {w.sitios} | {w.importancia} | {numero(w.peso)} de {numero(w.peso)} |"
                   for w in analisis.encontradas]

    if analisis.otras_palabras:
        lineas += ["", "## Otros temas repetidos en la oferta", "",
                   "No cuentan para la puntuación. Mira si alguno describe algo que haces.", ""]
        lineas.append(", ".join(f"{palabra} ({veces})" for palabra, veces in analisis.otras_palabras) + ".")

    lineas += ["", "## Requisitos", ""]
    if aviso_titular(analisis):
        lineas += [aviso_titular(analisis), ""]
    if analisis.requisitos:
        lineas += ["| Requisito | Tipo | Resultado | Puntos | Detalle |", "|---|---|---|---|---|"]
        for r in analisis.requisitos:
            tipo = "Obligatorio" if r.obligatorio else "Deseable"
            puntos = f"{numero(puntos_requisito(r))} de {numero(peso_requisito(r))}"
            lineas.append(f"| {_celda(r.pedido)} | {tipo} | {ICONOS[r.estado]} {r.estado} | {puntos} | {_celda(r.detalle)} |")
    else:
        lineas.append("No encuentro requisitos en la oferta.")

    lineas += ["", "## Formato", "", "| Comprobación | Resultado | Puntos | Detalle |", "|---|---|---|---|"]
    lineas += [f"| {c.nombre} | {ICONOS[c.estado]} {c.estado} | {numero(VALOR_FORMATO[c.estado])} de 1 | {_celda(c.detalle)} |"
               for c in analisis.formato]

    if analisis.ignoradas:
        lineas += ["", "## Lo que no he tenido en cuenta de la oferta", "",
                   "Creo que habla de la empresa o de lo que ofrece. Si aquí ves un requisito, la app se ha equivocado.", ""]
        lineas += [f"- {frase}" for frase in analisis.ignoradas]
    return "\n".join(lineas) + "\n"


def _celda(texto):
    """Escapo la barra "|" porque dentro de una tabla de Markdown separa columnas."""
    return texto.replace("|", "\\|")


def _corta(texto):
    return citar(texto, maximo=90).strip("«»")


def _unir(palabras):
    """["A", "B", "C"] -> "A, B y C"."""
    if len(palabras) == 1:
        return palabras[0]
    return ", ".join(palabras[:-1]) + " y " + palabras[-1]
