# Open Penalty

**Una biblioteca abierta de penaltis en la que puedas pasar de una tendencia a los tiros que la explican.** Para el aficionado, una portería que se puede explorar. Para el profesional, un historial con contexto. Para quien trabaja con datos, una descarga reproducible con derecho a reutilización.

**Lanzadores de LaLiga** · [515 perfiles](data/reports/laliga_takers.csv) · [Identidades y criterios de revisión](IDENTIDADES.md) · [Decisiones por evento](data/reports/identity_decisions.csv)

**Histórico español · 25 temporadas y 2.392 registros parciales.** [Metodología](LALIGA.md) · [LaLiga CSV](data/reports/laliga.csv) · [Cobertura](data/reports/laliga_summary.csv) · [Todos los registros sin duplicados](data/reports/all_records.csv)

**Fase 1 · Cinco grandes ligas 2017/18 · 541 lanzamientos en 1.826 partidos.** [Guía de ejecución](PILOTO.md) · [Base SQLite](data/open-penalty.sqlite) · [541 penaltis en CSV](data/reports/penalties.csv) · [Licencias](data/reports/README.md)

Para reconstruir la base con Python 3.11 o superior, ejecutar `python3 -m pipeline build`. Para comparar ligas, `python3 -m pipeline.report summary`. Para consultar los lanzadores, `python3 -m pipeline.report takers`.

## Investigación y propuesta inicial · 15 de diciembre de 2026

- [Fase 0 · Datos y vídeo a coste cero](FASE-0.md) · [Vídeos](VIDEOS.md) · [Inventario CSV](fuentes.csv)
- [Investigación de fuentes, licencias y recuentos verificados](INVESTIGACION.md)
- [Requisitos, modelo de datos, manual de anotación y pruebas de aceptación](REQUISITOS.md)

## Decisión de producto

Empezaría por **las cuatro tandas del Mundial masculino de 2018**. Hay 39 tiros que se pueden contrastar entre dos archivos y la secuencia completa cabe en una revisión manual. La primera experiencia sería elegir una tanda, avanzar lanzamiento a lanzamiento y ver dónde fue el balón y qué hizo el portero, siempre que se haya podido comprobar. Desde ahí se abre la ficha de cada protagonista y la descarga de la muestra.

El segundo paso sería contrastar esos tiros con los 29 penaltis del mismo Mundial durante los partidos y con las 76 ejecuciones de tandas femeninas del archivo histórico de Fjelstul. Mantener separadas las colecciones y señalar los campos disponibles. El tercer paso sería incorporar el resto del archivo de eventos y buscar continuidad en una liga profesional femenina y otra masculina. Priorizar una competición española si existen derechos y cobertura comparables.

**La prueba decisiva para los perfiles es la profundidad por jugador.** En el archivo de siete competiciones analizado hay 658 tiros, pero ningún lanzador llega a diez. Publicar historiales desde el principio. Reservar afirmaciones sobre preferencias hasta tener suficiente muestra. Para la siguiente adquisición, medir cuántos jugadores cruzan los umbrales de 10 y 20 tiros observados, además del volumen añadido.

## Qué significa abierta y cómo medir el avance

- Consulta gratuita sin registro. Datos descargables por versión con atribución, licencia y transformaciones documentadas. Admitir reutilización comercial en el núcleo abierto. Separar colecciones según compatibilidad. Proponer CC BY 4.0 para observaciones propias cuando se disponga de derechos. Decidir la licencia del código por separado.
- Indicador principal de escala **intentos válidos únicos descargables con ambos protagonistas, resultado, lado del tiro y acción del portero verificados**. Publicar también el total básico con fecha, partido, lanzador y resultado. No ocultar los registros parciales ni presentarlos como completos.
- Acompañar con partidos revisados/esperados, cobertura por campo, perfiles con muestra, demora de actualización y correcciones por mil intentos. Desglosar por competición, temporada y categoría. Para afirmar liderazgo mundial haría falta una comparación pública bajo el mismo criterio.
- Medir utilidad con tareas resueltas, descargas reproducibles y correcciones aceptadas. No confundir visitas con calidad de datos.

## Plan de trabajo propuesto

Esfuerzo orientativo en jornadas-persona, sin incluir esperas por permisos. Supone una persona de datos/producto, dos revisores disponibles a tiempo parcial y apoyo jurídico puntual. Revisar estimaciones al terminar el piloto. Presupuesto de adquisición y servicios de 0 €. Todo apoyo externo deberá ser gratuito.

