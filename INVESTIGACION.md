# Open Penalty · Investigación de fuentes y viabilidad

15 de diciembre de 2026 · Revisión exploratoria y auditoría de ficheros públicos. El alcance es fútbol once de élite. Las cifras son del corte inspeccionado. No representan un censo mundial.

**Conclusión.** Hay datos reutilizables para empezar por el tiro y el resultado. La pieza escasa es la combinación de identidad del portero, movimiento observado, perspectiva inequívoca y derecho a publicar cada fila. No encontré una fuente que garantice las cuatro a escala mundial. Sí hay un precedente manual muy próximo. Intentaría acordar su reutilización antes de invertir en visión artificial.

## 1. Qué existe y qué aporta

| Fuente | Evidencia y límites | Decisión propuesta |
|---|---|---|
| [Pappalardo y Massucco, Events v1](https://doi.org/10.6084/m9.figshare.7770599.v1) · [artículo](https://www.nature.com/articles/s41597-019-0247-7) | Eventos Wyscout de cinco ligas 2017/18, Euro 2016 y Mundial 2018. Zona, pie mediante etiquetas, resultado e identificadores. No hay un campo explícito de lado de estirada. | Primera fuente. [DataCite](https://api.datacite.org/dois/10.6084/m9.figshare.7770599.v1) indica CC BY 4.0, aunque [Figshare API](https://api.figshare.com/v2/articles/7770599) devuelve licencia nula. Conservar evidencia y confirmar por separado metadatos de jugadores, equipos y partidos antes de publicar. No extender el permiso al servicio comercial. |
| [Fjelstul World Cup Database](https://github.com/jfjelstul/worldcup) | Tandas masculinas y femeninas, con identidad del tirador y conversión. Sin portero ni zona en [este CSV](https://github.com/jfjelstul/worldcup/blob/35a8667f518b07469182ae16d35574dd0e7a00fb/data-csv/penalty_kicks.csv). | Segunda colección, CC BY-SA 4.0. Mantener versión y atribución propias. Revisar alcance de compartir igual antes de distribuir una base combinada. |
| [Pablo Landeros, World Cup Penalty Shootouts](https://www.kaggle.com/datasets/pablollanderos33/world-cup-penalty-shootouts) | Anotación por vídeo 1982–2018. Cuadrícula 3×3, lado del portero desde el lanzador, pie y presión. Sin nombres. [Metadatos](https://www.kaggle.com/api/v1/datasets/view/pablollanderos33/world-cup-penalty-shootouts) con licencia desconocida. | Pedir permiso escrito, correspondencia de partidos y aclaración de códigos. Sin permiso, solo referencia metodológica. |
| [footballpenaltiesBL 1.0.0](https://www.maths.bris.ac.uk/R/web/packages/footballpenaltiesBL/refman/footballpenaltiesBL.html) | Bundesliga masculina 1963/64–2016/17, ambos nombres, equipos, minuto y marcador relativo. Sin zona. La documentación advierte cambios en la clasificación de fallos. | Opción para profundidad histórica. Aclarar procedencia y alcance del GPL-2 o GPL-3 del paquete sobre el fichero de datos. No prometer zonas. |
| [Hudl StatsBomb](https://github.com/hudl/open-data) · [eventos v4](https://github.com/hudl/open-data/blob/master/doc/Open%20Data%20Events%20v4.0.0.pdf) | Final de tiro, eventos relacionados y técnica del portero. Diving por sí solo no indica lado. El final puede ser una intercepción. | [Acuerdo §§1.2–1.4](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) restringe redistribución, modificación y explotación comercial incluso de análisis. Exige logo para publicar análisis. Excluir del corpus salvo acuerdo específico. |
| [Butler, Butler y Singleton](https://data.mendeley.com/datasets/k5dp6k9xp6/1) | Los autores declaran 1.322 tiros en 134 tandas de copas inglesas, 1992/93–2025/26 desde tercera ronda. CC BY-NC 3.0. | Referencia para contexto de presión. La limitación comercial impide ofrecer reutilización general en nuestros términos. |
| [Li y Pifer](https://data.mendeley.com/datasets/brx9bsxnpx/1) | 88 penaltis de Premier 2023/24 y 4.396 fotogramas de pose del lanzador hasta el golpeo. | Referencia de visión. No mide la trayectoria posterior ni la estirada. |
| [European Club Football Dataset](https://www.kaggle.com/datasets/josephvm/european-club-football-dataset) · versión 29 | Narración de ESPN, partido a partido, hasta mayo de 2022. Desde 2007/08 describe cada penalti con lado, abajo o arriba, y pie. 5.237 cruzan con nuestros tiros. `year` es el año en que empieza la temporada, no el del partido. | Fuente principal de dirección (sesión 19). CC0 declarada por quien recopiló. |
| [ESPN Soccer Data](https://www.kaggle.com/datasets/excel4soccer/espn-soccer-data) · versión 730 | La misma narración desde 2024/25. 513 cruces. | Cubre 2024/25. MIT declarada por quien recopiló. |
| [Football Events](https://www.kaggle.com/datasets/secareanualin/football-events) · versión 1 | La misma narración, 2011/12 a enero de 2017. 2.491 cruces, 1.135 que no están en otra fuente. | Licencia «Unknown». Es la de menos respaldo. |
| [EPL Penalty Dataset 2016/17](https://www.kaggle.com/datasets/mauryashubham/english-premier-league-penalty-dataset-201617) | 106 penaltis anotados en vídeo por el autor, desde el lanzador, con pie y lado del portero. CC0. | Valida la orientación. Coincide con la narración en 63 de 70 tiros laterales. Su lado del portero no se usa todavía. |
| [Penalty kick dataset 2020–2025](https://www.kaggle.com/datasets/rodrigoarede2003/penalty-kick-dataset-20202025) | 482 penaltis anotados en vídeo: Premier 2023/24, Serie A 2020/21 y 2022/23, Liga portuguesa 2024/25. | CC BY-NC-SA 4.0: la cláusula no comercial impide redistribuirlo en nuestros términos. No se usa. Sería la vía para una parte de 2022–2024. |
| [Football Shots Dataset](https://www.kaggle.com/datasets/mat126/shots-dataset-for-footballsoccer) | Tiros de Understat 2014/15–2021/22, con penaltis y pie. | No dice a dónde va el balón. Descartado. |
| [GoalMind](https://huggingface.co/datasets/goalmind/penalty-kick-dataset/blob/main/README.md) | La ficha identifica datos sintéticos generados con modelos de lenguaje. | Excluir de todos los recuentos reales, aunque la licencia sea permisiva. |

### Productos y métodos de referencia

[SciSports](https://analytics.scisports.com/research/penalty_predictor) describe un predictor sobre 8.836 penaltis. [Penalty Lab](https://penaltylab.vercel.app/) presenta búsqueda, clasificaciones y enfrentamiento entre lanzador y guardameta. [The Keeper’s Eyes](https://github.com/AbdullaAli7/The-Keepers-Eyes) explora la preparación de porteros. Son precedentes de producto, sin verificación independiente aquí de sus resultados, cobertura o derechos de exportación. La oportunidad a validar es poder pasar de cualquier gráfico al lanzamiento, revisar su procedencia y descargar la muestra exacta. La cifra de un proveedor no es un objetivo comparable si se desconocen duplicados, licencias y campos completos.

## 2. Qué contienen realmente los archivos

Inspección puntual fuera del proyecto, sin construir conectores. Conteos propios. En [events.zip](https://ndownloader.figshare.com/files/14464685) verifiqué el MD5 publicado, 7c20e8647e7eda58d7838a0c7b1ec6ab. Para reproducir, contar partidos distintos en cada JSON, filtrar subEventId 35 (Penalty dentro de Free Kick), separar matchPeriod P y contar etiqueta 101 como gol. Para zona busqué exactamente una etiqueta 1201–1223 según la [tabla de socceraction](https://github.com/ML-KULeuven/socceraction/blob/master/socceraction/spadl/wyscout.py). No usar la coordenada de campo como punto en la portería.

| Competición | Partidos del archivo | Intentos en juego incl. prórroga | Tanda | Goles entre ambos | Con evento siguiente compatible |
|---|---:|---:|---:|---:|---:|
| Inglaterra | 380 | 80 | 0 | 56 | 76 |
| España | 380 | 113 | 0 | 81 | 106 |
| Alemania | 306 | 93 | 0 | 68 | 84 |
| Francia | 380 | 129 | 0 | 99 | 122 |
| Italia | 380 | 126 | 0 | 89 | 117 |
| Euro 2016 | 51 | 12 | 37 | 36 | 44 |
| Mundial 2018 | 64 | 29 | 39 | 48 | 63 |
| **Total** | **1.941** | **582** | **76** | **477** | **612** |

- Hay 658 identificadores de evento distintos en 513 partidos. Los 658 tienen zona codificada y playerId distinto de cero. Esto no valida la orientación, la identidad ni la exhaustividad frente a actas.
- Para 612 el registro inmediatamente posterior es Save attempt, del rival, mismo partido y periodo, a 0–5 segundos y con jugador positivo. Es una heurística para localizar al posible portero. También aparece en goles. **No equivale a 612 paradas.** Quedan 46 sin ese enlace. Validar todos frente a alineaciones, sustituciones, expulsiones y cambios de rol. No deducir el lado del portero de la etiqueta de zona que comparte con el tiro.
- Al agrupar por playerId hay 317 lanzadores, 31 con al menos cinco intentos y ninguno con diez. Máximo de nueve. Para obtener perfiles personales merece más la pena repetir ligas durante varias temporadas que añadir torneos aislados. Medir cuántos perfiles ganan evidencia por hora de trabajo.

### Tres comprobaciones adicionales

1. **Fjelstul.** 396 filas en 43 partidos, 280 conversiones y 76 tiros de torneos femeninos. El corte llega a 2022 masculino y 2019 femenino. En 2018 coinciden los totales de ambas fuentes, 39 intentos y 26 goles en cuatro tandas. Es una prueba agregada, falta cotejar nombres y orden. Si coinciden fila a fila, las dos colecciones aportarían 1.015 intentos únicos, no 1.054. Solo 658 tendrían zona por esta vía. Atribución del recuento sobre la base original, © 2023 Joshua C. Fjelstul, Ph.D., [repositorio](https://www.github.com/jfjelstul/worldcup), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode). Sin redistribución del CSV.
2. **Landeros.** En WorldCupShootouts.csv conté 304 filas con identificador de partido, 30 partidos y 279 valores no vacíos de Keeper. Hay 127 L, dos l minúsculas, 114 R y 36 C. La ficha usa I para izquierda. Hay filas incompletas incluso al final de series. No contar los 304 registros como tiros ejecutados ni normalizar silenciosamente. Contrastar cada secuencia con el final reglamentario.
3. **Bundesliga.** Abrí penalties.rda del [paquete fuente](https://cran.r-project.org/src/contrib/footballpenaltiesBL_1.0.0.tar.gz). 4.599 filas, 15 columnas, sin filas idénticas ni nulos R. Recuento de result con 3.432 goles, 856 paradas y 311 fallos restantes. La ausencia de duplicados exactos no garantiza identidades únicas. No hay identificadores persistentes de jugador en esa tabla.

## 3. Estrategia de adquisición

1. **Censo.** Enumerar primero todos los partidos de una edición con calendario autorizado. Registrar revisado sin penalti, con intentos, pendiente o inaccesible. Medir omisiones con una segunda revisión independiente de partidos negativos. Un listado de goleadores pierde los fallos.
2. **Prioridad.** Archivos abiertos versionados, acuerdos con investigadores y ligas, anotación propia autorizada, después APIs o extracción web permitida. Solicitar por escrito acceso histórico, cambios, límites, coste, exportación por fila, sublicencia, usos comerciales, atribución, conservación tras rescisión y derechos sobre derivados. No asumir que pagar una API habilita redistribución.
3. **Web.** Evaluar dominio por dominio términos, robots, límites y derechos. Si procede, cachear, identificar cliente, limitar frecuencia y detener ante denegación o cambio de formato. Para España/UE considerar la [Directiva 96/9/CE, art. 7](https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:31996L0009), incluida la extracción sistemática de partes pequeñas en los supuestos protegidos. Una página visible no acredita permiso.
4. **Personas y medios.** Antes de publicar perfiles documentar base jurídica, minimización, transparencia, rectificación, oposición y plazos conforme al [RGPD, arts. 5, 6, 14, 16 y 21](https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:32016R0679). Revisar menores incluso en ligas sénior. Separar permisos para ver, procesar, entrenar y redistribuir vídeo. No alojar clips, escudos o retratos por defecto. Son criterios de diseño sujetos a revisión jurídica.
5. **Actualización.** Probar una edición reciente con un socio que autorice el uso. Medir demora, coste y correcciones durante cuatro jornadas antes de prometer actualidad. Mantener visible el último partido revisado por competición. No hay fuente continua confirmada en este estudio.
