"""Public release packager, P0 acceptance gate, and source revocation/rollback drill (E5: OP-05.03 to OP-05.06 / P05-P08)."""
import argparse
import csv
from collections import Counter
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from .export_static import EXPORT_VERSION, export_bundle
from .rights import CURATED, CURATED_HISTORY, EVENTS, LEAGUE, allowed, artifact_map, load_registry, require_release_policy
from .photos import FREE_LICENSE, PHOTOS_CSV, PUBLIC_JSON, export_photos
from .preflight import prepare_all
from .public import ADDED_METHODS, COMMENTARY_PENALTIES, FIELD_SOURCES, FOOTY_PENALTIES, BASES
from .recent import INCIDENTS, MATCHES, PENALTIES
from .sources import digest
from .tournaments_shootouts import ALL_SHOOTOUT_CSV_COLS, ZONE_COLUMNS, export_all_shootouts
from .tournament_penalties import CSV_COLS as TOURNAMENT_PENALTY_COLS, STATSBOMB_CSV, STATSBOMB_LICENSE, STATSBOMB_TOTALS, export_tournament_penalties
from .wc2018_shootouts import export_wc2018_shootouts
from .match_keepers import KEEPER_SOURCES, METHODS, keeper_allowed, load_match_keepers
from .zones import SHOOTOUT_ZONES, ZONE_FIELDS, ZONE_SOURCES, dive, load_zones, miss_outcome, resolve

LEAGUE_ROWS = 12041
SCHOCH_ROWS = 10600  # Wyscout and Schoch alone: what is left with every added source withdrawn
WEB_MODULES = ("app.js", "core.js", "components.js", "views-league.js", "views-stats.js", "views-tournaments.js")
WEB_FONTS = ("fonts/archivo-latin.woff2", "fonts/archivo-latin-ext.woff2", "fonts/OFL.txt")
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data/open-penalty.sqlite"
DEFAULT_RAW = ROOT / "data/raw"


def photos_allowed(registry: dict) -> bool:
    return allowed(artifact_map(registry), [PHOTOS_CSV])


