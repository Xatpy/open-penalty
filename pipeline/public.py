"""Public data contract. Never copy a mixed historical row to the public site."""
from .recent import INCIDENTS, MATCHES, PENALTIES, SOURCE_ID
from .rights import EVENTS, LEAGUE, SPORT, allowed
from .match_keepers import KEEPER_SOURCES, METHODS, keeper_allowed
from .zones import ZONE_FIELDS, ZONE_SOURCES, dive, miss_ending, resolve

SCHOCH_ID = "schoch_football_data_6ba5e7e"
BASES = (SCHOCH_ID, SOURCE_ID)  # who can give the match of a row

# Conservative union for computed fields. All declared dependencies must pass.
FIELDS = {
    "e.zip": "event_key period clock base_minute added_minute ordinal context execution_type is_valid exclusion_reason keeper_direction",
    "matches.zip": "competition season local_date home_goals away_goals",
    "matches.zip config/history/spain.json": "home away",
    "e.zip matches.zip config/history/spain.json": "team defending_team",
    "e.zip tags2name.csv": "provider_side height target",
    "e.zip config/pilot_adjudications": "foot",
    "e.zip config/identity_links": "execution_id",
    "matches.zip config/identity_links": "fixture_id",
    " ".join(LEAGUE): "taker_person_id taker keeper_person_id keeper keeper_role keeper_method keeper_status outcome outcome_method taker_identity_basis misses_underrecorded",
}
FIELD_SOURCES = {field: deps.split() for deps, fields in FIELDS.items() for field in fields.split()}


# Where the name of a record comes from, by the first letters of its id.
RECORD_NAME_SOURCES = {"OP": "config/history/takers.csv", "wy": "config/history/person_names.csv",
                       "en": "config/history/england_people.csv", "sc": "config/history/league_takers.csv"}


# Penalties that the base does not log, and the method of the outcome of each file.
COMMENTARY_PENALTIES = "config/history/commentary_penalties.csv"
FOOTY_PENALTIES = "config/history/penalties_11footy.csv"
ADDED_METHODS = ("commentary_only", "event_list_only")


def history_sources(mapping):
    """Artifacts of the Schoch base, which the record names lean on."""
    return [art for art, entry in mapping.items() if entry["id"] == SCHOCH_ID]


def public_attempts(db, observations, mapping, columns):
    if set(columns) != FIELD_SOURCES.keys():
        raise ValueError("Columna pública sin contrato de procedencia")
    if not all(allowed(mapping, deps) for deps in FIELD_SOURCES.values()):
        return []
    rows = []
    # Clocks come from the pilot, never from incident timestamps or editorial notes. Clubs carry the
    # archive's own name, the same in every season. People carry the name of their record when the
    # sources behind it may be published, and the Wyscout short name otherwise.
    record_names = allowed(mapping, [*RECORD_NAME_SOURCES.values(), *history_sources(mapping)])
    query = """
        SELECT p.id, p.competition, p.season, p.local_date, v.home, v.away, v.team, v.defending_team,
               p.period, p.minute, p.taker, p.keeper, p.keeper_method, p.foot,
               p.provider_side, p.height, p.target, p.outcome, m.home_goals, m.away_goals,
               v.execution_id, v.fixture_id, v.event_key, v.taker_person_id, v.keeper_person_id,
               t.display_name AS taker_record, k.display_name AS keeper_record,
               a.attempt_id AS correction
        FROM penalties p JOIN matches m ON m.id=p.match_id
        JOIN v2_attempts_view v ON v.event_key='wy:' || p.id
        LEFT JOIN adjudications a ON a.attempt_id=p.id
        JOIN v2_people t ON t.person_id=v.taker_person_id AND t.wyscout_id=p.taker_id
        JOIN v2_people k ON k.person_id=v.keeper_person_id AND k.wyscout_id=p.keeper_id
        ORDER BY p.local_date, p.match_id, p.period, p.minute, p.id
    """
    for record in db.execute(query):
        row = dict(record)
        obs = observations[row["execution_id"]]
        expected = {"outcome": "e.zip", "keeper": "matches.zip", "ball_zone": "e.zip", "taker": "e.zip"}
        if {(o["field_name"], o["source_id"]) for o in obs} != set(expected.items()):
            continue
        minute = row.pop("minute")
        base = min(minute, 45 if row["period"] == "1H" else 90)
        added = minute - base
        method = row["keeper_method"]
        row.pop("id")
        named_by = set()
        for role in ("taker", "keeper"):
            name = row.pop(f"{role}_record")
            if record_names and name != row[role]:
                row[role] = name
                named_by.add(RECORD_NAME_SOURCES[row[f"{role}_person_id"].split(":")[0][:2]])
        corrected = row.pop("correction")
        row.update(
            context="open_play", base_minute=base, added_minute=added, ordinal=1,
            clock=f"{base}+{added}'" if added else f"{base}'",
            keeper_direction=None, execution_type="direct_shot", is_valid=1, exclusion_reason=None,
            keeper_role="emergency_gk" if method == "emergency+event" else "gk",
            keeper_status={"emergency+event": "emergency_event", "lineup+event": "corroborated_event",
                           "lineup": "inferred_intervals"}[method],
            outcome_method="paired", taker_identity_basis="wyscout",
            misses_underrecorded=0,  # export_bundle sets it once every season is counted
        )
        if row.keys() != FIELD_SOURCES.keys():
            raise ValueError("Proyección pública incompleta")
        row["evidence"] = [
            dict(field=field, source_id=source, method=how,
                 perspective="provider_unvalidated" if field == "ball_zone" else None,
                 url=mapping[source.split("#")[0]]["url"])
            for field, source, how in [
                ("taker", "e.zip", "wyscout"), ("keeper", "matches.zip", method),
                ("outcome", "e.zip", "paired"), ("ball_zone", "tags2name.csv", "provider_tag"),
                ("names", SPORT, "shortName"), *(("names", source, "record_name") for source in sorted(named_by)),
            ]
        ]
        if corrected:
            row["evidence"].append(dict(field="review", source_id="config/pilot_adjudications",
                                        method="manual", perspective=None, url=None))
        rows.append(row)
    return rows


