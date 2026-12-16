# Fase 0 · Datos y vídeo por 0 €

15/12/2026 · Informe de adquisición y decisiones de publicación · [Catálogo de vídeos](VIDEOS.md) · [Inventario CSV](fuentes.csv)

**Presupuesto máximo de desembolso, 0 €.** Trabajar en el equipo existente, con ficheros públicos, software libre y colaboración voluntaria. Quedan fuera suscripciones, pruebas con tarjeta, créditos temporales, servicios de pago incluso con cuota inicial gratuita y compras de derechos. No se contrató nada ni se solicitaron permisos en nombre del proyecto. El tiempo de revisión y el almacenamiento local siguen siendo recursos limitados.

**Decisión.** Hay base suficiente para iniciar el inventario histórico, los perfiles con cobertura explícita y los mapas de tiro de una muestra. Para publicar a escala el movimiento del portero todavía falta evidencia. Mantendría las cuatro tandas de 2018 para probar los datos. Para vídeo empezaría por Francia–Alemania de octubre de 2018, donde coinciden dos goles identificados en una fuente CC0 y dos grabaciones de autor con licencia abierta.

## 1. Dónde buscar volumen y dónde buscar detalle

| Orden de trabajo | Colección | Resultado de la auditoría | Uso inicial |
|---|---|---|---|
| 1 | Schoch · ODC-By 1.0 | 17.171 incidencias en 12 ligas. Hay partidos de promoción y posibles tandas. | Construir el índice histórico de clubes. Validar desenlaces. |
| 2 | Pappalardo y Massucco · CC BY 4.0 según DataCite | 658 eventos con posición y enlace a lanzador, equipo y partido. | Referencia para verificar el índice y empezar los mapas de tiro. |
| 3 | Mart Jürisoo · CC0 | 3.266 goles de penalti y, en otra tabla, 734 partidos con tanda. | Completar selecciones y localizar tandas pendientes de documentar. |
| 4 | Joshua C. Fjelstul · CC BY-SA 4.0 | 396 ejecuciones de tanda y 292 goles de penalti durante partidos. | Colección mundialista separada con fútbol femenino y masculino. |
| 5 | Bundesliga histórica · GPL del paquete | 4.599 ejecuciones con los dos protagonistas. | Confirmar alcance de licencia sobre la tabla y resolver solapamientos antes de integrarla. |

**No sumar estas filas como penaltis únicos.** Hay selecciones cubiertas por hasta tres fuentes. En clubes se repite 2017/18. El conteo útil será por intento físico validado, con una lista de fuentes por atributo. Mantener aparte los registros sin desenlace, los goles sin censo de intentos y los partidos con tanda sin detalle. El CSV distingue esas unidades.

## 2. Hallazgo principal en clubes