def _write_transparency_docs(site_dir: Path, data_manifest: dict, wc_summary: dict, all_so_summary: dict, tp_summary: dict) -> None:
    flagged = sum(a["misses_underrecorded"] for a in data_manifest["historical_aggregates"])
    with (site_dir / "data/attempts.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    extra, listed = (sum(r["outcome_method"] == method for r in rows) for method in ADDED_METHODS)
    dives = sum(bool(r["keeper_direction"]) for r in rows)
    keepers = sum(bool(r["keeper"]) for r in rows)
    sided = sum(bool(r["provider_side"]) for r in rows)
    readme_es = f"""# Open Penalty · Distribución pública ({EXPORT_VERSION})

- **Presupuesto y acceso:** 0 € · Consulta y descarga abiertas sin registro ni claves de API.
- **Alcance de esta versión pública:**
  - **Penaltis de liga:** {data_manifest['records_exported']} lanzamientos de las cinco grandes ligas: LaLiga 2000/01–2025/26, Premier League 2002/03–2025/26, Bundesliga y Serie A 2003/04–2025/26 y Ligue 1 2004/05–2025/26. Las cinco ligas de 2017/18 proceden de Wyscout Open Data (CC BY 4.0) y las de 2025/26, de 11footy (CC BY-NC 4.0). El resto se basa en football-data de David Schoch (ODC-By 1.0). {sided} tiros dicen a qué lado fue el balón. En LaLiga y Premier 2018/19–2024/25 Open Penalty añade porteros y desenlaces documentados, cada uno con su enlace de referencia; en las demás temporadas el portero sale de la alineación publicada del partido y de los cambios anotados antes del tiro ({keepers} tiros tienen portero; donde un cambio, una expulsión o la falta de alineación lo dejan en duda sale de una crónica del partido, citada una a una, con `keeper_method = documented_report` o `emergency+documented`) y el lanzador se une a su ficha por nombre: el nombre completo de la lista de goleadores de la misma fuente y el nombre abreviado dentro de cada liga (un tiro de homónimos sin distinguir queda sin ficha; la columna `taker_identity_basis` dice cómo se atribuyó cada uno). {extra} penaltis que esa fuente no anota, casi todos fallados entre 2007/08 y 2012/13, constan en la narración minuto a minuto de cada partido (`outcome_method = commentary_only`). Otros {listed}, casi todos de 2001/02 a 2010/11, constan en la lista de incidencias de 11footy (`outcome_method = event_list_only`). Se excluyen las temporadas en que la fuente no registra incidencias y los partidos de promoción.
  - **Tandas de penaltis de grandes torneos internacionales (1976–2026):** {all_so_summary['total_kicks']} lanzamientos ({all_so_summary['total_goals']} goles) en {all_so_summary['shootouts_count']} tandas verificadas turno a turno: Mundiales masculinos 1982–2026 y femeninos 1995–2023, Eurocopas 1976–2024 y Copas América 1993–2024. Las tandas anteriores a 2016 y las de la Copa América y el Mundial 2026 se documentan con listas de Wikipedia (CC BY-SA 4.0, revisión fijada); en ellas un fallo figura como `not_scored` porque la fuente no distingue parada, palo o fuera.
  - **Penaltis en juego de torneos internacionales:** {tp_summary['total_kicks']} lanzamientos ({tp_summary['total_goals']} goles) en {', '.join(tp_summary['competitions'])}, en colección separada de las tandas.
  - **Agregados históricos numéricos permitidos:** conversión por liga y temporada en las cinco ligas y comparativa LaLiga vs Premier League 2017/18–2025/26.
  - **Registros excluidos por derechos:** {data_manifest['records_excluded_by_rights']}. Los resultados marcados como inferidos (`goal_inferred`, `not_scored_inferred`) se deducen del marcador y no de una observación directa del tiro.
- **Limitaciones conocidas:**
  - En {flagged} temporadas antiguas la fuente apenas anota los penaltis fallados. Sus tiros se publican con `misses_underrecorded = 1`, pero no deben usarse para medir la conversión.
  - El lado al que va el portero (`keeper_direction`) solo consta en {dives} tiros: Premier League 2023/24, Serie A 2020/21 y 2022/23 y unos pocos anteriores a 2012. La zona del balón nunca sustituye a la estirada.
  - Los valores tomados del Penalty Kick Dataset de Rodrigo Arede (`shot_zones_arede.csv` en la evidencia de cada tiro) conservan su licencia, CC BY-NC-SA 4.0: con atribución, sin uso comercial y compartiendo igual.
  - Los porteros, los penaltis, los pies y la temporada 2025/26 tomados de 11footy (`match_keepers_11footy.csv`, `penalties_11footy.csv`, `shot_zones_11footy.csv` y `recent_*.csv` en la evidencia de cada tiro) conservan su licencia, CC BY-NC 4.0: con atribución y sin uso comercial.
  - Las zonas que citan `shot_zones_statsbomb.csv`, las de tandas con enlace a StatsBomb en `zone_url` y los penaltis de torneos con `source_license` de StatsBomb son datos de StatsBomb, publicados con su permiso. Sus condiciones de uso no permiten redistribuirlos sin él: https://github.com/statsbomb/open-data.
  - El punto de la portería de 2020/21 a 2023/24 (`shot_zones_fotmob.csv` en la evidencia) procede de FotMob a través de un repositorio público sin licencia declarada. Se usan solo hechos sueltos de cada tiro.
  - Perspectiva geométrica de las etiquetas de zona del proveedor pendiente de validación visual asimétrica.
  - No es una plataforma en tiempo real ni actualizada jornada a jornada.
- **Cómo usarlo en local:** descomprime el ZIP y ejecuta `python3 -m http.server 8080` dentro de la carpeta extraída; abre `http://localhost:8080/`.
- **Privacidad y rectificación:** los datos son hechos deportivos mínimos, sin fechas de nacimiento. {data_manifest['photos']['people_with_photo']} de {data_manifest['people_count']} fichas llevan una foto con licencia libre de Wikimedia Commons, con su autor y licencia en `data/people_photos.json`; la licencia cubre los derechos de autor, no los de imagen. Cualquier foto se retira si la persona lo pide o si no es ella. Para proponer una corrección con referencia verificable, utiliza GitHub Issues o el generador JSON local en la ficha de cualquier lanzamiento.
- **Créditos y licencias:** consultar `data/CREDITS_AND_LICENSES.md` y `data/data_dictionary.csv`.
"""
    readme_en = f"""# Open Penalty · Public Release ({EXPORT_VERSION})

- **Budget & access:** 0 EUR · Free consultation and download without registration or API keys.
- **Scope of this public release:**
  - **League penalties:** {data_manifest['records_exported']} attempts across the big five leagues: LaLiga 2000/01–2025/26, Premier League 2002/03–2025/26, Bundesliga and Serie A 2003/04–2025/26 and Ligue 1 2004/05–2025/26 ({sided} of them tell the side of the shot). The five 2017/18 leagues come from Wyscout Open Data (CC BY 4.0) and those of 2025/26 from 11footy (CC BY-NC 4.0); the rest builds on David Schoch's football-data (ODC-By 1.0). For LaLiga and Premier League 2018/19–2024/25 Open Penalty adds documented goalkeepers and outcomes with reference links; elsewhere the goalkeeper comes from the published line-up and the substitutions logged before the kick ({keepers} attempts have one; where a change, a red card or a missing line-up leaves the goalkeeper in doubt, a match report settles it, cited one by one, `keeper_method = documented_report` or `emergency+documented`) and takers are linked to a person record by name: the full name in the same source's scorer list and the short name within each league (one attempt by indistinguishable namesakes stays unlinked; column `taker_identity_basis` says how each one was linked). {extra} penalties that source does not log, most of them missed between 2007/08 and 2012/13, come from each match's commentary (`outcome_method = commentary_only`). Another {listed}, most of them from 2001/02 to 2010/11, come from the match events of 11footy (`outcome_method = event_list_only`). Seasons without incident data and relegation play-offs are excluded.
  - **International Tournament Penalty Shootouts (1976–2026):** {all_so_summary['total_kicks']} kicks ({all_so_summary['total_goals']} goals) across {all_so_summary['shootouts_count']} shootouts checked by the local rules engine: men's World Cups 1982–2026, women's World Cups 1995–2023, Euros 1976–2024 and Copa América 1993–2024. Shootouts before 2016, Copa América and World Cup 2026 are documented from Wikipedia lists (CC BY-SA 4.0, pinned revision); misses there are `not_scored` because the source does not tell saves from misses.
  - **International Tournament In-Match Penalties:** {tp_summary['total_kicks']} kicks ({tp_summary['total_goals']} goals) in {', '.join(tp_summary['competitions'])}, kept separate from shootouts.
  - **Records excluded by rights:** {data_manifest['records_excluded_by_rights']}. Outcomes flagged as inferred (`goal_inferred`, `not_scored_inferred`) are deduced from the score, not observed directly.
- **Known limitations:** in {flagged} older seasons the source barely logs missed penalties (rows flagged `misses_underrecorded = 1`; do not use them for conversion rates); the goalkeeper's dive (`keeper_direction`) is known for {dives} attempts only: Premier League 2023/24, Serie A 2020/21 and 2022/23 and a few before 2012; values taken from Rodrigo Arede's Penalty Kick Dataset (`shot_zones_arede.csv` in the evidence of each attempt) keep its CC BY-NC-SA 4.0 licence (attribution, non-commercial, share-alike); goalkeepers, penalties, kicking feet and the 2025/26 season taken from 11footy (`match_keepers_11footy.csv`, `penalties_11footy.csv`, `shot_zones_11footy.csv` and `recent_*.csv` in the evidence) keep its CC BY-NC 4.0 licence (attribution, non-commercial); the goal-mouth points of 2020/21 to 2023/24 (`shot_zones_fotmob.csv`) come from FotMob through a public repository without a declared licence, as single facts of each shot; zones citing `shot_zones_statsbomb.csv`, those of shoot-outs whose `zone_url` points to StatsBomb and tournament penalties with its `source_license` are StatsBomb data published with its permission and may not be passed on without it (https://github.com/statsbomb/open-data); provider shot zones remain labeled as provider zones pending independent visual orientation validation.
- **Run locally:** unzip and run `python3 -m http.server 8080`, then open `http://localhost:8080/`.
- **Photos:** {data_manifest['photos']['people_with_photo']} of {data_manifest['people_count']} player records carry a freely licensed photo from Wikimedia Commons; author and licence of each are in `data/people_photos.json`. The licence covers copyright, not personality rights. Photos are withdrawn on request.
- **Credits & licenses:** see `data/CREDITS_AND_LICENSES.md` and `data/data_dictionary.csv`.
"""
    changes_md = f"""# Historial de cambios · Open Penalty

## {EXPORT_VERSION}
- 115 penaltis en juego de seis torneos más: Mundiales femeninos 2019 y 2023, Euro 2020 y 2024, Mundial 2022 y Copa América 2024. Todos con lado, pie, portero y desenlace. `tournament_penalties.csv` pasa de 41 a 156 filas; en las nuevas, `source_license` es «StatsBomb Open Data» y `taker_id` y `keeper_id` van vacíos.
- Tres penaltis de LaLiga 2005/06 que faltaban: uno marcado por Samuel Eto'o en el Cádiz-Barcelona y, en el Barcelona-Racing, uno parado a Ronaldinho y otro marcado por Javier Casquero.
- Las filas anteriores no cambian. Todo procede de StatsBomb Open Data.

## 2026.12.26-v10
- 192 tiros de 20 tandas dicen ahora a dónde fue el balón, la altura y el pie: Euro 2020 y 2024, Mundial 2022, Mundiales femeninos 2019 y 2023 y Copa América 2024. Antes solo constaba en Euro 2016 y Mundial 2018. La columna nueva `zone_url` de `shootouts_all.csv` enlaza la fuente de la zona.
- 62 penaltis de liga más tienen lado, casi todos de LaLiga 2004/05-2010/11, Premier 2003/04 y la temporada 2015/16. También se rellenan alturas y pies que faltaban.
- Un fallo de Ronaldinho en 2005/06 que constaba como `not_scored_inferred` fue fuera (`off_target`).
- Todo ello procede de StatsBomb Open Data (`shot_zones_statsbomb.csv` y `shootout_zones_statsbomb.csv`).
- Corrección: el penalti de Ruud van Nistelrooy en el Manchester United-Arsenal de 2003/04 fue al larguero (`woodwork`), no fuera.
- `direct_valid`, en los agregados de `manifest.json`, ya no cuenta los tiros sin resultado conocido: LaLiga 2000/01 pasa de 15 a 14.
- Las fichas de portero avisan cuando incluyen temporadas en que la fuente apenas registra fallos.

## 2026.12.25-v9
- 56 penaltis de 2002/03 a 2011/12 dicen ahora a qué lado fue el balón, y 18 de ellos también a qué lado fue el portero. Salen de crónicas de partido de webs de aficionados, leídas una a una (`match_report`, `shot_zones_reports.csv` en la evidencia de cada tiro, con su enlace). Ningún otro valor cambia.

## 2026.12.24-v8
- Temporada 2025/26 completa en las cinco ligas: 1752 partidos y 554 penaltis (426 goles), todos con portero y 533 con el lado del tiro. Sale de 11footy (CC BY-NC 4.0); la narración de ESPN tiene 552 de los 554 y Transfermarkt, los 426 goles.
- 8944 penaltis dicen a qué lado fue el balón; antes eran 7374. Se cubre el hueco de 2022/23 y 2023/24 con el punto de la portería que da FotMob, que coincide con la narración en los 1277 tiros que describen las dos.
- 25 tiros de Serie A 2022/23 y Premier 2023/24 cambian de lado o de pie: la medida sustituye a la anotación hecha a mano.
- 291 fallos que constaban como `not_scored_inferred` dicen ahora si fueron parada, palo o fuera (`shot_coordinates`, `event_list` o `documented_outcome`). Los goles no cambian. 1550 tiros más tienen el pie del lanzador.
- 12018 penaltis tienen portero; antes eran 11330. 124 se han resuelto uno a uno con una crónica o una ficha del partido, citada en la evidencia (`documented_report`). En 18 de ellos se puso bajo palos un jugador de campo (`emergency+documented`), como Samuel Eto'o en el Athletic-Mallorca de 2003/04.
- Corrección del portero en un penalti: Nicolás Pareja, jugador de campo, y no Carlos Kameni, expulsado en la jugada, en el Espanyol-Recreativo de 2008/09.
- Corrección del lanzador en tres penaltis: Kaká, no Filippo Inzaghi, en el Milan-Udinese de 2007/08; Felipe Melo, no Miloš Krasić, en el Juventus-Lecce de 2010/11, e Isi Palazón, no Óscar Trejo, en el Rayo-Girona de 2022/23. Las fichas `sc:filippo-inzaghi` y `sc:it:krasic-m` desaparecen, porque solo tenían ese.
- 2660 personas tienen foto; antes eran 2506.

## 2026.12.24-v7
- 590 penaltis nuevos, casi todos de 2001/02 a 2010/11, que faltaban: 372 fallados y 218 marcados. Constan en la lista de incidencias de 11footy (CC BY-NC 4.0) y llevan `outcome_method = event_list_only`. Los goles se comprueban además con el goleador y el minuto de la fuente base. Las filas anteriores no cambian de clave.
- Las temporadas con la marca `misses_underrecorded` pasan de 31 a 15: ya se puede comparar la conversión desde 2003/04 en la Premier y desde 2006/07 en las otras cuatro ligas.
- 11330 penaltis de liga tienen portero; antes eran 10768. Nacho González, que paraba y lanzaba penaltis en Las Palmas, tiene una sola ficha.

## 2026.12.24-v6
- 10768 penaltis de liga tienen portero; antes eran 9964. Los nuevos son sobre todo de LaLiga hasta 2003/04 y de Serie A y Ligue 1 hasta 2007/08, y salen de las alineaciones de 11footy (CC BY-NC 4.0).
- Corrección: en tres penaltis contra el Schalke de 2003/04 figuraba de portero Michael Delura, que era delantero. Eran Frank Rost (uno) y Christofer Heimeroth (dos). Su ficha de portero desaparece.
- Se retira European Soccer Database (ODbL), porque compartir igual podía chocar con las fuentes sin uso comercial. Trece penaltis que tenían portero en la versión anterior se quedan sin él, y la ficha `gk:manu-fernandez` desaparece.
- Dos parejas de fichas eran la misma persona y se unen. Manuel Riemann es `sc:de:riemann-m`; Adrián González, `OP00332`. Los ID `gk:manuel-riemann` y `sc:es:adrian` siguen funcionando (`former_ids`).
- 23 nombres se completan o se escriben mejor sin cambiar de ID; por ejemplo, Leo Franco, Francesc Arnau, Sergio Aragoneses, Armando Ribeiro y Ricardo Pereira.
- 498 personas más tienen foto: de 2008 a 2506. 680 de los 863 porteros la tienen; antes, 214 de 792.

## 2026.12.24-v5
- 9964 penaltis de liga tienen portero; antes eran 2159. Sale de las alineaciones publicadas de cada partido y de los cambios y expulsiones anteriores al tiro (`keeper_method = lineup+schoch_subs` o `lineup_sub+schoch_subs`). La evidencia de cada tiro cita su fuente. Donde dos alineaciones no coinciden no se pone portero.
- Corrección del portero en cuatro penaltis: Álvaro Fernández, no André Ferreira (Premier 2021/22), Joel Robles, no Pau López (LaLiga 2018/19), y Stole Dimitrievski, no Alberto García, en dos (LaLiga 2018/19).
- Emiliano Martínez tenía dos fichas y ahora comparte una (`en:bdf:84032`). El ID `wy:player:7848` sigue funcionando (`former_ids`). Varias fichas de portero pasan de inicial o apellido a nombre completo.

## 2026.12.24-v4
- Dirección del tiro en Premier League 2023/24 y Serie A 2022/23, que no la tenían, y en uno más de Serie A 2020/21. Sale de una anotación hecha viendo los vídeos (Rodrigo Arede, CC BY-NC-SA 4.0).
- `keeper_direction` deja de estar vacía: 364 tiros de esas tres temporadas dicen hacia dónde fue el portero, con izquierda y derecha vistas por el lanzador.
- 31 penaltis de resultado desconocido (`unknown`) lo tienen ya: 22 goles y 9 fallos, deducidos del marcador final y de la lista de goles.
- Corrección del lanzador en dos penaltis: Ivica Banović, no Daniel Caligiuri, en el Wolfsburgo-Friburgo de 2009/10, y Claudio Terzi, no Erjon Bogdani, en el Cesena-Siena de 2011/12.

## 2026.12.24-v3
- 294 penaltis nuevos, casi todos fallados entre 2007/08 y 2012/13, que la fuente base no anota y la narración del partido sí (`outcome_method = commentary_only`). Su clave termina en `:c` y el minuto. Las filas anteriores no cambian de clave.
- Las temporadas con la marca `misses_underrecorded` pasan de 42 a 31: con los fallos añadidos, la conversión de 11 temporadas ya se puede comparar.

## 2026.12.24-v2
- 11 penaltis de resultado desconocido (`unknown`) lo tienen ya: 2 goles, 8 paradas y 1 fuera. Constan en la narración del partido y cuadran con el marcador final.
- Corrección: los penaltis de Benteke en el Arsenal-Aston Villa de 2013/14 y de Tamudo en el Rayo-Levante de 2011/12 figuraban como gol. Fueron parados y el gol llegó en el rechace.
- La conversión total pasa del 83,25 % al 83,16 %.

## 2026.12.24-v1
- 1134 fallos que constaban como `not_scored_inferred` dicen ahora si fueron parada, palo o fuera, según la narración del partido (`outcome_method = match_commentary`). Los goles y la conversión no cambian. Cambian las paradas y el ranking de porteros.
- Corrección: los tiros que la narración describe como cerca de una esquina, pero fuera, figuraban en `target` como a puerta. Ahora son `out`.

## 2026.12.23-v4
- 6898 de 10600 penaltis de liga dicen a qué lado fue el balón. Se rellenan `provider_side`, `height`, `foot` y `target` fuera de 2017/18, y la evidencia de cada tiro enlaza su fuente. Los nombres y el orden de las columnas no cambian.

## 2026.12.23-v3
- {data_manifest['photos']['people_with_photo']} fichas de jugador llevan una foto con licencia libre de Wikimedia Commons, con autor, licencia, año y enlace al original (`data/people_photos.json` y `data/photos/`). El resto muestra una silueta.
- Diseño nuevo de la web, con la letra Archivo (SIL OFL 1.1, `fonts/OFL.txt`) servida desde el propio sitio. Las direcciones de las páginas no cambian.
- Alberto Costa y Tino Costa son la misma persona y comparten ficha (`OP00216`). El ID `sc:alberto-costa` sigue funcionando (`former_ids`). En `attempts.csv` cambian el nombre y el ID del lanzador en sus tres penaltis de Ligue 1 2009/10.

## 2026.12.23-v2
- `attempts.csv` añade tres columnas al final: `fixture_id`, `taker_identity_basis` y `misses_underrecorded`. Las anteriores conservan nombre y posición.
- `data_dictionary.csv` describe todas las columnas y todos los valores posibles (columna nueva `values`).
- Un solo nombre por persona y por club en todas las temporadas; 222 fichas pasan de inicial o apellido a nombre completo.
- 69 fichas duplicadas unidas. Sus ID anteriores siguen funcionando (`former_ids` en `people_index.json`).
- El ranking de porteros divide solo entre tiros con desenlace detallado (gol, parada, palo o fuera). Los fallos sin desglose se muestran aparte.
- Corregidos: James Rodríguez y Tobias Werner tenían penaltis en la ficha de Jay Rodriguez y de Timo Werner; dos penaltis de Ligue 1 2011/12 figuraban como gol contra el marcador final; 191 resultados documentados citaban como fuente el fichero de incidencias.

## 2026.12.16-v2
- Distribución pública autocontenida y verificada con puerta de calidad P0.
- Proyección pública filtrada estrictamente por `config/rights/sources_rights.json`: {data_manifest['records_exported']} lanzamientos de liga (CC BY 4.0 y ODC-By 1.0) + {all_so_summary['total_kicks']} tiros en {all_so_summary['shootouts_count']} tandas internacionales (Mundiales masculinos y femeninos, Eurocopas y Copas América, 1976–2026) + {tp_summary['total_kicks']} penaltis en juego de la Euro 2016 y el Mundial 2018.
- Aplicación web estática accesible con buscador, explorador, rankings y comparativa LaLiga vs Premier, portería interactiva, fichas, cara a cara, tandas paso a paso, propuestas vía GitHub Issues y descargas CSV seguras contra inyección de fórmulas.
"""
    (site_dir / "README.es.md").write_text(readme_es, encoding="utf-8")
    (site_dir / "README.en.md").write_text(readme_en, encoding="utf-8")
    (site_dir / "CHANGES.md").write_text(changes_md, encoding="utf-8")


def _build_candidate(
    db_path: Path = DEFAULT_DB,
    raw_dir: Path = DEFAULT_RAW,
    out_site_dir: Path = ROOT / "dist/public-site-v1",
    out_zip_path: Path = ROOT / "dist/open-penalty-public-v1.zip",
    root: Path = ROOT,
    registry_path: Path | None = None,
) -> dict:
    """Build a self-contained static public site + reproducible ZIP archive (OP-05.03, OP-05.06 / P08)."""
    reg_path = registry_path or root / "config/rights/sources_rights.json"
    policy_hash = digest(reg_path)
    require_release_policy(load_registry(reg_path))
    prepare_all(root, raw=raw_dir)
    out_site_dir.mkdir(parents=True)
    data_dir = out_site_dir / "data"
    data_manifest = export_bundle(db_path, data_dir, mode="public-release", root=root, registry_path=reg_path)
    wc_summary = export_wc2018_shootouts([data_dir], raw_dir=raw_dir)
    all_so_summary = export_all_shootouts(data_dir, raw_dir=raw_dir, curated_path=root / CURATED,
                                          history_path=root / CURATED_HISTORY,
                                          zones_path=root / SHOOTOUT_ZONES if allowed(artifact_map(load_registry(reg_path)), [SHOOTOUT_ZONES]) else None)
    tp_summary = export_tournament_penalties(data_dir, raw_dir=raw_dir, statsbomb=root / STATSBOMB_CSV if allowed(
        artifact_map(load_registry(reg_path)), [STATSBOMB_CSV]) else None)

    # Photos are optional: withdrawing their source leaves a site without them, not a blocked site.
    if photos_allowed(load_registry(reg_path)):
        ids = {p["person_id"] for p in json.loads((data_dir / "people_index.json").read_text(encoding="utf-8"))}
        data_manifest["photos"] = export_photos(data_dir, root, ids)
    else:
        (data_dir / PUBLIC_JSON).write_text("{}\n", encoding="utf-8")
        data_manifest["photos"] = {"people_with_photo": 0, "files": 0}

    for path in sorted([*data_dir.glob("shootouts_*"), *data_dir.glob("tournament_penalties.*"), data_dir / PUBLIC_JSON]):
        data_manifest["files"][path.name] = {"sha256": digest(path), "bytes": path.stat().st_size}
    data_manifest["shootout_sources"] = {"wc2018": EVENTS, "curated": [CURATED], "historical": [CURATED_HISTORY]}
    data_manifest["tournament_penalty_sources"] = [*EVENTS, *([STATSBOMB_CSV] if tp_summary["total_kicks"] > 41 else [])]
    (data_dir / "manifest.json").write_text(json.dumps(data_manifest, indent=2, ensure_ascii=False) + "\n")

    # 3. Copy static web shell configured to read "./data" (never "./data/demo")
    html_src = (root / "web/index.html").read_text(encoding="utf-8")
    html_pub = html_src.replace(
        '<script type="module" src="./app.js"></script>',
        '<script>window.OPEN_PENALTY_DATA_ROOT = "./data";</script>\n  <script type="module" src="./app.js"></script>',
    )
    (out_site_dir / "index.html").write_text(html_pub, encoding="utf-8")
    shutil.copy2(root / "web/styles.css", out_site_dir / "styles.css")
    (out_site_dir / "fonts").mkdir()
    for name in (*WEB_MODULES, *WEB_FONTS):
        shutil.copy2(root / "web" / name, out_site_dir / name)

    # 4. Write transparency docs (README.es.md, README.en.md, CHANGES.md)
    _write_transparency_docs(out_site_dir, data_manifest, wc_summary, all_so_summary, tp_summary)

    # 5. Write top-level release checksums manifest
    file_hashes = {}
    for p in sorted(out_site_dir.rglob("*")):
        if p.is_file() and p.name != "release_checksums.json":
            rel = p.relative_to(out_site_dir).as_posix()
            file_hashes[rel] = {"sha256": digest(p), "bytes": p.stat().st_size}
    release_meta = {
        "version": EXPORT_VERSION,
        "mode": "public-release",
        "budget_eur": 0,
        "league_records": data_manifest["records_exported"],
        "excluded_by_rights": data_manifest["records_excluded_by_rights"],
        "wc2018_shootout_kicks": wc_summary["total_kicks"],
        "all_shootouts_count": all_so_summary["shootouts_count"],
        "all_shootout_kicks": all_so_summary["total_kicks"],
        "tournament_penalty_kicks": tp_summary["total_kicks"],
        "policy_sha256": policy_hash,
        "dependencies": {"league": LEAGUE, "wc2018": EVENTS, "curated": [CURATED], "historical": [CURATED_HISTORY]},
        "files_count": len(file_hashes),
        "files": file_hashes,
    }
    (out_site_dir / "release_checksums.json").write_text(
        json.dumps(release_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    gate = run_p0_gate(out_site_dir, registry_path=reg_path)
    if not gate["passed"]:
        raise ValueError(f"Publicación rechazada: {gate}")
    # 6. Create deterministic ZIP archive
    out_zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(out_site_dir.rglob("*")):
            if p.is_file():
                zi = zipfile.ZipInfo(p.relative_to(out_site_dir).as_posix(), date_time=(2026, 12, 16, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(zi, p.read_bytes())


    return {
        "site_dir": str(out_site_dir),
        "zip_path": str(out_zip_path),
        "zip_bytes": out_zip_path.stat().st_size,
        "zip_sha256": digest(out_zip_path),
        "league_records": data_manifest["records_exported"],
        "excluded_by_rights": data_manifest["records_excluded_by_rights"],
        "wc2018_shootout_kicks": wc_summary["total_kicks"],
        "all_shootouts_count": all_so_summary["shootouts_count"],
        "all_shootout_kicks": all_so_summary["total_kicks"],
        "tournament_penalty_kicks": tp_summary["total_kicks"],
        "p0_gate": gate,
    }


def run_p0_gate(site_dir: Path, sentinel: str | None = None, min_league_records: int | None = None, registry_path: Path | None = None) -> dict:
    """Execute P0 publication acceptance gate (OP-05.04 / P06)."""
    checks = []
    required_files = sorted(SITE_FILES | {"release_checksums.json"} | {f"data/{name}" for name in DATA_FILES})
    missing = [f for f in required_files if not (site_dir / f).exists()]
    checks.append({"check": "required_files", "ok": not missing, "detail": missing})

    if missing:
        return {"passed": False, "checks": checks}

    rel_meta = json.loads((site_dir / "release_checksums.json").read_text(encoding="utf-8"))
    data_manifest = json.loads((site_dir / "data/manifest.json").read_text(encoding="utf-8"))

    if min_league_records is None:
        policy = artifact_map(load_registry(registry_path or ROOT / "config/rights/sources_rights.json"))
        min_league_records = LEAGUE_ROWS if nothing_withdrawn(policy) else SCHOCH_ROWS

    # Budget == 0
    checks.append({"check": "zero_budget", "ok": rel_meta.get("budget_eur") == 0 and data_manifest.get("budget_eur") == 0})
    # Mode is strictly public-release
    checks.append({"check": "public_mode", "ok": data_manifest.get("mode") == "public-release"})
    # Minimum declared coverage
    checks.append({
        "check": "min_league_records",
        "ok": data_manifest.get("records_exported", 0) >= min_league_records,
        "detail": f"{data_manifest.get('records_exported')} >= {min_league_records}",
    })
    reg_path = registry_path or ROOT / "config/rights/sources_rights.json"
    require_release_policy(load_registry(reg_path))
    checks.append({"check": "current_policy", "ok": rel_meta.get("policy_sha256") == digest(reg_path)
                   and data_manifest.get("public_field_sources") == FIELD_SOURCES})
    actual = {p.relative_to(site_dir).as_posix(): p for p in site_dir.rglob("*") if p.is_file()}
    actual.pop("release_checksums.json")
    files = rel_meta["files"]
    valid = actual.keys() == files.keys() and all(
        not p.is_symlink() and digest(p) == files[k]["sha256"] and p.stat().st_size == files[k]["bytes"]
        for k, p in actual.items())
    checks.append({"check": "all_sha256_valid", "ok": valid})
    if not valid:
        return {"passed": False, "checks": checks}
    problems = check_collections(site_dir, data_manifest, rel_meta, reg_path)
    checks.append({"check": "release_contract", "ok": not problems, "detail": problems})
    # Web shell points to "./data", never "./data/demo"
    index_txt = (site_dir / "index.html").read_text(encoding="utf-8")
    checks.append({"check": "no_demo_data_pointer", "ok": 'OPEN_PENALTY_DATA_ROOT = "./data"' in index_txt})
    # Optional sentinel leak check
    if sentinel:
        leaked = [
            p.relative_to(site_dir).as_posix()
            for p in site_dir.rglob("*")
            if p.is_file() and sentinel in p.read_text(encoding="utf-8", errors="replace")
        ]
        checks.append({"check": "no_restricted_sentinel_leak", "ok": not leaked, "detail": leaked})

    return {"passed": all(c["ok"] for c in checks), "checks": checks}


LEAGUE_COUNTS = {"LaLiga": 2838, "Premier League": 2251, "Serie A": 2815, "Ligue 1": 2284, "Bundesliga": 1853}
WYSCOUT_ROWS = 541
SITE_FILES = {"index.html", "styles.css", *WEB_MODULES, *WEB_FONTS, "README.es.md", "README.en.md", "CHANGES.md"}
DATA_FILES = {"manifest.json", "people_index.json", "coverage.csv", "coverage.json", "attempts.csv",
              "CREDITS_AND_LICENSES.md", "data_dictionary.csv",
              "shootouts_wc2018.json", "shootouts_all.json", "shootouts_wc2018.csv", "shootouts_all.csv",
              "tournament_penalties.json", "tournament_penalties.csv", PUBLIC_JSON}


# What each of these adds can be withdrawn by itself (pipeline/public.py); the counts of the contract include them all.
OPTIONAL_SOURCES = (*ZONE_SOURCES, *KEEPER_SOURCES, COMMENTARY_PENALTIES, FOOTY_PENALTIES, MATCHES, INCIDENTS, PENALTIES)


def nothing_withdrawn(mapping) -> bool:
    return all(allowed(mapping, [s]) for s in OPTIONAL_SOURCES)


def check_collections(site_dir, manifest, meta, registry_path=None) -> list[str]:
    """What is wrong with the release contract, in plain words. An empty list means it holds."""
    data = site_dir / "data"
    problems = []

    def expect(what, got, want):
        if got != want:
            problems.append(f"{what}: {got}, se esperaba {want}")

    registry = load_registry(registry_path or ROOT / "config/rights/sources_rights.json")
    whole = nothing_withdrawn(artifact_map(registry))

    def expect_total(what, got, want):
        """The exact count, or no more than it while a source is withdrawn."""
        if got != want and (whole or not 0 < got < want):
            problems.append(f"{what}: {got}, se esperaba {want if whole else f'entre 1 y {want}'}")

    def reject(what, bad):
        bad = sorted(map(str, bad))
        if bad:
            problems.append(f"{what}: {len(bad)}, p. ej. {', '.join(bad[:3])}")

    def records(name):
        with (data / name).open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    # League rows
    attempts = records("attempts.csv")
    keys = {r["event_key"] for r in attempts}
    expect_total("filas en attempts.csv", len(attempts), LEAGUE_ROWS)
    expect("claves distintas en attempts.csv", len(keys), len(attempts))
    expect("records_exported", manifest["records_exported"], len(attempts))
    expect("league_records", meta["league_records"], len(attempts))
    expect("filas excluidas por derechos", manifest["records_excluded_by_rights"], LEAGUE_ROWS - len(attempts))
    by_league = Counter(r["competition"] for r in attempts)
    expect("ligas", sorted(by_league), sorted(LEAGUE_COUNTS))
    for league, want in LEAGUE_COUNTS.items():
        expect_total(f"filas de {league}", by_league[league], want)
    expect_total("goles observados", sum(r["outcome"] == "goal" for r in attempts), 1101)
    expect_total("filas con portero", sum(bool(r["keeper"]) for r in attempts), 12021)
    expect("filas de Wyscout", sum(k.startswith("wy:") for k in keys), WYSCOUT_ROWS)
    reject("filas de 2017/18 que no son de Wyscout, o al revés",
           [r["event_key"] for r in attempts if r["event_key"].startswith("wy:") != (r["season"] == "2017/18")])
    comparison = {(a["competition"], a["season"]) for a in manifest["historical_aggregates"]}
    reject("temporadas sin agregado", {(comp, f"{year}/{(year + 1) % 100:02d}")
                                       for comp in ("LaLiga", "Premier League") for year in range(2017, 2026 if allowed(artifact_map(registry), [MATCHES]) else 2025)} - comparison)

    # Files and headline counts
    expected_files = SITE_FILES | {f"data/{name}" for name in DATA_FILES} | {
        "data/" + entry["path"] for entry in manifest["editions"].values()}
    pictures = json.loads((data / PUBLIC_JSON).read_text(encoding="utf-8"))
    expected_files |= {f"data/photos/{p['file']}" for p in pictures.values()}
    reject("ficheros que faltan", expected_files - meta["files"].keys())
    reject("ficheros que sobran", meta["files"].keys() - expected_files)
    expect_total("ediciones", len(manifest["editions"]), 118)
    expect("modo", meta["mode"], "public-release")
    added, added_goals = map(sum, zip(*STATSBOMB_TOTALS.values())) if allowed(artifact_map(registry), [STATSBOMB_CSV]) else (0, 0)
    for name, want in (("all_shootout_kicks", 1054), ("all_shootouts_count", 108), ("wc2018_shootout_kicks", 39),
                       ("tournament_penalty_kicks", 41 + added)):
        expect(name, meta.get(name), want)
    reject("huellas distintas entre el manifiesto y el sitio",
           [name for name, info in manifest["files"].items() if meta["files"].get("data/" + name) != info])

    # Season files hold the same rows, with evidence
    if pictures and not photos_allowed(registry):
        problems.append(f"fotos publicadas sin permiso en el registro de derechos: {len(pictures)}")
    reject("fotos sin autor", [pid for pid, p in pictures.items() if not p["author"].strip()])
    reject("fotos sin licencia libre", [pid for pid, p in pictures.items() if not FREE_LICENSE.fullmatch(p["license"])])
    reject("fotos sin enlace al original",
           [pid for pid, p in pictures.items() if not p["source_url"].startswith("https://commons.wikimedia.org/wiki/File:")])
    index = {p["person_id"] for p in json.loads((data / "people_index.json").read_text(encoding="utf-8"))}
    reject("fotos de personas sin ficha", pictures.keys() - index)
    expect("fotos declaradas", manifest["photos"]["people_with_photo"], len(pictures))
    bases = {a for s in registry["sources"] if s["id"] in BASES for a in s["artefactos"]}
    partitions = []
    for entry in manifest["editions"].values():
        path = data / entry["path"]
        if not path.is_file() or digest(path) != entry["sha256"]:
            problems.append(f"huella incorrecta o fichero ausente: {entry['path']}")
            continue
        partitions.extend(json.loads(path.read_text(encoding="utf-8")))
    expect("filas en las ediciones", len(partitions), len(attempts))
    columns = FIELD_SOURCES.keys() | {"evidence"}
    reject("filas con otras columnas", [r.get("event_key") for r in partitions if r.keys() != columns])
    reject("claves distintas entre el CSV y las ediciones", {r["event_key"] for r in partitions} ^ keys)
    reject("filas históricas sin evidencia de su base",
           [r["event_key"] for r in partitions
            if not r["event_key"].startswith("wy:") and not {e["source_id"] for e in r["evidence"]} & bases])

    # Where the shots went: exactly what the allowed zone sources say, and nothing from the others
    zone_files = {s for s in ZONE_SOURCES if allowed(artifact_map(registry), [s])}
    described = load_zones(ROOT)

    def zone_of(key):
        found = resolve({s: z for s, z in described.get(key, {}).items() if s in zone_files}) or {}
        return [found.get(f) for f in ZONE_FIELDS]

    reject("tiros cuya zona no es la de sus fuentes",
           [r["event_key"] for r in partitions if not r["event_key"].startswith("wy:")
            and [r["provider_side"], r["height"], r["foot"], r["target"]] != zone_of(r["event_key"])])
    reject("estiradas que no son las de sus fuentes",
           [r["event_key"] for r in partitions if r["keeper_direction"] !=
            dive({s: z for s, z in described.get(r["event_key"], {}).items() if s in zone_files})])
    reject("fallos cuyo desenlace no es el de la fuente que citan",
           [r["event_key"] for r in partitions if r["outcome_method"] in ("match_commentary", "shot_coordinates") and r["outcome"] !=
            miss_outcome({s: z for s, z in described.get(r["event_key"], {}).items() if s in zone_files})])
    reject("tiros que citan una fuente de zonas sin permiso",
           [r["event_key"] for r in partitions
            if {e["source_id"] for e in r["evidence"]} & (ZONE_SOURCES.keys() - zone_files)])

    # Goalkeepers of the line-ups: what the allowed ones say, and blank where they disagree
    lineup_files = {s for s in KEEPER_SOURCES if allowed(artifact_map(registry), [s])}
    lineups = load_match_keepers(ROOT)

    def lineup_keeper(key, sources):
        return keeper_allowed(lineups.get(key, {}), sources)

    reject("porteros que no son los de sus alineaciones",
           [r["event_key"] for r in partitions if r["keeper_method"] in METHODS.values()
            and (r["keeper_person_id"], r["keeper_method"]) != lineup_keeper(r["event_key"], lineup_files)])
    reject("tiros sin el portero que dan las alineaciones",
           [r["event_key"] for r in partitions if not r["keeper_person_id"]
            and lineup_keeper(r["event_key"], set(KEEPER_SOURCES)) and lineup_keeper(r["event_key"], lineup_files)])
    reject("tiros que citan una alineación sin permiso",
           [r["event_key"] for r in partitions
            if {e["source_id"] for e in r["evidence"]} & (set(KEEPER_SOURCES) - lineup_files)])

    # Shoot-outs
    for name, count, groups, goals in (("shootouts_wc2018", 39, 4, 26), ("shootouts_all", 1054, 108, 770)):
        kicks = records(name + ".csv")
        obj = json.loads((data / (name + ".json")).read_text(encoding="utf-8"))
        expect(f"{name}: tiros", len(kicks), count)
        expect(f"{name}: claves distintas", len({r["event_key"] for r in kicks}), count)
        expect(f"{name}: tandas", len(obj["shootouts"]), groups)
        expect(f"{name}: goles", sum(r["outcome"] == "goal" for r in kicks), goals)
        permitted = set(ALL_SHOOTOUT_CSV_COLS) | {
            "wyscout_event_id", "match_id", "home", "away", "event_sec", "taker_id", "keeper_id",
            "keeper_direction", "source_license",
        }
        indexed = {k["event_key"]: k for k in obj["kicks"]}
        expect(f"{name}: tiros en JSON", (len(obj["kicks"]), len(indexed)), (count, count))
        reject(f"{name}: tiros con campos no permitidos", [k["event_key"] for k in obj["kicks"] if k.keys() - permitted])
        reject(f"{name}: tiros que no coinciden con su tanda",
               [k["event_key"] for s in obj["shootouts"] for k in s["kicks"]
                if indexed.get(k["event_key"]) != k or k["shootout_id"] != s["shootout_id"]])
        flat = {(k["shootout_id"], k["event_key"], int(k["global_turn"])) for k in kicks}
        nested = {(s["shootout_id"], k["event_key"], i)
                  for s in obj["shootouts"] for i, k in enumerate(s["kicks"], 1)}
        reject(f"{name}: orden distinto entre CSV y JSON", flat ^ nested)
        expect(f"{name}: tandas en CSV", len({sid for sid, _, _ in flat if sid}), groups)

    # Where the kicks of the shoot-outs went: what its source says, or nothing without its permission
    with (ROOT / SHOOTOUT_ZONES).open(encoding="utf-8", newline="") as f:
        told = {z["event_key"]: z for z in csv.DictReader(f)} if allowed(artifact_map(registry), [SHOOTOUT_ZONES]) else {}
    reject("tiros de tanda cuya zona no es la de su fuente",
           [k["event_key"] for k in records("shootouts_all.csv") if not k["event_key"].startswith("wy:")
            and any(k[ZONE_COLUMNS.get(f, f)] != told.get(k["event_key"], {}).get(f, "") for f in (*ZONE_FIELDS, "evidence_url"))])

    # In-match tournament penalties
    in_match = records("tournament_penalties.csv")
    obj = json.loads((data / "tournament_penalties.json").read_text(encoding="utf-8"))
    in_match_keys = {r["event_key"] for r in in_match}
    permitted = set(TOURNAMENT_PENALTY_COLS) | {"collection", "event_sec"}
    expect("penaltis de torneos", (len(in_match), len(in_match_keys), len(obj["kicks"])), (41 + added,) * 3)
    expect("goles de torneos", sum(r["outcome"] == "goal" for r in in_match), 30 + added_goals)
    reject("penaltis de torneos distintos entre CSV y JSON", in_match_keys ^ {k["event_key"] for k in obj["kicks"]})
    reject("penaltis de torneos con campos, periodo o licencia no permitidos",
           [k["event_key"] for k in obj["kicks"]
            if k.keys() - permitted or k["period"] == "P" or k["source_license"] != ("CC-BY-4.0" if k["event_key"].startswith("wy:") else STATSBOMB_LICENSE)])
    reject("penaltis que están a la vez en torneos y en tandas",
           in_match_keys & {r["event_key"] for r in records("shootouts_all.csv")})
    return problems


def _promote(candidate, destination, archive=None, zip_path=None):
    """Stage siblings on the destination filesystem. Roll back ordinary rename failures."""
    if destination.is_symlink() or (destination.exists() and any(destination.iterdir())
                                    and not (destination / "release_checksums.json").is_file()
                                    and not (destination / "manifest.json").is_file()):
        raise ValueError(f"El destino contiene archivos ajenos a la distribución: {destination}")
    previous = candidate.parent / "previous"
    if destination.exists():
        destination.rename(previous)
    try:
        candidate.rename(destination)
        if archive is not None:
            archive.replace(zip_path)
    except BaseException:
        if destination.exists():
            destination.rename(candidate)
        if previous.exists():
            previous.rename(destination)
        raise


def build_public_release(db_path=DEFAULT_DB, raw_dir=DEFAULT_RAW,
                         out_site_dir=ROOT / "dist/public-site-v1",
                         out_zip_path=ROOT / "dist/open-penalty-public-v1.zip",
                         root=ROOT, registry_path=None):
    out_site_dir.parent.mkdir(parents=True, exist_ok=True)
    out_zip_path.parent.mkdir(parents=True, exist_ok=True)
    if out_zip_path.resolve().is_relative_to(out_site_dir.resolve()):
        raise ValueError("El ZIP debe quedar fuera del sitio")
    with tempfile.TemporaryDirectory(dir=out_site_dir.parent) as tmp, tempfile.TemporaryDirectory(dir=out_zip_path.parent) as ztmp:
        site, archive = Path(tmp) / "candidate", Path(ztmp) / "candidate.zip"
        result = _build_candidate(db_path, raw_dir, site, archive, root, registry_path)
        with zipfile.ZipFile(archive) as zf:
            if zf.testzip() is not None:
                raise ValueError("ZIP dañado")
        _promote(site, out_site_dir, archive, out_zip_path)
        return dict(result, site_dir=str(out_site_dir), zip_path=str(out_zip_path))


def restore_release(archive, destination, expected_sha256, registry_path=None, zip_path=None):
    """Require a previously trusted digest AND the current source policy."""
    if digest(archive) != expected_sha256:
        raise ValueError("Hash de restauración incorrecto")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp, zipfile.ZipFile(archive) as zf:
        candidate = Path(tmp) / "site"
        candidate.mkdir()
        for name in zf.namelist():
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError(name)
            zf.extract(name, candidate)
        if not run_p0_gate(candidate, registry_path=registry_path)["passed"]:
            raise PermissionError("Restauración bloqueada por la política actual")
        if zip_path is None:
            _promote(candidate, destination)
        else:
            local_zip = Path(tmp) / "restored.zip"
            shutil.copyfile(archive, local_zip)
            _promote(candidate, destination, local_zip, zip_path)


def quarantine_release(site, archive, quarantine_root):
    """Move local deployables out of circulation. Keep a recoverable, hashed copy."""
    if not (site / "release_checksums.json").is_file() or not archive.is_file():
        raise FileNotFoundError("Se necesita una distribución local y su ZIP")
    quarantine_root.mkdir(parents=True, exist_ok=True)
    target = Path(tempfile.mkdtemp(prefix=digest(archive) + "-", dir=quarantine_root))
    site.rename(target / "site")
    try:
        archive.rename(target / "release.zip")
    except BaseException:
        (target / "site").rename(site)
        raise
    return target


def simulate_source_revocation(db_path=DEFAULT_DB, raw_dir=DEFAULT_RAW,
                               revoked_source_id="pappalardo_massucco_events_v1", root=ROOT, release=None):
    """release=(zip, sha256) rehearses with a release already built instead of building the same one again."""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        site, archive = t / "site", t / "release.zip"
        if release:
            trusted = release[1]
            restore_release(release[0], site, trusted, zip_path=archive)
        else:
            trusted = build_public_release(db_path, raw_dir, site, archive, root)["zip_sha256"]
        reg = load_registry(root / "config/rights/sources_rights.json")
        source = next(s for s in reg["sources"] if s["id"] == revoked_source_id)
        source["operaciones"].update(mostrar_filas="denegada", reexportar="denegada", mostrar_agregados="denegada")
        policy = t / "revoked.json"
        policy.write_text(json.dumps(reg))
        # Isolate withdrawn files before attempting either publication or rollback.
        quarantined = quarantine_release(site, archive, t / "quarantined")
        archive = quarantined / "release.zip"
        try:
            build_public_release(db_path, raw_dir, site, t / "blocked.zip", root, policy)
        except PermissionError:
            pass
        else:
            raise AssertionError("Publicación permitida tras retirada")
        try:
            restore_release(archive, site, trusted, policy)
        except PermissionError:
            pass
        else:
            raise AssertionError("Se restauró una versión retirada")
        return {"revoked_source_id": revoked_source_id, "dependent_records_removed": not site.exists(),
                "revoked_version_restore_blocked": not site.exists() and not (t / "blocked.zip").exists()}


def main():
    parser = argparse.ArgumentParser(description="Construir distribución pública autorizada ZIP y validar puerta P0")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--drill-revocation", action="store_true", help="Ensayar retirada antes de promover")
    action.add_argument("--quarantine", action="store_true", help="Retirar el sitio y ZIP locales")
    action.add_argument("--restore", type=Path, help="Restaurar sitio desde un ZIP de confianza")
    parser.add_argument("--sha256", help="Hash de confianza, necesario para restaurar")
    args = parser.parse_args()
    site, archive = ROOT / "dist/public-site-v1", ROOT / "dist/open-penalty-public-v1.zip"
    if args.quarantine:
        target = quarantine_release(site, archive, ROOT / "data/backups/withdrawn")
        data_only = ROOT / "dist/public-v1"
        if (data_only / "manifest.json").is_file():
            data_only.rename(target / "public-v1")
        print(target)
        return
    if args.restore:
        if not args.sha256:
            parser.error("--restore requiere --sha256")
        restore_release(args.restore, site, args.sha256, zip_path=archive)
        print(site)
        return
    if args.drill_revocation:
        # Build once, aside: rehearse the withdrawal with that release and promote the same bytes only if it passes.
        site.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=site.parent) as tmp:
            staged = Path(tmp) / "release.zip"
            out = build_public_release(out_site_dir=Path(tmp) / "site", out_zip_path=staged)
            drill = simulate_source_revocation(release=(staged, out["zip_sha256"]))
            restore_release(staged, site, out["zip_sha256"], zip_path=archive)
        out.update(site_dir=str(site), zip_path=str(archive), revocation_drill=drill)
    else:
        out = build_public_release()
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
