"""Public contract of attempts.csv: column order, meaning and the exact values each closed column may hold.

tests/test_canonical_metrics_e2_e5.py checks it against the exported rows, so a new value or an
unexpected blank in the data fails until it is described here.
"""

ALWAYS = "no nulo"

# (column, type, description, nullability, {value: meaning} for closed columns)
COLUMNS = [
    ("execution_id", "string", "ID persistente del tiro (independiente del orden del proveedor).", ALWAYS, None),
    ("event_key", "string", "Clave del evento en la fuente: wy:<id de evento> (Wyscout 2017/18) o <liga>:<temporada>:<partido>:<incidencia> (football-data de Schoch), con liga es, en, de, it o fr.", ALWAYS, None),
    ("competition", "enum", "Nombre de la competición.", ALWAYS,
     {"LaLiga": "España", "Premier League": "Inglaterra", "Bundesliga": "Alemania", "Serie A": "Italia", "Ligue 1": "Francia"}),
    ("season", "string", "Temporada deportiva (p. ej. 2017/18).", ALWAYS, None),
    ("local_date", "date", "Fecha local del partido en formato ISO AAAA-MM-DD.", ALWAYS, None),
    ("home", "string", "Equipo local. Cada club tiene un solo nombre en todas las temporadas.", ALWAYS, None),
    ("away", "string", "Equipo visitante. Cada club tiene un solo nombre en todas las temporadas.", ALWAYS, None),
    ("home_goals", "integer", "Goles del equipo local al final del partido.", ALWAYS, None),
    ("away_goals", "integer", "Goles del equipo visitante al final del partido.", ALWAYS, None),
    ("team", "string", "Equipo que lanza el penalti (home o away).", ALWAYS, None),
    ("defending_team", "string", "Equipo que defiende el penalti (el otro de los dos).", ALWAYS, None),
    ("context", "enum", "Contexto del tiro. Las tandas se publican aparte, en shootouts_all.csv.", ALWAYS,
     {"open_play": "penalti durante el partido"}),
    ("period", "enum", "Parte del partido.", ALWAYS, {"1H": "primera parte", "2H": "segunda parte"}),
    ("clock", "string", "Minuto tal como lo da la fuente, con el tiempo añadido (p. ej. 45+6').", ALWAYS, None),
    ("base_minute", "integer", "Minuto sin el tiempo añadido.", ALWAYS, None),
    ("added_minute", "integer", "Minutos de tiempo añadido (0 si no hay).", ALWAYS, None),
    ("ordinal", "integer", "Número de ejecución del mismo penalti señalado (1 salvo repetición).", ALWAYS, None),
    ("taker_person_id", "string", "ID de la ficha del lanzador: OP… (LaLiga), wy:player:… (Wyscout), en:bdf:… (Premier 2018-25) o sc:… (Schoch). Los ID retirados al unir fichas siguen en former_ids de people_index.json.", "vacío si no se sabe quién de dos homónimos es o si está en disputa", None),
    ("taker", "string", "Nombre del lanzador, el mismo que en su ficha.", ALWAYS, None),
    ("keeper_person_id", "string", "ID de la ficha del portero que estaba bajo palos en el momento del tiro.", "vacío si desconocido", None),
    ("keeper", "string", "Nombre del portero, el mismo que en su ficha.", "vacío si desconocido", None),
    ("keeper_role", "enum", "Papel de quien estaba bajo palos.", ALWAYS,
     {"gk": "portero", "emergency_gk": "jugador de campo en portería", "unknown": "desconocido"}),
    ("keeper_method", "enum", "Cómo se identificó al portero.", ALWAYS,
     {"lineup+event": "alineación y evento del portero", "lineup": "alineación y cambios",
      "emergency+event": "jugador de campo, por el evento",
      "documented_starter+schoch_subs": "titular documentado y sin cambio de portero antes del tiro",
      "documented_sub+schoch_subs": "suplente documentado que ya había entrado",
      "lineup+schoch_subs": "titular según la alineación publicada y sin cambio de portero antes del tiro",
      "lineup_sub+schoch_subs": "suplente de la alineación publicada que ya había entrado", "unknown": "sin identificar"}),
    ("keeper_status", "enum", "Solidez de esa identificación.", ALWAYS,
     {"corroborated_event": "confirmada por un evento del tiro", "emergency_event": "confirmada por un evento, jugador de campo",
      "inferred_intervals": "deducida de quién estaba en el campo", "insufficient_source": "sin fuente"}),
    ("foot", "enum", "Pie con el que se lanza.", "vacío si ninguna fuente lo describe", {"left": "izquierdo", "right": "derecho"}),
    ("provider_side", "enum", "Lado de la portería al que va el balón, visto por el lanzador. Wyscout en 2017/18; en las demás temporadas, la narración del partido o la anotación en vídeo que cita la evidencia.", "vacío si ninguna fuente lo describe o si dos fuentes se contradicen",
     {"left": "izquierda", "center": "centro", "right": "derecha"}),
    ("height", "enum", "Altura del balón. La narración solo distingue abajo y arriba: «media» existe únicamente en 2017/18.", "vacío si ninguna fuente lo describe; la narración no la da en los tiros al centro raso o a media altura", {"low": "baja", "center": "media", "high": "alta"}),
    ("target", "enum", "Destino del balón.", "vacío si ninguna fuente lo describe",
     {"goal": "entre los tres palos", "post": "al palo", "out": "fuera"}),
    ("keeper_direction", "enum", "Lado al que va el portero, visto por el lanzador, como provider_side. Anotado viendo el vídeo; nunca se deduce de la zona del balón.", "vacío si ninguna fuente lo describe: solo consta en Premier League 2023/24 y Serie A 2020/21 y 2022/23",
     {"left": "izquierda", "center": "centro", "right": "derecha"}),
    ("execution_type", "enum", "Tipo de ejecución.", ALWAYS,
     {"direct_shot": "tiro directo", "indirect_pass": "pase a un compañero (no cuenta en la conversión)"}),
    ("is_valid", "boolean", "1 si cuenta como tiro directo válido; 0 si queda fuera del cómputo.", ALWAYS, {"1": "cuenta", "0": "no cuenta"}),
    ("exclusion_reason", "enum", "Motivo por el que is_valid es 0.", "vacío si is_valid es 1",
     {"indirect_pass_executed": "pase indirecto", "annulled_retake": "tiro anulado y repetido"}),
    ("outcome", "enum", "Resultado del tiro.", ALWAYS,
     {"goal": "gol observado o documentado", "goal_inferred": "gol deducido del marcador o de la lista de goles",
      "save_confirmed": "parada, documentada o según la narración (ver outcome_method)", "save_inferred": "parada deducida del evento del portero",
      "woodwork": "al palo o al larguero", "off_target": "fuera", "not_scored": "fallado, documentado sin más detalle",
      "not_scored_inferred": "fallado, deducido del marcador: no se sabe si fue parada, palo o fuera",
      "pass": "pase indirecto", "annulled_retake": "anulado y repetido", "unknown": "sin evidencia suficiente"}),
    ("outcome_method", "enum", "Cómo se sabe el resultado.", ALWAYS,
     {"paired": "evento de Wyscout", "score_event": "el marcador cambia con el penalti",
      "score_balance": "el marcador final no lo incluye", "goals_csv": "está en la lista de goles de la fuente",
      "documented_outcome": "documentado con referencia", "match_commentary": "lo dice la narración del partido",
      "commentary_only": "el penalti entero consta solo en la narración del partido",
      "event_list_only": "el penalti entero consta solo en la lista de incidencias del partido de 11footy", "pass": "pase indirecto", "unknown": "sin evidencia suficiente"}),
    # Appended after the first public version; new columns always go at the end so earlier positions stay valid.
    ("fixture_id", "string", "ID persistente del partido; agrupa los penaltis de un mismo encuentro.", ALWAYS, None),
    ("taker_identity_basis", "enum", "Cómo se atribuyó el tiro a la ficha del lanzador. Salvo wyscout, la fuente no da un identificador de jugador y la identidad se deduce del nombre.", ALWAYS,
     {"wyscout": "identificador de jugador de Wyscout",
      "goal_log": "LaLiga: nombre, club y temporada, con una fila compatible en la lista de goles",
      "club_season": "LaLiga: nombre, club y temporada", "confirmation": "LaLiga: confirmado con una ficha o crónica enlazada",
      "correction": "corregido con una fuente enlazada", "disputed": "LaLiga: en disputa, sin ficha",
      "bdfutbol_squad": "Premier 2018-25: plantilla de BDFutbol",
      "goals_csv_fullname": "nombre completo en la lista de goles, en la fila de ese mismo gol",
      "goals_csv_club_season": "único goleador de ese club y temporada con ese apellido e inicial",
      "schoch_fullname": "la fuente ya da el nombre completo",
      "schoch_name_league": "mismo nombre abreviado que otro tiro identificado en la misma liga",
      "schoch_name_only": "solo el nombre abreviado", "ambiguous_name": "homónimos sin distinguir, sin ficha",
      "commentary_club_season": "solo consta en la narración: único lanzador de ese club, en esa temporada o las contiguas, con ese nombre",
      "commentary_full_name": "solo consta en la narración: única ficha con ese nombre completo",
      "commentary_confirmed": "solo consta en la narración: ficha elegida a mano, con el motivo anotado",
      "commentary_new_record": "solo consta en la narración: ficha nueva con ese nombre",
      "11footy_same_id": "solo consta en 11footy: la ficha que lanzó los demás penaltis de ese identificador de 11footy",
      "11footy_club_season": "solo consta en 11footy: único lanzador de ese club, en esa temporada o las contiguas, con ese nombre",
      "11footy_full_name": "solo consta en 11footy: única ficha con ese nombre completo",
      "11footy_confirmed": "solo consta en 11footy: ficha elegida a mano, con el motivo anotado",
      "11footy_new_record": "solo consta en 11footy: ficha nueva con ese nombre"}),
    ("misses_underrecorded", "boolean", "1 si en esa liga y temporada la fuente apenas anota los penaltis fallados: el tiro es real, pero la conversión de la temporada sale inflada.", ALWAYS,
     {"1": "temporada sin fallos fiables", "0": "temporada fiable"}),
]

PUBLIC_ATTEMPT_COLUMNS = [name for name, *_ in COLUMNS]
HEADER = ["column", "type", "description", "nullability", "values"]


def dictionary_rows() -> list[list[str]]:
    return [[name, kind, text, nulls, " | ".join(f"{v}: {meaning}" for v, meaning in (values or {}).items())]
            for name, kind, text, nulls, values in COLUMNS]
