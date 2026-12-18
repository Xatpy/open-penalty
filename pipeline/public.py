"""Public data contract. Never copy a mixed historical row to the public site."""
from .rights import EVENTS, LEAGUE, SPORT, allowed

# Conservative union for computed fields. All declared dependencies must pass.
FIELDS = {
    "e.zip": "event_key period clock base_minute added_minute ordinal context execution_type is_valid exclusion_reason keeper_direction",
    "matches.zip": "competition season local_date home away home_goals away_goals",
    "e.zip matches.zip": "team defending_team",
    "e.zip tags2name.csv": "provider_side height target",
    "e.zip config/pilot_adjudications": "foot",
    "e.zip config/identity_links": "execution_id",
    " ".join(LEAGUE): "taker_person_id taker keeper_person_id keeper keeper_role keeper_method keeper_status outcome outcome_method",
}
FIELD_SOURCES = {field: deps.split() for deps, fields in FIELDS.items() for field in fields.split()}


def public_attempts(db, observations, mapping, columns):
    if set(columns) != FIELD_SOURCES.keys():
        raise ValueError("Columna pública sin contrato de procedencia")
    if not all(allowed(mapping, deps) for deps in FIELD_SOURCES.values()):
        return []
    rows = []
    # Names are shortName only. Match labels and clocks come from the pilot,
    # never from historical aliases, incident timestamps or editorial notes.
    query = """
        SELECT p.id, p.competition, p.season, p.local_date, p.home, p.away, p.team,
               p.period, p.minute, p.taker, p.keeper, p.keeper_method, p.foot,
               p.provider_side, p.height, p.target, p.outcome, m.home_goals, m.away_goals,
               v.execution_id, v.event_key, v.taker_person_id, v.keeper_person_id,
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
        corrected = row.pop("correction")
        row.update(
            context="open_play", base_minute=base, added_minute=added, ordinal=1,
            clock=f"{base}+{added}'" if added else f"{base}'",
            defending_team=row["home"] if row["team"] == row["away"] else row["away"],
            keeper_direction=None, execution_type="direct_shot", is_valid=1, exclusion_reason=None,
            keeper_role="emergency_gk" if method == "emergency+event" else "gk",
            keeper_status={"emergency+event": "emergency_event", "lineup+event": "corroborated_event",
                           "lineup": "inferred_intervals"}[method],
            outcome_method="paired",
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
                ("names", SPORT, "shortName"),
            ]
        ]
        if corrected:
            row["evidence"].append(dict(field="review", source_id="config/pilot_adjudications",
                                        method="manual", perspective=None, url=None))
        rows.append(row)
    return rows


SCHOCH_ID = "schoch_football_data_6ba5e7e"


def public_history_attempts(all_rows, observations, mapping, columns):
    """Historical league rows (Schoch ODC-By base + documented keepers/outcomes), row by row.

    A row is published only if every source behind its observations allows row display and
    re-export, and at least one observation comes from the Schoch base that supplies the
    fixture, clock and taker facts. Evidence keeps field, source, method and reference URL.
    """
    if set(columns) != FIELD_SOURCES.keys():
        raise ValueError("Columna pública sin contrato de procedencia")
    rows = []
    for r in all_rows:
        if r["event_key"].startswith("wy:"):
            continue
        obs = observations.get(r["execution_id"], [])
        deps = sorted({o["source_id"] for o in obs})
        if not obs or not any(mapping.get(d, {}).get("id") == SCHOCH_ID for d in deps):
            continue
        if not allowed(mapping, deps):
            continue
        row = {c: r[c] for c in columns}
        row["evidence"] = [
            dict(field=o["field_name"], source_id=o["source_id"], method=o["method"],
                 perspective=o["perspective"], url=o["evidence_url"])
            for o in obs
        ]
        rows.append(row)
    return rows
