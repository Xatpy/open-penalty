"""Reconcile league matches without using the goal flag to choose a candidate."""
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .sources import archive_rows


def require(condition, detail):
    if not condition:
        raise ValueError(f"Revisión necesaria: {detail}")


def clean(value):
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), value).strip()


def clock(label):
    require(re.fullmatch(r"[0-9]+(?:\+[0-9]+)?'", label), label)
    return sum(map(int, label[:-1].split("+")))


def schoch_matches(games, teams, excluded=None):
    exclusions = dict(excluded or {})
    matches = {}
    for index, g in enumerate(games):
        if str(index) in exclusions:
            require(exclusions.pop(str(index)) == [g["date"], g["home"], g["away"]], index)
            continue
        key = (g["date"], teams[g["home"]], teams[g["away"]])
        require(key not in matches, key)
        score = (0, 0)
        incidents = {}
        for j, row in enumerate(g["incident"]["incidents"]):
            before = score
            if "home_score" in row or "away_score" in row:
                score = (int(row["home_score"]), int(row["away_score"]))
            if row["incident_type"] == "Penalty Awarded":
                require(row["team"] in ("home", "away"), row)
                side = int(row["team"] == "away")
                increment = None
                if "home_score" in row:
                    require(score[side] == before[side]+1 and score[1-side] == before[1-side], row)
                    increment = 1
                incidents[j] = (key[1+side], row["player_name"], row["minute"], increment)
        matches[key] = (index, (g["GH"], g["GA"]), incidents)
    require(not exclusions, exclusions)
    return matches


def link(incidents, aliases, team, taker, minute, event_id):
    candidates = []
    for index, (club, name, label, increment) in incidents.items():
        delta = minute - clock(label)
        if club == team and aliases.get(name) == taker and abs(delta) <= 1:
            candidates.append((index, name, label, delta, increment))
    require(len(candidates) == 1, (event_id, candidates, incidents))
    return candidates[0]


def shots(events):
    pending = None
    sent_off = defaultdict(set)
    for row in events:
        if pending is not None:
            yield pending, row, sent_off[pending["matchId"]].copy()
            pending = None
        if row["subEventId"] == 35:
            pending = row
        if any(tag["id"] in (1701, 1703) for tag in row["tags"]):
            sent_off[row["matchId"]].add(row["playerId"])
    if pending is not None:
        yield pending, None, sent_off[pending["matchId"]]


def active_players(formation, minute, period, sent_off):
    active = {r["playerId"] for r in formation["lineup"]}
    subs = formation["substitutions"]
    for sub in ([] if subs in ("null", None) else subs):
        # A first-half stoppage time kick precedes a half-time substitution.
        if period == "1H" and sub["minute"] >= 46:
            continue
        if sub["minute"] <= minute:
            active.discard(sub["playerOut"])
            active.add(sub["playerIn"])
    return active - sent_off


def keeper_for(formation, players, minute, period, sent_off, shot, following, emergency=None):
    active = active_players(formation, minute, period, sent_off)
    keepers = [pid for pid in active if players[pid]["role"]["code2"] == "GK"]
    if following and following["eventId"] == 9 and following["matchId"] == shot["matchId"] \
            and following["teamId"] != shot["teamId"] and following["matchPeriod"] == period \
            and 0 <= following["eventSec"] - shot["eventSec"] <= 5:
        if emergency is not None:
            require(not keepers and emergency in active and following["playerId"] == emergency, shot)
            return emergency, "emergency+event", following["id"]
        require(keepers == [following["playerId"]], (shot["id"], keepers, following["playerId"]))
        return keepers[0], "lineup+event", following["id"]
    require(emergency is None, shot)
    if len(keepers) == 1:
        return keepers[0], "lineup", None
    return None, "unknown", None


def outcome(goal, zone, keeper_event):
    if goal:
        return "goal"
    if zone >= 1217:
        return "woodwork"
    if zone >= 1210:
        return "off_target"
    return "save_inferred" if keeper_event is not None else "not_scored"


def add_player(db, players, pid):
    if pid is not None:
        p = players[pid]
        db.execute("INSERT OR IGNORE INTO players VALUES (?,?,?)",
                   (pid, clean(p["shortName"]), clean(p["firstName"]+" "+p["lastName"])))


