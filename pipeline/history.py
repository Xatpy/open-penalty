"""Spain's single-source history. Preserve uncertainty and link the dual-source pilot."""
import csv
import json
import re
import unicodedata
from collections import defaultdict
from itertools import permutations

from .reconcile import clock, require
from .sources import SCHOCH, SCHOCH_ROOT, digest, fetch

FIXTURE = "https://www.worldfootball.net/match-report/co97/spain-primera-division/ma1838914/rcd-espanyol_ca-osasuna/"
PASS = "https://www.fcbarcelona.es/es/noticias/781296/un-ano-del-penalti-indirecto-ejecutado-por-leo-messi-y-luis-suarez"


def tokens(name):
    words = re.findall("[a-z]+", unicodedata.normalize("NFKD", name.lower()).encode("ascii","ignore").decode())
    return {w for w in words if len(w) >= 3 and w not in {"del", "las"}}


def read_goals(path):
    index = defaultdict(list)
    with path.open(encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f)):
            index[row["date"], row["game"], row["scoring_team"]].append((i, row))
    return index


def goal_match(goals, game, teams, row):
    label = f"{teams[game['home']]} vs. {teams[game['away']]} {game['GH']}:{game['GA']}"
    candidates = goals.get((game["date"], label, teams[game[row["team"]]]), [])
    hits = [i for i, g in candidates if abs(int(g["time"])-clock(row["minute"])) <= 1
            and tokens(g["scoring_player"]) & tokens(row["player_name"])]
    return hits[0] if len(hits) == 1 else None


def inspect_score(rows, final):
    score = (0, 0)
    for row in rows:
        if "home_score" not in row and "away_score" not in row:
            continue
        new = (int(row["home_score"]), int(row["away_score"]))
        delta = (new[0]-score[0], new[1]-score[1])
        require(delta in ((1, 0), (0, 1)), row)
        if row["incident_type"] == "Penalty Awarded":
            require(delta == ((1, 0) if row["team"] == "home" else (0, 1)), row)
        score = new
    return bool(rows) and score == final


def load_season(db, raw, spec, names, goals, config_hash):
    year = spec["year"]
    season = f"{year}/{(year+1)%100:02d}"
    games = json.loads((raw / spec["schoch"]).read_text())
    db.execute("INSERT INTO es_seasons VALUES (?,?,?)", (season, spec["schoch"], config_hash))
    paired = {(g, i): (eid, name, label, scored) for g,i,eid,name,label,scored in db.execute("""
        SELECT m.schoch_index,e.incident_index,a.id,e.schoch_name,e.schoch_clock,e.score_increment
        FROM attempts a JOIN matches m ON m.id=a.match_id JOIN editions d ON d.id=m.edition_id
        JOIN evidence e ON e.attempt_id=a.id WHERE d.schoch=?""", (spec["schoch"],))}
    fixtures = set()
    count = 0
    for j, game in enumerate(games):
        date, home, away = game["date"], game["home"], game["away"]
        rows = game["incident"]["incidents"]
        final = game["GH"], game["GA"]
        correction = None
        if (date, home, away) == ("2001-10-07", "ca-osasuna", "espanyol-barcelona"):
            require(not rows and final == (1, 1), game)
            home, away, correction = away, home, FIXTURE
        fixtures.add((home, away))
        complete = inspect_score(rows, final)
        db.execute("INSERT INTO es_fixtures VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (season,j,date,names[home],names[away],*final,bool(rows),complete,correction))
        for i, row in enumerate(rows):
            if row["incident_type"] != "Penalty Awarded":
                continue
            count += 1
            require(row["team"] in ("home", "away"), row)
            name, label = row["player_name"], row["minute"]
            require(name.strip(), row)
            team = names[game[row["team"]]]
            goal_row = eid = url = None
            if (j,i) in paired:
                eid, alias, original_clock, scored = paired.pop((j,i))
                require((name,label,"home_score" in row)==(alias,original_clock,bool(scored)), row)
                method = "paired"
            elif (date,home,away,name,label) == ("2016-02-14","fc-barcelona","celta-vigo","Messi L.","81'"):
                method, url = "pass", PASS
            elif "home_score" in row:
                method = "score_event"
            elif complete:
                method = "score_balance"
            else:
                goal_row = goal_match(goals, game, names, row)
                method = "goals_csv" if goal_row is not None else "unknown"
            db.execute("INSERT INTO es_observations VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                       (season,j,i,team,name,label,clock(label),method,goal_row,eid,url))
    clubs = {h for h,a in fixtures}
    require(len(clubs)==20 and fixtures==set(permutations(clubs,2)), season)
    require(not paired and count == spec["events"], (season,count))
    return count


def load(db, raw, path, offline):
    cfg = json.loads(path.read_text())
    config_hash = digest(path)
    require([s["year"] for s in cfg["seasons"]] == list(range(2000,2025)), "cobertura LaLiga")
    for spec in [cfg["goals"], *cfg["seasons"]]:
        name, sha = spec["schoch"], spec["sha256"]
        require((raw/name).name == name, name)
        url = SCHOCH + name if name.endswith(".json") else SCHOCH_ROOT + "goals_time/" + name
        known = db.execute("SELECT sha256 FROM sources WHERE filename=?", (name,)).fetchone()
        if known:
            require(known == (sha,), name)
            continue
        fetch(raw/name, url, sha, offline)
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?)",
                   (name,url,"David Schoch · football-data","ODC-By-1.0",sha))
    goals = read_goals(raw/cfg["goals"]["schoch"])
    count = sum(load_season(db,raw,s,cfg["teams"],goals,config_hash) for s in cfg["seasons"])
    linked = db.execute("SELECT count(attempt_id) FROM es_observations").fetchone()[0]
    require(linked == 113, ("Cruce 2017/18",linked))
    from . import identities
    identities.load(db, path.parent, goals)
    print(f"LaLiga 2000/01–2024/25: {count} registros, {linked} ya conciliados")
