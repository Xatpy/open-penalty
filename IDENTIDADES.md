# Identidades de lanzadores de Primera División · 2000/01–2024/25

[515 perfiles](data/reports/laliga_takers.csv) · [Alias por club y temporada](data/reports/laliga_aliases.csv) · [Decisiones documentadas](data/reports/identity_decisions.csv) · [Revisión pendiente](data/reports/identity_review.csv)

De las 588 etiquetas originales, nueve se usan para futbolistas distintos según el club y la temporada. Hay 68 perfiles con más de una variante tras excluir las correcciones de autoría. El histórico contiene 2.392 registros. Se han asignado 2.391 a 515 perfiles de trabajo. El caso restante sigue en el histórico sin sumar en ningún perfil. Las frecuencias reflejan la [cobertura disponible](LALIGA.md), con huecos importantes en las primeras temporadas.

## Qué se puede comprobar

| identity_basis | Registros | Evidencia y límites |
|---|---:|---|
| wyscout | 113 | Identificador de jugador del piloto de 2017/18. Se comprobaron los 57 enlaces de persona. |
| goal_log | 1.583 | Además de la regla de nombre, club y campaña, existe una fila compatible en el archivo de goles de Schoch. Es el mismo autor y no equivale a una verificación independiente. |
| confirmation | 20 | La ficha o crónica enlazada respalda la atribución. |
| correction | 7 | La fuente de contraste indica otro lanzador. La corrección solo se aplica al evento. |
| club_season | 668 | Asociación contextual por nombre original, equipo y temporada. Incluye muchos tiros sin gol. Son propuestas revisables. |
| disputed | 1 | No se atribuye el registro a un lanzador. |

El archivo de revisión contiene los 668 casos contextuales y el litigioso. Priorizar los 83 perfiles en los que todos los registros son contextuales. La ausencia de una coincidencia en goles no equivale a una identidad errónea. La tabla de goles termina en noviembre de 2024 y no incluye los fallos.

## Cómo consultar

En [laliga.csv](data/reports/laliga.csv) y la vista SQLite laliga, person_id identifica a la persona en Open Penalty, raw_name conserva la grafía de Schoch y taker muestra el nombre elegido. taker_id conserva el ID de Wyscout cuando existe en ese lanzamiento. Para obtener el ID del proveedor asociado al perfil consultar es_people.wyscout_id. La vista laliga_original conserva la versión previa a esta capa. El resto de ligas mantiene sus identificadores originales.

Por ejemplo, los registros de «Suarez L.» se dividen entre Luis Suárez en Barcelona y Atlético y Luis Javier Suárez en Granada y Almería. Los tres nombres de Xabi Prieto se agrupan en un solo historial. Consultas de control:

```sql
SELECT person_id, taker, team, count(*) AS registros
FROM laliga WHERE raw_name = 'Suarez L.'
GROUP BY person_id, taker, team;

SELECT display_name, records, context_only
FROM laliga_takers WHERE context_only = records
ORDER BY records DESC, display_name;

SELECT local_date, raw_name, taker, rationale, identity_url
FROM laliga WHERE identity_basis IN ('correction','disputed')
ORDER BY local_date;
```

El recuento records incluye las ocasiones de resultado pendiente y el pase de Messi a Suárez. Los perfiles muestran esas dos categorías aparte. No se modificaron resultados ni minutos al adjudicar una identidad.

## Cómo se mantiene

