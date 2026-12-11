# ATS-Check

Herramienta en Python que compara un CV en PDF con una oferta de empleo. Muestra qué texto lee un filtro automático (ATS), qué palabras clave faltan, qué requisitos se cumplen y qué problemas de formato tiene el CV.

![Pantalla de ATS-Check con el resultado del CV de ejemplo](docs/captura.png)

## Qué problema resuelve

Muchas empresas filtran los CV con un programa antes de que los lea una persona. Un CV en dos columnas, escaneado o con palabras distintas a las de la oferta puede quedarse fuera aunque el perfil encaje. ATS-Check ayuda a verlo antes de enviarlo.

**Regla de oro:** solo sugiere añadir palabras que sean verdad en tu caso.

## Instalación

Necesitas Python 3.10 o posterior. En Windows (PowerShell), dentro de la carpeta del proyecto:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

En macOS o Linux, cambia `.venv\Scripts\python` por `.venv/bin/python`.

## Uso

En Windows, haz doble clic en `Abrir ATS-Check.bat`. La primera vez instala lo necesario, así que puedes saltarte la instalación manual.

App web desde la terminal:

```powershell
.venv\Scripts\python -m streamlit run app.py
```

Terminal (muestra el informe y lo guarda en `informe.md`):

```powershell
.venv\Scripts\python -m ats_check samples\cv_ejemplo.pdf samples\oferta_ejemplo.txt
```

Para ver solo el texto que se lee del PDF:

```powershell
.venv\Scripts\python -m ats_check samples\cv_dos_columnas.pdf --ver-texto
```

## Ejemplo

Fragmento de la oferta:

```
Requisitos
- Al menos 2 años de experiencia en análisis de datos.
- Power BI o Tableau.
- Control de versiones con Git.
- Inglés B2.
```

Fragmento del informe:

```
Puntuación aproximada: 79 / 100

1. La oferta pide Git, y no hay rastro en tu CV. Añade solo lo que sepas hacer de verdad, con un ejemplo.
2. Ya dices cosas parecidas con otras palabras: tú «Project management» (en Experiencia),
   la oferta «gestión de proyectos». Si en tu caso es lo mismo, usa también la forma de la oferta.
```

## Cómo se calcula la puntuación

| Parte | Peso | Cómo se mide |
|---|---|---|
| Palabras clave | 50 % | Parte de las habilidades de la oferta que están en el CV. Las de «Requisitos» valen 3, las del resto 2 y las de «Se valorará» 1. Las competencias personales valen la mitad. Si se repiten, suman hasta 1 punto más. |
| Requisitos | 30 % | Años, idiomas, titulación, puesto y las habilidades que pide cada línea. Cumple = 1, en parte o solo mencionado = 0,5, no cumple, riesgo de descarte o por confirmar = 0. Los obligatorios cuentan el doble, y los que solo piden competencias personales, la mitad. |
| Formato | 20 % | Media de las comprobaciones. Bien o info = 1, aviso = 0,5, error = 0. |

- **No basta con nombrarlo.** Una habilidad cumple un requisito si sale en «Experiencia» o «Proyectos». Si solo está en el titular o en la lista de habilidades, queda como «solo mencionado».
- Si piden experiencia «como» un puesto y ningún trabajo del CV se llama así, avisa de riesgo de descarte.
- Si en la oferta no hay nada que comparar, no hay nota. El informe lista las frases que no ha tenido en cuenta.
- El informe enseña los puntos de cada fila para poder repetir la cuenta, y qué nota saldría si confirmas lo pendiente.
- Si la oferta no da datos para una parte, su peso se reparte entre las demás.
- Si la oferta pide «Power BI o Tableau» y el CV tiene una de las dos, la otra pasa a importancia baja.
- Lo que aparece en «Qué ofrecemos» o «Sobre nosotros» no cuenta.

Qué ha ido cambiando y por qué: [MEJORAS.md](MEJORAS.md).

## Limitaciones

- **No es un ATS real.** Cada ATS funciona distinto y ninguno publica su fórmula. La puntuación es orientativa.
- Reconoce las habilidades de `data/skills.json` y sus variantes de `data/synonyms.json`. En los requisitos detecta además nombres propios que no están en la lista (por ejemplo, «Quarkus»), pero solo si van con mayúscula. A veces puede tomar por herramienta algo que no lo es.
- Los requisitos que no sabe comprobar («Carnet de conducir») los muestra como «por confirmar» y suman 0 hasta que los confirmes tú.
- Busca palabras, no entiende el contexto: «no tengo experiencia con Docker» cuenta como Docker.
- Suma toda la experiencia del CV, sin saber si es del mismo tipo de puesto.
- Los niveles de idioma escritos con palabras («avanzado», «fluido») se traducen a una letra de forma aproximada.
- Comprueba el nivel de la titulación, no la especialidad.
- Pensado para CV y ofertas en español o inglés.

## Estructura

```
app.py                      pantalla con Streamlit
estilos.css                 colores, letras y formas de la pantalla
branding/                   guía para reutilizar esta identidad en otros proyectos
static/                     fuentes (licencia OFL) e imágenes de fondo
ats_check/
  extract.py                lee el PDF y detecta columnas, tablas e imágenes
  text_utils.py             limpia el texto y lo divide en secciones
  keywords.py               palabras clave y sinónimos
  evidence.py               en qué parte del CV está cada cosa
  dates.py                  periodos de fechas y suma de años
  requirements_check.py     años, idiomas y titulación
  format_checks.py          revisión de formato
  scoring.py                puntuación
  report.py                 sugerencias e informe en Markdown
  analysis.py               une todos los pasos
  __main__.py               uso desde la terminal
data/                       habilidades y sinónimos (es/en)
samples/                    CV y oferta inventados
tests/                      pruebas con pytest
```

## Pruebas

```powershell
.venv\Scripts\python -m pytest
```

## Privacidad

El CV se analiza en tu ordenador y no se envía a ningún servicio externo. `.gitignore` excluye los PDF, para no subir un CV real por error, salvo los dos de ejemplo, que son inventados.
