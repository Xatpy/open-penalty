# Primera División española · 2000/01 a 2024/25

[Calendario y cobertura por temporada](data/reports/laliga_summary.csv) · [2.392 registros](data/reports/laliga.csv) · [Clubes por temporada](data/reports/laliga_clubs.csv) · [32 pendientes](data/reports/laliga_review.csv)

Los 25 calendarios contienen 9.500 partidos de 42 clubes. En 2.048 partidos hay alguna incidencia etiquetada como penalti. El resultado es un inventario histórico parcial. No usarlo para proclamar récords ni comparar tasas de conversión entre épocas. En las tres primeras temporadas hay 837 fichas sin eventos. En 2003/04 todos los registros detectados son goles, indicio de un sesgo de cobertura. Tener todos los goles de un partido tampoco demuestra haber recogido todos los fallos.

Este documento describe la base SQLite v1. La descarga pública añade porteros y desenlaces documentados en 2018/19–2024/25, así que sus recuentos por resultado son distintos: consulta el [README](README.md) y el [diccionario](https://xatpy.github.io/open-penalty/data/data_dictionary.csv).

## Cómo usar los datos

Desde la raíz, con Python 3.11 o posterior y sin claves ni suscripciones:

```sh
python3 -m pipeline build
python3 -m pipeline.report laliga_summary
python3 -m pipeline.report laliga_review
python3 -m unittest -v
```

Para regenerar los informes locales desde la caché:

```sh
python3 -m pipeline build --offline --replace
for report in laliga laliga_summary laliga_review laliga_clubs laliga_takers laliga_aliases identity_review identity_decisions all_records sources; do
  python3 -m pipeline.report "$report" --csv > "data/reports/$report.csv"
done
```

En [SQLite](data/open-penalty.sqlite), laliga contiene los datos españoles, penalties conserva los 541 lanzamientos del piloto de cinco ligas y all_records reúne ambos conjuntos sin duplicar los 113 comunes. Usar event_key para distinguir eventos. Las claves es: dependen de la versión del fichero. El CSV consolidado tiene 2.820 filas. Para obtener los casos de un club por campaña:

```sql
SELECT season, matches, with_events, records, goals_including_inferred, unknown, passes
FROM laliga_clubs WHERE club = 'Athletic Bilbao' ORDER BY season;
```

Los nombres de club son equivalencias del [manifiesto](config/history/spain.json). with_events indica partidos con al menos una incidencia de cualquier tipo. score_complete cuenta partidos con incidencias y una secuencia válida de marcadores que llega al resultado final. records mide las ocasiones registradas a favor de cada club. En el CSV por evento, raw_name reproduce la etiqueta del lanzador. [La resolución de identidades](IDENTIDADES.md) añade person_id y el nombre unificado en taker. Fuera de 2017/18 el identificador de Wyscout del evento, la zona, el pie y el portero quedan vacíos. El minuto numérico deriva del reloj de Schoch y conserva el original en clock.

## Cómo se clasifica cada registro

| method | Filas | Evidencia |
|---|---:|---|
| paired | 113 | Enlace con 2017/18 por archivo, partido e incidencia. Se comprueba nombre, reloj e incremento. Hay 81 goles y 32 tiros no convertidos. |
| score_event | 1.768 | El marcador aumenta en un gol para el equipo ejecutor en el propio evento. |
| goals_csv | 92 | Marcador incompleto. Coincidencia única con la tabla de goles del mismo autor por fecha, ambos clubes, marcador final, equipo, minuto ±1 y al menos una palabra del nombre normalizado. Es una inferencia, con riesgo de confundir rechaces o nombres similares. |
| score_balance | 386 | No hay incremento en el evento y el resto de la secuencia explica el resultado final. Se infiere que no hubo gol directo, sin atribuir parada. |
| pass | 1 | [Messi cedió el balón a Suárez contra el Celta](https://www.fcbarcelona.es/es/noticias/781296/un-ano-del-penalti-indirecto-ejecutado-por-leo-messi-y-luis-suarez). Se separa de los tiros directos. |
| unknown | 32 | Evidencia insuficiente. No contabilizar como fallos. |

Los 1.941 goles incluyen 1.860 inferidos. Los 418 no convertidos incluyen 386 inferencias. El cruce con goles no es una segunda fuente independiente. Para auditar cada registro, source indica el archivo, game_idx e incident_idx los índices desde cero, y goal_row señala la fila del CSV de goles contando desde cero sin la cabecera. Los índices remiten al corte fijado mediante SHA-256 en sources.

## Fuentes y control

El histórico utiliza [football-data de David Schoch](https://github.com/schochastics/football-data/tree/6ba5e7e8f8657b6ccdeb0e89778765423f8d5aaf/data/goals_time2) y su [tabla de goles española](https://github.com/schochastics/football-data/blob/6ba5e7e8f8657b6ccdeb0e89778765423f8d5aaf/data/goals_time/esp-primera-division.csv), bajo [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/). Para el enriquecimiento de 2017/18, véanse [atribución y permisos](data/reports/README.md).

Se comprueba que cada uno de los 20 clubes por edición reciba una vez a los otros 19. En 2001/02 el fichero invierte la localía del [Espanyol–Osasuna del 7 de octubre](https://www.worldfootball.net/match-report/co97/spain-primera-division/ma1838914/rcd-espanyol_ca-osasuna/). La corrección solo se aplica a esa ficha sin incidencias y con resultado 1–1. Se conserva la referencia en es_fixtures.correction_url. La ausencia de datos de Real Oviedo en los lanzamientos de este corte no prueba que no ejecutara penaltis.
