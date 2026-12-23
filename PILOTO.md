# Cinco grandes ligas · 2017/18

**541 lanzamientos en 473 de los 1.826 partidos de liga regular.** Se han cruzado los calendarios completos y los marcadores finales de las dos fuentes. Los 1.353 partidos restantes no tienen penaltis identificados en estos ficheros. No se ha comprobado el censo contra todas las actas o vídeos.

| Competición | Partidos | Tiros | Goles | Cruces con Schoch |
|---|---:|---:|---:|---:|
| Bundesliga | 306 | 93 | 68 | 93 |
| LaLiga | 380 | 113 | 81 | 113 |
| Ligue 1 | 380 | 129 | 99 | 128 |
| Premier League | 380 | 80 | 56 | 80 |
| Serie A | 380 | 126 | 89 | 126 |
| Total | 1.826 | 541 | 393 | 540 |

[Resumen](data/reports/summary.csv) · [Decisiones y fuentes por evento](data/reports/adjudications.csv)

[Base SQLite](data/open-penalty.sqlite) · [Lanzamientos](data/reports/penalties.csv) · [Lanzadores](data/reports/takers.csv) · [Porteros](data/reports/keepers.csv) · [Revisión](data/reports/review.csv) · [Atribución y licencias](data/reports/README.md)

## Uso

Python 3.11 o superior, SQLite y zonas horarias del sistema. Probado con Python 3.15 en macOS. Solo biblioteca estándar. No hay cuentas, claves, servidores ni dependencias de pago. Desde la raíz del proyecto:

```sh
python3 -m pipeline build
python3 -m pipeline.report summary
python3 -m pipeline.report adjudications
python3 -m pipeline.report takers
python3 -m pipeline.report keepers
python3 -m pipeline.report review
python3 -m unittest -v
```

El piloto usa nueve archivos públicos. La ejecución completa incluye también los 25 ficheros adicionales del [histórico español](LALIGA.md), incluidos los ZIP multiliga. La caché está en data/raw. La base y la caché son regenerables y quedan fuera de Git. Para reconstruir sin red y actualizar las copias CSV locales:

```sh
python3 -m pipeline build --offline --replace
for report in penalties takers keepers review sources summary adjudications; do
  python3 -m pipeline.report "$report" --csv > "data/reports/$report.csv"
done
```

El control SHA-256 se aplica también a ficheros ya descargados. Si difieren, conservarlos aparte, investigar el cambio y volver a obtener la versión fijada. No actualizar el hash sin revisar el contenido y la licencia. Las pruebas de integración requieren la caché. Si falta el ZIP de eventos se omiten hasta ejecutar la carga inicial.

## Cómo se construye

1. [Fuentes](pipeline/sources.py) fija versiones, URLs, créditos y hashes. Los eventos se leen por bloques desde el ZIP, sin descomprimir las siete ligas en disco ni mantener todos los eventos en memoria.
2. [Configuraciones](config/) recoge cada edición con sus clubes y equivalencias de lanzador. Para preparar los nuevos mapas se contrastaron calendarios, equipos, nombres, marcador y minuto. El cruce no supone verificación independiente de cada identidad. Se excluyen únicamente seis partidos de promoción identificados por índice, fecha y equipos, cuatro franceses y dos alemanes.
3. [Conciliación](pipeline/reconcile.py) usa fecha local, equipos y marcador final. Cada tiro debe tener un único candidato de Schoch a ±1 minuto con el mismo equipo y lanzador, salvo omisión documentada. Cada incidencia solo se consume una vez. Se valida que el tirador estuviera en el campo, admitiendo ambas situaciones si hubo sustitución en el mismo minuto. La hora original de ambos proveedores se conserva cuando existe.
4. Los 393 goles llevan la etiqueta 101 y tienen incremento de marcador en Schoch. Entre los 148 no convertidos hay 16 tiros al marco, 19 fuera, 111 paradas inferidas por zona e intervención posterior y dos paradas contrastadas mediante crónicas. El marco no descarta un toque previo. La ausencia de incremento por sí sola no clasifica los fallos.
5. Se reconstruye el once rival a partir de sustituciones y expulsiones. En 504 ocasiones el guardameta coincide con el autor del evento defensivo rival inmediatamente posterior del mismo partido y periodo, a 0–5 segundos. En una más intervino un jugador de campo bajo palos. En 36 se utilizó solo la alineación.
6. [Construcción](pipeline/__main__.py) genera una instantánea completa en un directorio temporal, comprueba integridad y claves foráneas y sustituye el fichero anterior solo si termina correctamente. No editar la instantánea a mano. Cualquier corrección futura debe almacenarse separadamente para sobrevivir a las reconstrucciones.

## Consultas y trazabilidad

El [esquema](pipeline/schema.sql) separa fuentes, ediciones, equipos, jugadores, partidos, zonas, intentos y evidencias. Los IDs de partido, persona, equipo, temporada y lanzamiento siguen los identificadores del proveedor de eventos. Las claves de Schoch son el fichero versionado, el índice de partido y el índice de incidencia, ambos desde cero. Para rastrear un caso:

```sql
SELECT p.local_date, p.home, p.away, p.taker, p.keeper, p.outcome,
       p.id AS wyscout_event, e.tags, e.next_keeper_event, d.schoch,
       m.schoch_index, e.incident_index, e.schoch_name, e.schoch_clock
FROM penalties p JOIN evidence e ON e.attempt_id = p.id
JOIN matches m ON m.id = p.match_id JOIN editions d ON d.id = m.edition_id
WHERE p.id = 179894849;
```

## Calidad y excepciones

La vista review contiene 78 avisos que pueden coincidir en un mismo tiro. Hay 42 diferencias de un minuto (minute_delta = minuto Wyscout menos minuto Schoch) y 36 porteros inferidos solo por alineación. Las paradas inferidas se filtran aparte por outcome='save_inferred'. provider_side mantiene la lateralidad de la etiqueta original sin prometer una perspectiva visual validada. Los 541 keeper_direction son NULL.

Los cinco casos siguientes se fijan en la configuración por evento e identidad original, se registran en adjudications y conservan las etiquetas y el lanzador original en evidence. Consultar el [CSV de decisiones](data/reports/adjudications.csv) para ver los enlaces de contraste.

- 224291816 · Wendell ejecutó el penalti ante Mainz. Wyscout identifica a Bailey, que anotó en juego.
- 196253975 · La etiqueta 403 de Salihović no indica pie. Una fuente del tiro identifica el izquierdo.
- 178487325 · El centrocampista Amadou defendía la portería del Lille tras la expulsión del titular.
- 190030056 · El penalti parado a De Préville no aparece en Schoch. Se mantienen vacíos los campos de esa fuente.
- 240631365 · La crónica identifica una parada a Cabella donde el evento posterior de Wyscout es un despeje.

## Límites de extensión

Las cinco configuraciones comparten identificadores de Wyscout. Una nueva edición exige comprobar los derechos, fijar los hashes y totales, validar las correspondencias de clubes y nombres y revisar excepciones. El sistema no resuelve automáticamente homónimos, tandas, prórrogas, anulaciones ni repeticiones. Las decisiones documentadas se aplican solo a su evento. La consulta de los 113 tiros originales en penalties conserva todos los valores del piloto de LaLiga.
