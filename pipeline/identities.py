"""Resolve Spanish takers from versioned, explicitly scoped identity records."""
import csv

from .history import tokens
from .reconcile import require
from .sources import digest

# Names used only for the goals CSV. Do not change the club keys in the event source.
GOAL_TEAMS = {
    "Leganés": "CD Leganés", "Córdoba": "Córdoba CF", "Elche": "Elche CF",
    "Girona": "Girona FC", "Eibar": "SD Eibar", "Huesca": "SD Huesca",
}


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def scope(rows):
    rules = {}
    for row in rows:
        for season in row["seasons"].split():
            key = season, row["team"], row["raw_name"]
            require(key not in rules, ("Alias ambiguo", key))
            rules[key] = row["person_id"]
    return rules


def supporting_goal(goals, date, home, away, score, team, minute, name, alternate=""):
    """Corroboration only. Never assign an identity by similarity."""
    fixture = f"{GOAL_TEAMS.get(home,home)} vs. {GOAL_TEAMS.get(away,away)} {score}"
    rows = goals.get((date, fixture, GOAL_TEAMS.get(team,team)), [])
    player = tokens(name)
    hits = []
    for index, row in rows:
        when = sum(map(int, row["time"].split("+")))
        scorer = tokens(row["scoring_player"])
        compatible = scorer <= player or player <= scorer or row["scoring_player"] == alternate
        if abs(when-minute) <= 1 and scorer and player and compatible:
            hits.append(index)
    return hits[0] if len(hits) == 1 else None


def load(db, directory, goals):
    for filename in ("takers.csv", "aliases.csv", "decisions.csv"):
        db.execute("INSERT INTO identity_inputs VALUES (?,?)", (filename, digest(directory/filename)))
    people = {}
    for row in read(directory/"takers.csv"):
        pid = row["person_id"]
        wy = int(row["wyscout_id"]) if row["wyscout_id"] else None
        people[pid] = (row["display_name"], wy, row["goal_alias"])
        db.execute("INSERT INTO es_people VALUES (?,?,?,?)", (pid, *people[pid]))
    rules = scope(read(directory/"aliases.csv"))
    remaining = set(rules)
    decisions = {}
    for row in read(directory/"decisions.csv"):
        key = row["event_key"]
        require(key not in decisions and row["url"].startswith("https://") and row["rationale"], key)
        decisions[key] = row
    events = db.execute("""
        SELECT l.event_key,l.season,l.game_idx,l.incident_idx,l.local_date,l.home,l.away,
               l.team,l.raw_name,l.minute,l.outcome,l.taker_id,f.home_goals,f.away_goals
        FROM laliga_original l JOIN es_fixtures f USING(season,game_idx)
        ORDER BY l.season,l.game_idx,l.incident_idx""")
    used = set()
    for key, season, game, idx, date, home, away, team, raw, minute, outcome, wy, gh, ga in events:
        rule = season, team, raw
        decision = decisions.pop(key, None)
        url = rationale = support = None
        if decision:
            require((date,team,raw) == (decision["local_date"],decision["team"],decision["raw_name"]), key)
            pid = decision["person_id"] or None
            url, rationale = decision["url"], decision["rationale"]
            basis = decision["kind"]
        else:
            require(rule in rules, ("Sin regla de identidad", key, rule))
            pid = rules[rule]
            remaining.discard(rule)
            basis = "club_season"
        if pid:
            name, anchor, alternate = people[pid]
            used.add(pid)
            require(wy is None or anchor == wy, ("Conflicto Wyscout", key, pid))
            if outcome in ("goal","goal_inferred"):
                support = supporting_goal(goals, date, home, away, f"{gh}:{ga}", team, minute, name, alternate)
            if not decision:
                if wy is not None:
                    basis = "wyscout"
                elif support is not None:
                    basis = "goal_log"
        db.execute("INSERT INTO es_attributions VALUES (?,?,?,?,?,?,?,?)",
                   (season,game,idx,pid,basis,support,url,rationale))
    require(not remaining and not decisions, ("Reglas huérfanas",remaining,decisions))
    require(used == set(people), ("Identidades sin uso",set(people)-used))
    print(f"LaLiga: {len(used)} identidades con registros")
