# Historial de cambios · Open Penalty

## 2026.12.26-v11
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
- 2660 fichas de jugador llevan una foto con licencia libre de Wikimedia Commons, con autor, licencia, año y enlace al original (`data/people_photos.json` y `data/photos/`). El resto muestra una silueta.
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
- Proyección pública filtrada estrictamente por `config/rights/sources_rights.json`: 12041 lanzamientos de liga (CC BY 4.0 y ODC-By 1.0) + 1054 tiros en 108 tandas internacionales (Mundiales masculinos y femeninos, Eurocopas y Copas América, 1976–2026) + 156 penaltis en juego de la Euro 2016 y el Mundial 2018.
- Aplicación web estática accesible con buscador, explorador, rankings y comparativa LaLiga vs Premier, portería interactiva, fichas, cara a cara, tandas paso a paso, propuestas vía GitHub Issues y descargas CSV seguras contra inyección de fórmulas.