Análisis propio a partir de [football-data de David Schoch, revisión 6ba5e7e](https://github.com/schochastics/football-data/tree/6ba5e7e8f8657b6ccdeb0e89778765423f8d5aaf/data/goals_time2), disponible bajo [Open Data Commons Attribution 1.0](https://opendatacommons.org/licenses/by/1-0/). El [README](https://github.com/schochastics/football-data/blob/6ba5e7e8f8657b6ccdeb0e89778765423f8d5aaf/README.md) menciona goals_time_2. La carpeta efectiva es **data/goals_time2**. El otro directorio de goles tiene menos detalle.

Descargué los 202 JSON y verifiqué sus identificadores de objeto Git contra el árbol de esa revisión. En 65.143 registros de partido encontré 17.171 incidencias de tipo Penalty Awarded entre el 09/09/2000 y el 01/06/2025. No todas las ligas cubren el mismo periodo. Todas tienen un valor en player_name. Hay nombres abreviados y no se garantiza que cada nombre sea un identificador válido.

| Archivo de liga | Con incremento de marcador | Sin marcador en la incidencia | Candidatos |
|---|---:|---:|---:|
| España | 1.849 | 543 | 2.392 |
| Italia | 2.101 | 461 | 2.562 |
| Inglaterra | 1.658 | 281 | 1.939 |
| Francia | 1.710 | 436 | 2.146 |
| Alemania | 1.320 | 347 | 1.667 |
| Bélgica | 922 | 298 | 1.220 |
| Portugal | 909 | 265 | 1.174 |
| Polonia | 869 | 227 | 1.096 |
| Países Bajos | 779 | 257 | 1.036 |
| Suiza | 567 | 164 | 731 |
| Dinamarca | 462 | 171 | 633 |
| Austria | 457 | 118 | 575 |
| **Total** | **13.603** | **3.568** | **17.171** |

**Cómo interpretarlo.** Para cada partido partí de 0–0 y recorrí los incidentes en orden, actualizando el marcador cuando se informaban ambos tantos. En 13.603 casos el equipo ejecutor añade un gol y el contrario permanece igual. Marcar como gol inferido hasta comprobar la semántica y el acta. Entre los restantes, 187 usan un entero sin apóstrofo en el minuto y se agrupan en 18 partidos con series de 8 a 18 acciones. Son probables turnos de tanda. Los otros 3.381 tampoco traen marcador. Un valor ausente por sí solo no permite distinguir parada, poste, fuera, anulación o dato incompleto.

### Control independiente contra el archivo de eventos

Comparé las frecuencias agrupando por fecha, local/visitante y presencia de incremento frente a la etiqueta de gol 101 en Wyscout. La intersección suma el mínimo de ambas frecuencias por grupo. Es una comprobación agregada que permite coincidencias accidentales cuando hay varios partidos el mismo día. No prueba igualdad tiro a tiro ni independencia del origen de ambos proveedores.

| 2017/18 | Schoch | Wyscout | Intersección por grupos |
|---|---:|---:|---:|
| España | 113 | 113 | 113 |
| Inglaterra | 80 | 80 | 80 |
| Italia | 126 | 126 | 126 |
| Alemania | 93 | 93 | 93 |
| Francia | 138 | 129 | 128 |

En Francia aparece el Ajaccio–Le Havre del 20/05/2018, incluido un penalti en el minuto 111 y una serie posterior. No asumir que toda la carpeta corresponde a la fase regular. Antes de publicar, unir por equipos, edición, fecha, periodo, tirador y minuto. Revisar diferencias, incluyendo el evento de Wyscout sin correspondencia agregada. Empezaría por España 2017/18, con 81 incrementos y 32 incidencias sin marcador. Después ampliaría hacia atrás y hacia delante en la misma competición.

**Redistribución.** La licencia del repositorio permite reutilizar la base con atribución. Conservar avisos, enlazar base y licencia en web y entregas, describir la transformación y mantener por separado los permisos de otros materiales. Los apartados 2.4 y 4.2–4.3 distinguen los derechos de base y los contenidos individuales. La procedencia anterior de los incidentes no queda detallada por fichero. Pedir al autor la definición de Penalty Awarded, confirmación de cobertura y procedencia, y atender su petición de aviso de uso antes de difundir una extracción masiva. El aviso es una cortesía solicitada. No se ha enviado.

## 3. Datos de tiro, identidades y colecciones internacionales

### Wyscout académico

Se revisaron individualmente los registros de DataCite de [Events](https://api.datacite.org/dois/10.6084/m9.figshare.7770599.v1), [Matches](https://api.datacite.org/dois/10.6084/m9.figshare.7770422.v1), [Players](https://api.datacite.org/dois/10.6084/m9.figshare.7765196.v3), [Teams](https://api.datacite.org/dois/10.6084/m9.figshare.7765310.v3), [Competitions](https://api.datacite.org/dois/10.6084/m9.figshare.7765316.v4), [etiquetas](https://api.datacite.org/dois/10.6084/m9.figshare.11743818.v1) y [tipos](https://api.datacite.org/dois/10.6084/m9.figshare.11743836.v1). Los siete indican [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). La API de Figshare devuelve licencia vacía. Conservar la evidencia del DOI al publicar. Limitar el alcance a esas versiones. Citar a Luca Pappalardo y Emanuele Massucco en los cinco conjuntos, a Luca Pappalardo en los dos diccionarios, y el [artículo metodológico](https://www.nature.com/articles/s41597-019-0247-7). Declarar filtros y cambios de coordenadas.

Verifiqué los MD5 de eventos, partidos, jugadores, equipos y etiquetas. Los 658 eventos enlazan con los tres catálogos de identidad. De los 612 posibles porteros detectados con la [heurística original](INVESTIGACION.md), 611 enlazan a una ficha con rol GK. Revisar el caso francés restante y los 46 sin evento posterior compatible. El rol de catálogo no prueba quién defendía la portería en ese momento. El diccionario confirma que 1201–1223 son zonas del balón, incluyendo marco y fuera. No describe el movimiento del guardameta.

### Selecciones

- [International Results, revisión ca84241](https://github.com/martj42/international_results/tree/ca84241bb3eed854a1956a2fab442fe4daad40dd) · [CC0](https://github.com/martj42/international_results/blob/ca84241bb3eed854a1956a2fab442fe4daad40dd/LICENSE). De 47.914 goles, 3.266 llevan penalty=TRUE en 2.900 partidos, con fecha, equipos y goleador. Las fechas de estos goles van de 1916 a 2026. La tabla shootouts tiene 734 filas con ganador, sin secuencia de tiros. Mantener crédito voluntario y trazabilidad por la diversidad de fuentes originales. Nunca calcular porcentajes de acierto con esta selección de goles.
- [Fjelstul, revisión 35a8667](https://github.com/jfjelstul/worldcup/tree/35a8667f518b07469182ae16d35574dd0e7a00fb/data-csv). En goals.csv filtré penalty=1 y obtuve 214 goles masculinos y 78 femeninos. En penalty_kicks.csv hay 320 tiros masculinos y 76 femeninos. Los 39 del Mundial 2018 coinciden por jugador y resultado tras cotejo de nombres, incluidas variantes como Kuzyaev/Kuzyayev. **El CSV agrupa por equipo** en esas cuatro tandas. En Croacia–Dinamarca figura primero Badelj, pero en la secuencia de eventos comienza Eriksen. No utilizar el número de fila como turno global.
- Crédito de la colección y de los recuentos anteriores, © 2023 Joshua C. Fjelstul, Ph.D., [base original](https://www.github.com/jfjelstul/worldcup), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode). Mantener las adaptaciones bajo licencia compatible y documentar cambios. Revisar el art. 4 antes de publicar una base unificada que incorpore una parte sustancial. La separación por carpetas por sí sola no determina la licencia.

## 4. Qué no incorporar de momento

| Fuente | Motivo y vía gratuita restante |
|---|---|
| [StatsBomb](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) | La licencia restringe redistribución. Solo reconsiderar con autorización gratuita escrita para las filas. |
| [11footy](https://github.com/fm-devlab/11footy-dataset) y [Butler et al.](https://data.mendeley.com/datasets/k5dp6k9xp6/1) | Restricción NC incompatible con permitir a cualquiera reutilizar los datos, incluso un club profesional. |
| [Landeros](https://www.kaggle.com/datasets/pablollanderos33/world-cup-penalty-shootouts) | 279 valores de movimiento de portero. Licencia desconocida. Solicitar CC BY 4.0 y diccionario. Es la consulta con mayor valor para este campo. |
| [footballpenaltiesBL](https://cran.r-project.org/package=footballpenaltiesBL) | GPL-2 o GPL-3 declarada en el paquete. Confirmar con autores si incluye penalties.rda, procedencia y posibilidad de licencia independiente. No convertir a CC BY por cuenta propia. |
| Portales de resultados, resúmenes o perfiles visibles gratis | No usar endpoints internos ni extracción masiva sin base de reutilización. En España, [arts. 133–135 LPI](https://www.boe.es/buscar/act.php?id=BOE-A-1996-8930#a133) contemplan también la extracción repetida y sistemática en determinados supuestos. |

## 5. Criterios para abrir la primera entrega

1. Guardar revisión, autor, URL, licencia, evidencia fechada y transformaciones por archivo. En la web y la descarga mostrar crédito por colección. No prometer que toda la base es CC0.
2. Asignar un ID estable a cada ocasión e intento. Conciliar las cuatro tandas y los 113 candidatos españoles por partido, participante y secuencia. Conservar conflictos y denominadores, sin publicar tasas donde falten fallos.
3. Separar permisos de hechos, imágenes, audio, entrenamiento y exportación. Publicar solo datos deportivos necesarios. Documentar la base jurídica, transparencia y rectificación para personas identificadas conforme al [RGPD](https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:32016R0679). No importar fechas de nacimiento o retratos por conveniencia.
4. Si no se consigue autorización gratuita para alguna fuente, excluirla y seguir con las demás. Repetir la auditoría en cambios de versión. Coste recurrente de adquisición previsto de 0 € mientras se mantenga esta selección.

**Resultado de fase 0.** Viable para datos históricos con colecciones diferenciadas y para un ensayo de vídeo abierto. Quedan pendientes la cadena de derechos de las fuentes señaladas, la observabilidad real de los clips y una vía recurrente con cobertura de todas las jornadas. No se ha acreditado un archivo mundial abierto de grabaciones profesionales.
