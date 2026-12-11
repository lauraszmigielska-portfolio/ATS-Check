# Diario de mejoras

Aquí apunto qué falló al probar ATS-Check con ofertas reales, por qué y cómo lo arreglé. Los cambios los he hecho con ayuda de IA.

No copio datos de mi CV. Cuando hace falta repetir un fallo en las pruebas, uso un CV inventado.

| Ronda | Oferta | CV | Qué fallaba | Pruebas después |
|---|---|---|---|---|
| [1](#ronda-1-solo-encontraba-un-requisito) | Product Owner Proxy, Grupo Digital | El de ejemplo, inventado | Solo salía 1 requisito | 89 |
| [2](#ronda-2-daba-por-cumplido-lo-que-solo-estaba-mencionado) | Analista Funcional Java, Hays | El mío, y otro inventado para las pruebas | Daba por cumplido lo que solo estaba nombrado | 114 |
| [3](#ronda-3-avisos-demasiado-estrictos-y-citas-que-no-demostraban) | La misma de Hays | Dos versiones del mío, y los inventados de las pruebas | Un aviso injusto, un requisito sin reconocer y citas cortadas | 124 |
| [4](#ronda-4-un-90-sin-haber-leído-la-oferta) | IT Project Owner – Business Analyst, BNP Paribas, en inglés | El mío en inglés, y otro inventado para las pruebas | No leyó la oferta y aun así puso un 90 | 151 |

---

## Ronda 1. Solo encontraba un requisito

**Fecha:** 11/12/2026

**Oferta:** Product Owner Proxy, de Grupo Digital. Pide 3 años de experiencia, Java J2EE, XML, SOAP, gestión de tareas, Git, Nexus y más.

**CV:** pasé la oferta por la app y vi el fallo. Para repetirlo y medirlo usé el CV de ejemplo, `samples/cv_ejemplo.pdf`.

### El problema

La oferta tiene una lista larga de requisitos y la app solo sacaba uno: los años de experiencia.

Además, la nota engañaba. El CV de ejemplo no encaja con ese puesto y aun así sacaba un 100 en Requisitos, porque cumplía el único que se miraba.

### Por qué pasaba

- Solo comprobaba años, idiomas y titulación. El resto de la lista se ignoraba.
- No conocía SOAP, XML, Nexus ni Robot Framework, y no avisaba de ello.
- La presentación de la empresa, al final, contaba como parte de lo deseable.

### La mejora

- Cada línea de «Requisitos» y «Deseable» es ahora un requisito.
- Añadí unas 45 habilidades a la lista.
- Si un requisito nombra una herramienta que no conozco, la detecto por la mayúscula y la busco igual.
- Cuando la empresa empieza a presentarse («Somos un equipo…»), dejo de contar.

### El resultado

| | Antes | Después |
|---|---|---|
| Requisitos encontrados | 1 | 12 |
| Nota de Requisitos del CV de ejemplo | 100 | 16 |

También probé cuatro ofertas inventadas: sin títulos, en inglés, de administración y con el formato de un portal de empleo. Ahí salieron otros fallos, como tomar «Getafe» por una herramienta, y los corregí.

---

## Ronda 2. Daba por cumplido lo que solo estaba mencionado

**Fecha:** 11/12/2026

**Oferta:** Analista Funcional Java, de Hays. Pide experiencia previa como analista funcional, requisitos funcionales, entorno Java, Agile/Scrum y trato con usuarios.

**CV:** el mío. La app le dio un 70. Después comparé su informe, punto por punto, con lo que de verdad dice mi CV, y de ahí salió una lista de 15 mejoras (M1 a M15). Para las pruebas escribí un CV inventado con los mismos problemas.

### El problema

Lo más grave era que la app me decía lo que quería oír:

- **Daba por cumplida la experiencia como analista funcional** porque las palabras estaban en mi titular. Nunca he tenido ese puesto.
- **Daba por cumplido Java** porque estaba en mi lista de habilidades. Lo he visto en la carrera, no en un trabajo.
- **Decía que faltaban cosas que sí estaban**, con otras palabras: «iniciativa» por «proactivo», «comunicación» por «habilidades de comunicación».
- **Sacaba 10 requisitos cuando la lista tiene 6.** Se colaban la descripción y las tareas.
- **No veía lo central de la oferta**: historias de usuario, criterios de aceptación, refinamiento.
- **La nota no se podía repetir a mano.** Ponía «6 de 8», pero la tabla tenía 10 filas.

### Por qué pasaba

Buscaba cada palabra en todo el CV a la vez, sin mirar en qué parte estaba. Y cualquier frase de la oferta con la palabra «requisitos» se contaba como un requisito.

### La mejora

| | Mejora | Cómo quedó |
|---|---|---|
| M1 | Mirar dónde está cada término | Solo cuenta como demostrado lo que está en Experiencia o Proyectos. El resto sale «solo mencionado» y vale la mitad |
| M2 | Separar las partes de la oferta | Si la oferta tiene su lista de requisitos, solo puntúa esa lista |
| M3 | Experiencia en el puesto | Busca un trabajo con ese nombre y suma sus años. Si no hay, avisa de «riesgo de descarte». Si solo son prácticas, lo dice |
| M4 | Nota que se pueda repetir | Cada fila enseña sus puntos. Lo pendiente suma 0, y se ve qué nota saldría al confirmarlo |
| M5 | Expresiones en vez de palabras sueltas | Reconoce «criterios de aceptación» y 9 términos más. En los temas repetidos ya no salen verbos |
| M6 | Sinónimos | Los cuatro casos en los que se equivocaba ya salen como presentes |
| M7 | Sugerencias sin repetir | Junta las parecidas y dice en qué sección está cada cosa |
| M8 | Enseñar la prueba | Cita la línea del CV que lo demuestra, o la más parecida |
| M9 | Lo personal pesa menos | «Proactivo» ya no está por encima de «requisitos funcionales» |
| M10 | Foto | Una foto pequeña arriba ya no es un aviso |
| M11 | Títulos mezclados | Avisa de «Competencias, idiomas y certificaciones» y dice cómo separarlo |
| M12 | Puestos sin fecha | Avisa y cita cuál es |
| M13 | Enlaces escondidos | Avisa si la dirección no se ve escrita |
| M14 | Titular | Avisa si la cabecera no nombra el puesto de la oferta |
| M15 | Tildes | Ya no se pierden al enseñar las palabras |

### El resultado

Con el CV inventado y la oferta de Hays, reconstruida a partir del informe que dio la app:

| Requisito | Antes | Ahora |
|---|---|---|
| Experiencia previa como Analista Funcional | cumple | riesgo de descarte |
| Entorno Java | cumple | solo mencionado |
| Trato con usuarios y negocio | por confirmar | por confirmar, con la línea más parecida |
| Perfil proactivo y comunicativo | por confirmar | cumple |
| Filas en Requisitos | 10 | 6 |

La columna «Antes» es lo que salió con mi CV. La de «Ahora» es del CV inventado, que tiene los mismos problemas.

### Dos cosas que decidí a mi manera

- **Los proyectos también demuestran.** El análisis proponía contar solo la experiencia laboral. Quien empieza suele tener más proyectos que trabajos, y un proyecto hecho es una prueba.
- **A las competencias personales no les pido ejemplo.** Con que el CV diga «iniciativa» me vale.

---

## Ronda 3. Avisos demasiado estrictos y citas que no demostraban

**Fecha:** 11/12/2026

**Oferta:** la misma de Hays.

**CV:** dos versiones del mío adaptadas a la oferta. Una, con cambios mínimos, sacó un 73. La otra, más cambiada, un 74. Comparé los dos informes para ver si ese punto de diferencia tenía sentido.

### El problema

- **El punto de diferencia era solo un enlace.** Una versión tenía «Ver prototipo» y la otra la dirección escrita. No hay un CV mejor que otro por eso.
- **No reconocía el trato con usuarios y equipos.** Mi CV dice que hice de nexo entre una ONG y el equipo de desarrollo, y el requisito seguía sin puntos.
- **«Proactivo» valía lo mismo que un requisito técnico.**
- **Las citas no siempre demostraban nada.** Para probar que uso Scrum enseñaba una frase que se cortaba antes de la palabra «Scrum». En otra tabla solo ponía «Enlace entre».
- **Había ruido:** «soluciones (3)» salía como tema repetido.

### Por qué pasaba

- Cualquier enlace escondido restaba, aunque hubiera otros a la vista.
- La app enseñaba la línea más parecida, pero no la valoraba. Y en una de las versiones eligió una frase del perfil en vez de una de experiencia.
- Las citas se recortaban siempre por el principio.

### La mejora

| | Mejora propuesta | Cómo quedó |
|---|---|---|
| N1 | Que el aviso de enlaces solo informe | Si ya hay otra dirección escrita, como la de LinkedIn, informa y no resta. Si no hay ninguna, sigue siendo un aviso |
| N2 | Dar la mitad si hay una prueba clara | Sale «en parte», con la línea de mi experiencia al lado. Una frase del perfil no vale |
| N3 | Enseñar la frase completa | La tabla enseña la frase del CV, recortada alrededor de la palabra |
| N4 | Quitar palabras sueltas | Solo salen expresiones. Si no hay ninguna, el apartado no aparece |
| N5 | Explicar lo de Java | Dice que nombrarlo más veces no sube la nota, y que lo que suma es un ejemplo |
| M9 | Separar lo técnico de lo personal | Las competencias personales valen la mitad, en palabras clave y en requisitos |
| M11 y M14 | Comprobar título mezclado y titular | Funcionaban. Tienen su prueba, y ahora el informe dice si la cabecera nombra el puesto |

### El resultado

Con el CV inventado de la ronda 2:

| | Antes | Después |
|---|---|---|
| Trato con usuarios y negocio | por confirmar, 0 de 2 | en parte, 1 de 2 |
| Perfil proactivo y comunicativo | 2 de 2 | 1 de 1 |
| Enlace escondido con LinkedIn a la vista | 0,5 de 1 | 1 de 1 |

### Lo que decidí a mi manera

- **No añadí un ajuste para los enlaces.** La propuesta incluía una opción para elegirlo. Con la regla nueva ya no resta en el caso que fallaba, y otro botón complicaría la pantalla.
- **Con parecerse no basta para un «cumple».** Solo da la mitad y pide comprobarlo, para no volver al fallo de la ronda 2.

---

## Ronda 4. Un 90 sin haber leído la oferta

**Fecha:** 11/12/2026

**Oferta:** IT Project Owner – Business Analyst, de BNP Paribas. Está en inglés. Pide 2 años en finanzas o gestión de proyectos en banca, IFRS, inglés B2, SharePoint y Jira, y valora el francés.

**CV:** el mío en inglés. Para las pruebas usé uno inventado, también en inglés.

### El problema

La app me dio un 90, pero ponía «La oferta no da datos para medirlo» en palabras clave y en requisitos. Ese 90 era solo la nota del formato: no había comparado nada.

Es el fallo más peligroso hasta ahora, porque parece un resultado muy bueno.

### Por qué pasaba

- La oferta empieza con «About BNP Paribas» y «Who We Are». Al ver un título así, la app deja de escuchar hasta que encuentra otro que conozca.
- No conocía «What You'll Do» ni «What You'll Bring», así que ignoró todo lo demás.
- Si una parte no se podía medir, su peso pasaba a las otras. Sin palabras ni requisitos, el formato valía el 100 %.

También pasaba en español, con títulos como «¿Qué necesitas para encajar?».

### La mejora

| | Cómo quedó |
|---|---|
| Títulos | Reconoce muchos más, en inglés y en español |
| Red de seguridad | Si acaba ignorando casi toda la oferta, la lee entera |
| Nota | Si no hay nada que comparar, no pone nota y explica por qué |
| Transparencia | Enseña las frases de la oferta que no ha tenido en cuenta, para ver si se ha dejado algo |
| Enlace en vez de texto | Si pego la dirección de la oferta, me pide que copie el texto |

Al probar la oferta ya leída aparecieron otros fallos, también corregidos:

- Tomaba «You» y «Bring», del título, como palabras clave.
- Leía «Fluent English (B2 minimum)» como C1. Piden B2.
- Se saltaba «French knowledge is a plus».
- No sabía que «BA» es Business Analyst, ni que IFRS y su nombre completo son lo mismo.
- No conocía finanzas, banca, IFRS, reporting regulatorio ni mapas de procesos.

### El resultado

| | Antes | Después |
|---|---|---|
| Requisitos leídos | 0 | 9 |
| Palabras clave leídas | 0 | 15 |
| Nota | 90, sin comparar nada | 56 |

«Antes» es con mi CV en inglés. «Después» es con el CV inventado, así que los 56 puntos no son los míos.

---

## Lo que sigue pendiente

- Busca palabras, no entiende frases: «no tengo experiencia con Docker» cuenta como Docker.
- Solo detecta el puesto si la oferta dice «experiencia como…». Con «funciones relacionadas con…» no avisa del riesgo de descarte.
- Una herramienta desconocida escrita en minúscula se le escapa.
- Que un trabajo se llame igual no quiere decir que hicieras lo mismo. Eso lo tiene que mirar una persona.