1. [Personas](config/history/takers.csv) fija IDs internos persistentes. Para añadir un jugador, asignar un ID nuevo sin renumerar los existentes. No usar la coincidencia del nombre visible como clave. La columna goal_alias contiene variantes revisadas del segundo archivo.
2. [Reglas](config/history/aliases.csv) relaciona cada etiqueta exacta con una persona únicamente para el club y las temporadas enumeradas. Una etiqueta nueva o una colisión detiene la reconstrucción. No se asigna automáticamente por parecido.
3. [Decisiones](config/history/decisions.csv) tiene prioridad por event_key, fecha, club y grafía original. Documentar la fuente y el motivo. Si la atribución sigue en disputa, dejar person_id vacío. La fila con «Dealbert» se atribuye a Tino Costa solo en el [Valencia–Espanyol de 2011](https://elpais.com/deportes/2011/12/04/actualidad/1322986913_850215.html). Por eso el informe de alias excluye las correcciones.
4. [Conciliación](pipeline/identities.py) comprueba las reglas y el ID del piloto. Para goles busca la misma fecha, equipos, resultado, equipo goleador, minuto ±1 y nombre compatible. Compara los conjuntos de palabras normalizadas de tres o más letras por inclusión o una variante explícita. Si hay más de una fila compatible no se acredita el cruce. supporting_goal_row cuenta desde cero sin cabecera. Los hashes de los tres catálogos quedan registrados en identity_inputs.
5. Conservar las [atribuciones de los datos](data/reports/README.md) y los enlaces de las decisiones. Para reconstruir y auditar en local, con la caché ya descargada:

```sh
python3 -m pipeline build --offline --replace
python3 -m unittest -v
for report in laliga laliga_review laliga_takers laliga_aliases identity_review identity_decisions all_records; do
  python3 -m pipeline.report "$report" --csv > "data/reports/$report.csv"
done
```

## Las otras ligas

Las tablas anteriores describen LaLiga en la base v1. Los 7.067 tiros de Premier 2002/03–2016/17, Bundesliga, Serie A y Ligue 1 no traen identificador de jugador, solo un nombre abreviado («Immobile C.»). [El generador](scripts/build_league_people.py) deduce la ficha y escribe tres ficheros. Con `--check` comprueba que se reproducen, también en la CI.

| Fichero | Contenido |
|---|---|
| [league_takers.csv](config/history/league_takers.csv) | Ficha de cada tiro y en qué se basa |
| [league_person_merges.csv](config/history/league_person_merges.csv) | 70 fichas duplicadas que se unen a otra: 44 por mismo nombre completo y 26 confirmadas a mano, con su evidencia |
| [person_names.csv](config/history/person_names.csv) | 222 fichas que pasan de inicial o apellido a nombre completo |

| taker_identity_basis | Tiros | Evidencia |
|---|---:|---|
| goals_csv_fullname | 5.248 | El CSV de goles de Schoch da el nombre completo en la fila de ese mismo gol. |
| goals_csv_club_season | 267 | Único goleador de ese club y temporada con ese apellido e inicial. |
| schoch_name_league | 1.348 | Mismo nombre abreviado que otro tiro ya identificado en la misma liga. |
| schoch_fullname | 102 | La incidencia ya trae el nombre completo. |
| schoch_name_only | 101 | Solo hay nombre abreviado. |
| ambiguous_name | 1 | «Mancosu M.» en Serie A 2023/24: puede ser Matteo o Marco. Sin ficha. |

Además, [person_merges.csv](config/history/person_merges.csv) une 16 fichas de LaLiga con las de Wyscout ([generador](scripts/build_person_merges.py)). Un ID retirado nunca se reutiliza: queda en `former_ids` de `people_index.json` y la web redirige a la ficha actual.

## Fotos de las fichas

`scripts/build_person_photos.py` busca a cada persona en Wikidata y toma su foto de Wikimedia Commons. El nombre solo nunca basta: hace falta además la fecha de nacimiento de la fuente deportiva, o el mismo club en la misma temporada, o el mismo club (Wikidata sin fechas o categorías de Wikipedia) con el nombre completo. Si dos candidatos empatan, la ficha queda sin foto. Las reglas están en [pipeline/photos.py](pipeline/photos.py) y el motivo de cada foto, en la columna `basis` de [photos.csv](config/photos/photos.csv).

- `--check` repite todas las decisiones sin red, desde la copia fechada de [candidates.json](config/photos/candidates.json). De las fechas de nacimiento solo se guarda si coinciden.
- Para retirar o corregir una foto se apunta la ficha en [review.csv](config/photos/review.csv) con su motivo y se ejecuta `--decide`.
- `scripts/build_photo_review.py` crea una página local para repasarlas todas, con las menos seguras primero.