def load(db, raw, cfg, config_hash, players):
    season = cfg["season_id"]
    db.execute("INSERT INTO editions VALUES (?,?,?,?,?,?,?,?)",
               (season, cfg["competition_id"], cfg["competition"], cfg["season"],
                cfg["archive"], cfg["timezone"], cfg["schoch"], config_hash))
    games = schoch_matches(json.loads((raw / cfg["schoch"]).read_text()), cfg["teams"],
                           cfg.get("excluded_matches"))
    decisions = dict(cfg.get("adjudications", {}))
    matches = {}
    tz = ZoneInfo(cfg["timezone"])
    for game in archive_rows(raw / "matches.zip", f"matches_{cfg['archive']}.json"):
        mid = game["wyId"]
        require(game["seasonId"] == season and game["competitionId"] == cfg["competition_id"], mid)
        date = datetime.fromisoformat(game["dateutc"]).replace(tzinfo=timezone.utc).astimezone(tz)
        sides = {t["side"]: t for t in game["teamsData"].values()}
        home, away = sides["home"], sides["away"]
        key = (date.date().isoformat(), home["teamId"], away["teamId"])
        require(key in games, key)
        index, score, incidents = games.pop(key)
        require(score == (home["score"], away["score"]), key)
        names = clean(game["label"]).rsplit(", ", 1)[0].split(" - ")
        require(len(names) == 2, game["label"])
        for team, name in zip(key[1:], names):
            db.execute("INSERT OR IGNORE INTO teams VALUES (?,?)", (team, name))
        db.execute("INSERT INTO matches VALUES (?,?,?,?,?,?,?,?)", (mid, season, *key, *score, index))
        matches[mid] = (game["teamsData"], incidents)
    require(not games, list(games))
    total = goals = 0
    events = archive_rows(raw / "e.zip", f"events_{cfg['archive']}.json")
    for x, following, sent_off in shots(events):
        mid, team, pid, eid = x["matchId"], x["teamId"], x["playerId"], x["id"]
        period = x["matchPeriod"]
        require(period in ("1H", "2H"), (eid, period))
        minute = int(x["eventSec"] // 60) + (1 if period == "1H" else 46)
        teams, incidents = matches[mid]
        fix = decisions.pop(str(eid), {})
        if fix:
            require(fix["original"] == pid, (eid, pid))
            pid = fix.get("taker", pid)
        formation = teams[str(team)]["formation"]
        # Substitutions have minute precision only. Both states are plausible in that minute.
        eligible = active_players(formation, minute, period, sent_off)
        eligible.update(active_players(formation, minute-1, period, sent_off))
        require(pid in eligible, (eid, pid, "lanzador fuera del campo"))
        if fix.get("missing_incident"):
            idx = name = label = delta = increment = None
        else:
            idx, name, label, delta, increment = link(incidents, cfg["takers"], team, pid, minute, eid)
            del incidents[idx]
        tags = {t["id"] for t in x["tags"]}
        goal = 101 in tags
        require(bool(increment) == goal, (eid, "marcador incompatible"))
        zone, = tags.intersection(range(1201, 1224))
        foot_tag, = tags.intersection({401, 402, 403})
        if foot_tag == 403:
            foot = fix.get("foot")
            require(foot in ("left", "right"), eid)
        else:
            foot = "left" if foot_tag == 401 else "right"
        opponent, = [v for v in teams.values() if v["teamId"] != team]
        keeper, method, related = keeper_for(opponent["formation"], players, minute, period,
                                             sent_off, x, following, fix.get("emergency_keeper"))
        result = outcome(goal, zone, related)
        if fix.get("save"):
            require(result in ("not_scored", "save_inferred"), eid)
            result = "save_confirmed"
        for person in (pid, keeper):
            add_player(db, players, person)
        db.execute("""INSERT INTO attempts VALUES (?,?,?,?,?,?,NULL,?,?,?,?,?,?)""",
                   (eid, mid, team, pid, keeper, method, period, x["eventSec"], minute,
                    foot, zone, result))
        db.execute("INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (eid, mid, idx, name, label, delta, increment, related, json.dumps(sorted(tags)), x["playerId"]))
        if fix:
            db.execute("INSERT INTO adjudications VALUES (?,?,?)", (eid, fix["reason"], fix["url"]))
        total += 1
        goals += int(goal)
    require(not decisions, decisions)
    remaining = {mid: rows for mid, (_, rows) in matches.items() if rows}
    require(not remaining, remaining)
    counts = dict(matches=len(matches), attempts=total, goals=goals)
    require(counts == cfg["expected"], counts)
    return counts