| Fase | Esfuerzo | Resultado y condición de avance |
|---|---:|---|
| 0 · Derechos y alcance | 2–4 | Matriz firmada internamente por fuente y fichero, incluidos catálogos auxiliares. Identificar material autorizado para revisar las cuatro tandas. Si no hay vídeo, continuar con resultados y zonas permitidas, dejando movimiento sin publicar. |
| 1 · Prueba manual | 3–5 | Conciliar 39 tiros por persona, turno y resultado. Verificar quién estuvo bajo palos en cada ejecución, incluidos cambios. Documentar diferencias. Revisar perspectivas con ejemplos asimétricos de ambos lados y cámaras opuestas. |
| 2 · Validación ampliada | 5–10 | Ampliar a al menos 100 casos variados, incluyendo competición femenina, juego, tandas, paradas y fuera. Dos anotadores. Objetivo de acuerdo bruto ≥90 % y kappa ≥0,80 en lado de balón y acción principal sobre pares observables. Medir aparte abstenciones. Si falla, simplificar categorías y repetir en nueva muestra. |
| 3 · Primera publicación | 10–20 | Una vez aprobada la construcción, publicar explorador, fichas, catálogo y CSV. Repetir importación sin duplicar, comprobar atribuciones y reproducir cada gráfico. Cero discrepancias sin explicar en el piloto, cero campos publicados sin permiso. |
| 4 · Continuidad | Por medir | Contrastar cuatro jornadas recientes frente a actas y otra fuente permitida. Medir coste por intento completo, perfiles ganados y demora. Elegir competiciones según resultados. |


**Prueba económica.** Con material ya localizado, dos revisiones de tres minutos por tiro equivalen a 100 horas por cada 1.000 tiros. Si el 15 % requiere cinco minutos de arbitraje, añadir 12,5 horas. Presupuestar aparte localizar material, permisos, identidades e infraestructura. Cronometrar cada tarea. Si localizar imágenes domina el coste, conviene negociar un archivo indexado antes de automatizar la clasificación.

## Arquitectura futura

1. **Fuentes** con versiones, permisos y huellas. Conservar originales solo donde esté permitido, fuera de la descarga pública.
2. **Normalización por proveedor** con reglas de perspectiva, reloj, identidades y resultados. Guardar errores en una cola revisable.
3. **Registro canónico** en una base relacional como PostgreSQL, con observaciones por campo e historial. Resolver conflictos antes de generar agregados.
4. **Publicación** desde una versión congelada y filtrada por derechos. La web y el CSV leen el mismo corte. Probar restauración, retirada de fuentes y regeneración de estadísticas. Separar permisos de lectura, revisión y publicación.
5. **Operación** por lotes. Registrar variaciones de esquema, caídas de cobertura, duplicados y retrasos. Conservar la última versión correcta si una importación falla. Incorporar API o procesamiento distribuido solo cuando la demanda lo justifique.

## Cuándo abordar vídeo

Separar tres problemas. Primero, anotar un clip conocido. Después, localizar el tiro dentro de un partido completo evitando repeticiones televisivas. Por último, vincular protagonistas y decisión arbitral con actas y alineaciones. [SoccerNet Action Spotting](https://www.soccer-net.org/tasks/action-spotting) ofrece un punto de partida metodológico para localizar acciones. La [investigación de fuentes](INVESTIGACION.md) recoge ejemplos de pose y anotación manual.

Probar primero un asistente que proponga instante de contacto, encuadre, ubicación de postes, balón y desplazamiento del portero. Abstenerse con cortes de cámara, oclusión o perspectiva dudosa. Resolver nombres mediante contexto del partido y revisión. Evitar identificación facial. No publicar clips sin permiso.

Evaluar con partidos y retransmisiones separados entre entrenamiento y prueba, dejando todas las repeticiones de un tiro en el mismo grupo. Medir precisión y exhaustividad por evento, duplicados por repetición, error temporal, F1 por clase, cobertura tras abstención y minutos humanos por tiro verificado. Comparar contra anotación manual ciega. Avanzar si reduce al menos un 30 % el tiempo total sin empeorar la calidad auditada. Es un umbral de decisión propuesto, todavía sin medir.

## Decisiones aún abiertas

- ¿Qué entidad o colaborador puede proporcionar vídeo y observaciones con derechos suficientes para publicar los campos derivados?
- ¿Qué competición ofrece varias temporadas consecutivas y un calendario contrastable dentro del presupuesto?
- ¿Qué valoran más los primeros usuarios tras probar una tanda, conocer el historial de una persona o comparar el comportamiento entre contextos?

Hasta resolverlo, la propuesta asume actualización por ediciones, interfaz inicial en español y acceso público sin cuenta. Quedan fuera del primer alcance el directo, las predicciones, las apuestas, el alojamiento de vídeo y la subida pública de archivos.
