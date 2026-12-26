# Open Penalty

Biblioteca de penaltis de fútbol para explorar jugadores, porteros, enfrentamientos y tandas. Se puede consultar la historia de un tiro y descargar los datos utilizados para calcular las estadísticas.

[Aplicación publicada](https://xatpy.github.io/open-penalty/) · [Lanzamientos de liga](https://xatpy.github.io/open-penalty/data/attempts.csv) · [Tandas](https://xatpy.github.io/open-penalty/data/shootouts_all.csv) · [Diccionario](https://xatpy.github.io/open-penalty/data/data_dictionary.csv) · [Créditos](https://xatpy.github.io/open-penalty/data/CREDITS_AND_LICENSES.md)

Los enlaces apuntan al último despliegue. Comprueba su versión en el [manifiesto publicado](https://xatpy.github.io/open-penalty/data/manifest.json). Generar una distribución local no cambia la web remota.

## Cobertura del corte de diciembre de 2026

| Colección | Modelo local | Descarga pública individual |
|---|---:|---:|
| LaLiga 2000/01–2025/26, histórico parcial | 2.838 | 2.838 |
| Premier League 2002/03–2025/26 | 2.251 | 2.251 |
| Serie A 2003/04–2025/26 | 2.815 | 2.815 |
| Ligue 1 2004/05–2025/26 | 2.284 | 2.284 |
| Bundesliga 2003/04–2025/26 | 1.853 | 1.853 |
| Tandas de Mundiales masculinos 1982–2026 y femeninos 1995–2023, Eurocopas 1976–2024 y Copas América 1993–2024 | 1.054 | 1.054 |
| Penaltis en juego de Euro 2016, 2020 y 2024, Mundiales 2018 y 2022, Mundiales femeninos 2019 y 2023 y Copa América 2024 | 156 | 156 |

La web ofrece también agregados de temporada, con la conversión de las cinco ligas y la comparativa entre LaLiga y Premier League. El modelo de trabajo sabe a qué lado fue el balón en 9.065 de los 12.041 tiros de liga: 541 por Wyscout (2017/18) y 8.524 por la narración de cada partido, por el punto de la portería que dan FotMob (2020/21 a 2023/24) y StatsBomb Open Data (sobre todo LaLiga 2004/05 a 2010/11 y 2015/16) por anotaciones hechas a mano viendo el vídeo o por crónicas leídas una a una (`config/history/shot_zones_*.csv`, `scripts/build_shot_zones.py`). La distribución solo incluye las fuentes autorizadas en el registro de derechos; el recuento de cada temporada está en `coverage.csv`. Falta casi todo lo anterior a 2007/08. El movimiento del portero consta en 364 tiros de la Premier 2023/24 y la Serie A 2020/21 y 2022/23, según el Penalty Kick Dataset de Rodrigo Arede (CC BY-NC-SA 4.0, licencia que conservan esos valores), y en 18 anteriores a 2012, según las crónicas. No se deduce el movimiento del portero del destino del balón.

El modelo de trabajo reúne 12.041 registros de liga y 42.741 partidos. Incluye inferencias, una repetición anulada y un pase indirecto. La conversión excluye pases, anulaciones y resultados desconocidos. La descarga de liga contiene los 12.041 tiros: 541 de Wyscout (CC BY 4.0), 10.059 históricos basados en football-data de David Schoch (ODC-By 1.0), 297 que esa fuente no anota y constan en la narración del partido o, tres de ellos, en StatsBomb (`config/history/commentary_penalties.csv`, `scripts/build_commentary_penalties.py`), 554 de la temporada 2025/26, que Schoch aún no tiene (11footy; `config/history/recent_*.csv`, `scripts/build_recent_seasons.py`), y 590 que solo constan en 11footy (CC BY-NC 4.0, licencia que conservan; `config/history/penalties_11footy.csv`, `scripts/build_11footy_penalties.py`). En LaLiga y Premier 2018/19–2024/25 llevan porteros y desenlaces documentados por Open Penalty con su enlace de referencia por evento; 12.018 de los 12.041 tiros tienen portero identificado. Fuera de esas temporadas sale de las alineaciones publicadas de cada partido, con los cambios y expulsiones anteriores al tiro (`config/history/match_keepers_*.csv`, `scripts/build_match_keepers.py`). Los 124 que las alineaciones no resuelven se leyeron uno a uno en una crónica o ficha del partido (`config/history/keeper_decisions.csv`, con su enlace). Los 7.067 de Premier 2002/03–2016/17, Bundesliga, Serie A y Ligue 1 (generados con `scripts/build_schoch_leagues.py`, que fija `config/history/leagues.json`) tienen la ficha del lanzador deducida de su nombre: `taker_identity_basis` dice cómo en cada fila y [Identidades](IDENTIDADES.md) explica las reglas. Se excluyen las temporadas con más de un 2 % de partidos sin incidencias (Premier 2000–02, Bundesliga y Serie A 2000–03, Ligue 1 2000–04) y los partidos de promoción; la Ligue 1 2019/20 se suspendió tras 279 partidos. En las temporadas antiguas la fuente apenas anota los penaltis fallados. Las dos fuentes añadidas los completan desde 2003/04 en la Premier y desde 2006/07 en las otras cuatro ligas; las 15 ediciones anteriores llevan `misses_underrecorded = true` en `coverage.csv` y en los agregados, y no cuentan en las tasas de conversión; cada fila de `attempts.csv` lleva la misma marca. Las 108 tandas tienen 770 goles en 1.054 tiros y su propio denominador. De ellas, 89 proceden de las listas de tandas de Wikipedia con revisión fijada (`scripts/import_wiki_shootout_lists.py`); en esas un fallo figura como `not_scored` porque la fuente no distingue parada, palo o fuera. Los 41 penaltis en juego de torneos tienen 30 goles, se concilian con el marcador de cada partido y forman otra colección.

## Reconstrucción a 0 €

Desde la raíz, con Python 3.11 o posterior, SQLite y zonas horarias IANA disponibles. El procesamiento usa la biblioteca estándar y fuentes gratuitas fijadas por SHA-256. No hace falta una cuenta ni una clave de API.

```sh
python3 -m pipeline.rights --verify-only
python3 -m pipeline fetch
python3 -m pipeline build --offline
python3 -m pipeline validate
python3 -m pipeline.keeper_pilot
python3 -m pipeline.export_static --mode demo-local
python3 scripts/check_tests.py
python3 -m pipeline.release --drill-revocation
python3 scripts/check_web.py
python3 -m http.server 8080 --bind 127.0.0.1 --directory dist/public-site-v1
```

Abre [la web local](http://127.0.0.1:8080/). Para el primer arranque hace falta conexión. Con los 122 ficheros ya descargados se puede omitir `fetch`. `build` no toca una base que ya existe salvo que se añada `--replace`. Si cambia un hash, investiga la fuente y conserva la última copia válida. Evita actualizar hashes a ciegas.

- `data/open-penalty.sqlite` contiene la base v1 de 2.820 registros. La construcción valida v2 en memoria. El exportador materializa el modelo ampliado en una copia temporal.
- `data/reports/validate_manifest.json` registra fuentes, huellas, auditoría de CSV y cobertura. Los informes de porteros se generan en `data/reports/e1/`.
- `web/data/demo/` contiene material de trabajo. Evita publicar el directorio web de desarrollo o la raíz del repositorio.
- `dist/public-site-v1/` y `dist/open-penalty-public-v1.zip` son las salidas comprobadas. Los nombres se conservan por compatibilidad. La versión interna del corte es `2026.12.26-v11`.
- `python3 -m pipeline.export_static --mode public-release` genera opcionalmente los datos sueltos en `dist/public-v1/` con las mismas comprobaciones.

## Verificación y contribuciones

Sin caché se pueden ejecutar las pruebas sintéticas con `python3 -m unittest discover -s tests -v`. Las integraciones se omiten hasta reconstruir. El comando `python3 scripts/check_tests.py` falla si se omite una sola prueba. El control de navegador requiere Chrome o Chromium, configurable con la variable `CHROME`. Para comprobar sintaxis se usa `node --input-type=module --check < web/app.js` (y los demás módulos de `web/`). El [workflow](.github/workflows/ci.yml) limita la ejecución alojada a repositorios públicos. No despliega ni publica artefactos.

Para corregir un dato, abre su ficha y aporta la clave de evento, el campo, el valor propuesto y una referencia comprobable. Indica si es una inferencia. Evita adjuntar vídeos o datos personales innecesarios. Las nuevas fuentes deben documentar coste, operaciones autorizadas y pruebas de retirada.

## Documentación

- [Fase A, controles, recuperación e incidencias](docs/manuals/FASE_A.md)
- [Licencias y límites por componente](LICENCIAS.md) y [registro de derechos](config/rights/sources_rights.json)
- [Piloto](PILOTO.md), [histórico español](LALIGA.md) e [identidades](IDENTIDADES.md)
- [Manual de anotación](docs/manuals/MANUAL_ANOTACION_v1.md) y [vídeo](VIDEOS.md)
- [Visión inicial](VISION_INICIAL.md), [plan](plan/PLAN_MAESTRO.md) y [registro de sesiones](plan/ESTADO.md)

El siguiente piloto propuesto es validar la perspectiva del balón y anotar el movimiento del portero en LaLiga 2017/18 con evidencias autorizadas y revisión independiente.