def without_withdrawn_zones(all_rows, observations, mapping, zones):
    """(rows, observations) as if the shot descriptions without permission did not exist.

    Each of those sources is allowed or withdrawn by itself. Without it the shot stays, with what the
    others say; the outcome goes back to the one deduced from the score if nobody else tells it. A
    penalty that only that source tells (ADDED_METHODS) goes away with it, and so does a season that only
    pipeline/recent.py gives.
    """
    permitted_events, permitted_recent = allowed(mapping, [FOOTY_PENALTIES]), allowed(mapping, [MATCHES, INCIDENTS, PENALTIES])
    permitted = {s for s in ZONE_SOURCES if allowed(mapping, [s])}
    observations = {key: [o for o in obs if o["source_id"] not in ZONE_SOURCES or o["source_id"] in permitted]
                    for key, obs in observations.items()}
    rows = []
    for r in all_rows:
        if r["outcome_method"] == "event_list_only" and not permitted_events:
            continue
        if not permitted_recent and any(o["source_id"] == MATCHES for o in observations[r["execution_id"]]):
            continue
        if r["outcome_method"] == "commentary_only" and (not allowed(mapping, [COMMENTARY_PENALTIES]) or not any(o["field_name"] == "outcome" for o in observations[r["execution_id"]])):
            continue
        if not r["event_key"].startswith("wy:"):
            told = {s: z for s, z in zones.get(r["event_key"], {}).items() if s in permitted}
            zone = resolve(told) or dict.fromkeys(ZONE_FIELDS)
            r = {**r, "provider_side": zone["side"], "height": zone["height"], "foot": zone["foot"],
                 "target": zone["target"], "keeper_direction": dive(told)}
            if r["outcome_method"] in ("match_commentary", "shot_coordinates", "event_list") and any(
                    o["field_name"] == "outcome" and o["normalized_value"] == "not_scored_inferred" for o in observations[r["execution_id"]]):
                before = [o["method"] for o in observations[r["execution_id"]]
                          if o["field_name"] == "outcome" and o["normalized_value"] == "not_scored_inferred"]
                r["outcome"], r["outcome_method"] = miss_ending(told) or ("not_scored_inferred", before[-1])
        rows.append(r)
    return rows, observations


def without_withdrawn_keepers(rows, observations, mapping, keepers):
    """(rows, observations) without what the line-ups that lost their permission say. The shot stays."""
    permitted = {s for s in KEEPER_SOURCES if allowed(mapping, [s])}
    if len(permitted) == len(KEEPER_SOURCES):
        return rows, observations
    observations = {key: [o for o in obs if o["source_id"] not in KEEPER_SOURCES or o["source_id"] in permitted]
                    for key, obs in observations.items()}
    kept = []
    for r in rows:
        if r["keeper_method"] in METHODS.values():
            told = keeper_allowed(keepers[r["event_key"]], permitted)
            status = r["keeper_status"] if told and told[1] == r["keeper_method"] else "inferred_intervals"
            r = {**r, "keeper_method": told[1], "keeper_status": status} if told else {
                **r, "keeper_person_id": None, "keeper": None, "keeper_role": "unknown", "keeper_method": "unknown",
                "keeper_status": "insufficient_source"}
        kept.append(r)
    return kept, observations


def public_history_attempts(all_rows, observations, mapping, columns):
    """Historical league rows (Schoch ODC-By base, or 11footy in the last season, + documented keepers/outcomes), row by row.

    A row is published only if every source behind its observations allows row display and
    re-export, and at least one observation comes from the base (BASES) that supplies the
    fixture, clock and taker facts. Evidence keeps field, source, method and reference URL.
    Shot descriptions are filtered before (without_withdrawn_zones): they never cost the row.
    """
    if set(columns) != FIELD_SOURCES.keys():
        raise ValueError("Columna pública sin contrato de procedencia")
    rows = []
    for r in all_rows:
        if r["event_key"].startswith("wy:"):
            continue
        obs = observations.get(r["execution_id"], [])
        deps = sorted({o["source_id"] for o in obs})
        if not obs or not any(mapping.get(d, {}).get("id") in BASES for d in deps):
            continue
        if not allowed(mapping, deps):
            continue
        r = {**r, "taker_identity_basis": r["identity_basis"], "misses_underrecorded": 0}
        row = {c: r[c] for c in columns}
        row["evidence"] = [
            dict(field=o["field_name"], source_id=o["source_id"], method=o["method"],
                 perspective=o["perspective"], url=o["evidence_url"])
            for o in obs
        ]
        rows.append(row)
    return rows
