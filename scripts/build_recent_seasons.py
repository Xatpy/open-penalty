"""Build config/history/recent_*.csv: the league seasons that the base (Schoch) does not have yet.

From 11footy (CC BY-NC 4.0), the source of penalties_11footy.csv, and in the shape of the base, so that the
takers, the zones and the goalkeepers follow the rules of every other season:
  recent_matches.csv    every match, with our names of the clubs;
  recent_incidents.csv  in the matches with a penalty, the changes and red cards of the goalkeepers;
  recent_penalties.csv  every penalty.

A season enters whole or not at all. The script stops unless
  * every club plays every other one at home once, and the goals of each match add up to its score;
  * ESPN's commentary tells no penalty that 11footy lacks, nor gives any of them another result;
  * Transfermarkt lists the same penalty goals, neither more nor fewer.
11footy lists some saves twice, also as the goalkeeper's: that line is dropped. A penalty without the text of
ESPN stays, with no zone (they are printed).

The taker is the record that took the other penalties of the same 11footy id (`same_id`). Otherwise the rules
of build_commentary_penalties.py, with the name that ESPN gives. KNOWN and NAMES hold the human decisions.

Usage:
  python3 scripts/build_recent_seasons.py           # read data/raw/zones/ and write the three CSVs
  python3 scripts/build_recent_seasons.py --check   # what can be proved without the archives; with
                                                    # them, byte equality
"""
import argparse
import csv
import hashlib
import io
import re
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.recent import INCIDENTS, MATCHES, PENALTIES, load_recent  # noqa: E402
from scripts import build_11footy_penalties as footy  # noqa: E402
from scripts import build_commentary_penalties as base  # noqa: E402
from scripts import build_match_keepers as lineups  # noqa: E402
from scripts import build_shot_zones as zones  # noqa: E402

LEAGUES = dict(zip(("es", "en", "de", "it", "fr"), lineups.FOOTY))
CLUBS = {"es": 20, "en": 20, "de": 18, "it": 20, "fr": 18}
# "Missed" without more is often the woodwork here: the text of ESPN tells it (pipeline/v2_build.py, zones).
OUTCOMES = footy.OUTCOMES | {("penalty_goal", "penalty"): "goal", ("penalty_missed", ""): "not_scored_inferred"}
SEASONS = {2025: ("2025-07-15", "2026-07-15")}  # year in which it starts: first and last day to look at
# Clubs of 11footy with no match in our seasons since 2001, by id.
NEW_CLUBS = {"769": "Real Oviedo", "785": "Pisa", "764": "Paris FC"}
# Human decisions, by the id of 11footy: the record we already had, and what settles it.
KNOWN = {}
# The full name of a new record when the sources do not agree on it.
NAMES = {"10888": "Rômulo Cardoso"}  # RB Leipzig, born 2002; the one of Verona (wy:player:20935) was born in 1987


def season_of(year: int) -> str:
    return f"{year}/{(year + 1) % 100:02d}"


def clock(e: dict) -> str:
    return e["minute"] + (f"+{e['added_minute']}" if e["added_minute"] else "")


def order(e: dict) -> tuple:
    return int(e["period"] or 0), int(e["minute"]), int(e["added_minute"] or 0), int(e["sequence"] or 0), e["event_id"]


# ---------- 11footy ----------

def read_matches() -> tuple:
    """(matches of SEASONS with our names of the clubs, {our prefix: rows of match_events}, {player id: name}, goalkeepers)."""
    raw = footy.RAW
    for part, sha in lineups.FOOTY.items():
        if hashlib.sha256((raw / f"{part}.csv.zip").read_bytes()).hexdigest() != sha:
            raise ValueError(f"Huella inesperada: {part}")
    everything, rows = [], []
    for key, part in LEAGUES.items():
        with zipfile.ZipFile(raw / f"{part}.csv.zip") as z:
            for m in zones.table(z, "matches.csv"):
                everything.append(dict(league=key, match=m["match_id"], date=m["local_date"], home=m["home_team_id"], away=m["away_team_id"],
                                       score=(m["home_goals"], m["away_goals"])))
                for year, (first, last) in SEASONS.items():
                    if first <= m["local_date"] <= last:
                        rows.append((key, year, m))
    past = {k: v for k, v in lineups.load_incidents().items() if v[1] not in SEASONS}
    votes = defaultdict(Counter)
    for (_, home, away), m in lineups.tie(everything, past).items():
        votes[m["league"], m["home"]][home] += 1
        votes[m["league"], m["away"]][away] += 1
    club = {k: seen.most_common(1)[0][0] for k, seen in votes.items()}

    def called(key, team):
        return club.get((key, team)) or NEW_CLUBS[team]

    matches = [dict(prefix=f"{key}:{season_of(year)}:{m['match_id']}", league=key, year=year, match=m["match_id"], date=m["local_date"],
                    home=called(key, m["home_team_id"]), away=called(key, m["away_team_id"]), score=(int(m["home_goals"]), int(m["away_goals"])),
                    home_id=m["home_team_id"], status=m["status"]) for key, year, m in rows]
    matches.sort(key=lambda m: (list(LEAGUES).index(m["league"]), m["date"], m["home"]))
    prefix, events = {m["match"]: m["prefix"] for m in matches}, defaultdict(list)
    kinds = ("goal", "own_goal", "substitution", "red_card", "second_yellow_card", "penalty_goal", "penalty_saved", "penalty_missed")
    for part in LEAGUES.values():
        with zipfile.ZipFile(raw / f"{part}.csv.zip") as z:
            for e in zones.table(z, "match_events.csv"):
                if e["match_id"] in prefix and e["kind"] in kinds and e["layer"] != "play_by_play":
                    events[prefix[e["match_id"]]].append(e)
    with zipfile.ZipFile(raw / "players.csv.zip") as z:
        players = {p["player_id"]: p for p in zones.table(z, "players.csv")}
    names = {i: " ".join(p["name"].split()) for i, p in players.items()}
    return matches, events, names, {i for i, p in players.items() if p["usual_position_group"] == "goalkeeper"}


def check_season(matches: list, events: dict = None) -> None:
    """A whole season: each club against every other, and goals that add up."""
    for key, clubs in CLUBS.items():
        for year in SEASONS:
            pairs = [(m["home"], m["away"]) for m in matches if m["league"] == key and m["year"] == year]
            teams = {t for p in pairs for t in p}
            if len(teams) != clubs or len(pairs) != clubs * (clubs - 1) or len(set(pairs)) != len(pairs):
                raise ValueError(f"{key} {season_of(year)}: {len(pairs)} partidos de {len(teams)} clubes")
    for m in matches if events is not None else ():
        goals = Counter((e["team_id"] == m["home_id"]) != (e["kind"] == "own_goal") for e in events[m["prefix"]]
                        if e["kind"] in ("goal", "own_goal", "penalty_goal"))
        if (goals[True], goals[False]) != m["score"] or m["status"] != "played":
            raise ValueError(f"{m['prefix']}: los goles no suman {m['score']}")


def read_penalties(matches: list, events: dict, names: dict, keepers: set) -> list:
    found = []
    for m in matches:
        shots, seen = [e for e in events[m["prefix"]] if e["kind"].startswith("penalty_")], set()
        for e in sorted(shots, key=order):
            other = [o for o in shots if o["minute"] == e["minute"] and o["team_id"] != e["team_id"]]
            if e["kind"] == "penalty_saved" and e["player_id"] in keepers and any(o["kind"] == "penalty_saved" for o in other):
                continue  # the save, told also as the goalkeeper's
            same = e["player_id"], e["minute"], e["added_minute"], e["kind"]
            if same in seen:
                continue
            seen.add(same)
            side = "home" if e["team_id"] == m["home_id"] else "away"
            key = f"{m['prefix']}:c{e['minute']}"
            if any(p["key"] == key for p in found):  # two in the added time: the second one is 90+10, c100
                key = f"{m['prefix']}:c{int(e['minute']) + int(e['added_minute'] or 0)}"
            found.append(dict(f=m, key=key, match=m["match"], id=e["player_id"], side=side, team=m[side],
                              minute=clock(e), base_minute=int(e["minute"]), told=names[e["player_id"]],
                              outcome=OUTCOMES[e["kind"], e["detail"]]))
    return found


def read_changes(matches: list, events: dict, names: dict, keepers: set, wanted: set) -> list:
    """The changes and red cards of the goalkeepers in the matches with a penalty."""
    rows = []
    for m in matches:
        for n, e in enumerate(sorted(events[m["prefix"]], key=order) if m["prefix"] in wanted else ()):
            side = "home" if e["team_id"] == m["home_id"] else "away"
            if e["kind"] == "substitution" and {e["player_id"], e["related_player_id"]} & keepers:
                out, came = went_and_came(e, names)
                rows.append([f"{m['prefix']}:{n}", side, clock(e), "Substitution", out, came])
            elif e["kind"] in ("red_card", "second_yellow_card") and e["player_id"] in keepers:
                rows.append([f"{m['prefix']}:{n}", side, clock(e), "Red Card", names[e["player_id"]], ""])
    return rows


def went_and_came(e: dict, names: dict) -> tuple:
    return names.get(e["related_player_id"], ""), names.get(e["player_id"], "")


# ---------- the other two sources ----------

def tie_to(penalties: list, shots: list) -> list:
    """[(our penalty, shot)] with the rule of build_shot_zones."""
    by_date = defaultdict(list)
    for p in penalties:
        by_date[p["f"]["date"]].append(dict(event_key=p["key"], local_date=p["f"]["date"], home=p["f"]["home"], away=p["f"]["away"],
                                            taker=p["told"], base_minute=p["base_minute"], outcome=p["outcome"], penalty=p))
    return [(row["penalty"], shot) for row, shot in zones.tie(shots, by_date, 1)]


def within(date: str) -> bool:
    return any(first <= date <= last for first, last in SEASONS.values())


def read_espn() -> list:
    archive, _, _, sha = zones.DATASETS["shot_zones_espn_2024.csv"]
    if hashlib.sha256((zones.RAW / archive).read_bytes()).hexdigest() != sha:
        raise ValueError(f"Huella inesperada: {archive}")
    with zipfile.ZipFile(zones.RAW / archive) as z:
        seen, shots = set(), []
        for s in zones.read_espn_2024(z):
            key = s and (s["match"], s["minute"], s["player"], s["zone"])
            if s and within(s["date"]) and key not in seen:
                seen.add(key)
                shots.append(s)
    return shots


def read_transfermarkt() -> list:
    """Its penalty goals. A goal from the rebound has another label."""
    archive, _, _, sha = lineups.DATASETS["match_keepers_transfermarkt.csv"]
    if hashlib.sha256((zones.RAW / archive).read_bytes()).hexdigest() != sha:
        raise ValueError(f"Huella inesperada: {archive}")
    with zipfile.ZipFile(zones.RAW / archive) as z:
        games = {g["game_id"]: g for g in zones.table(z, "games.csv")
                 if g["competition_id"] in ("ES1", "GB1", "L1", "IT1", "FR1") and int(g["season"]) in SEASONS}
        names = {p["player_id"]: p["name"] for p in zones.table(z, "players.csv")}
        return [dict(date=games[e["game_id"]]["date"], home=games[e["game_id"]]["home_club_name"], away=games[e["game_id"]]["away_club_name"],
                     minute=int(e["minute"]), player=names[e["player_id"]], scored=True)
                for e in zones.table(z, "game_events.csv") if e["game_id"] in games and e["type"] == "Goals" and e["description"].startswith(", Penalty,")]


# ---------- who took them ----------

def records(archive: list) -> dict:
    """{11footy id: our records of the penalties of the other seasons}."""
    ours, found = defaultdict(list), defaultdict(set)
    for r in archive:
        ours[r["local_date"], r["home"], r["away"]].append(r)
    for s in footy.read_penalties(footy.load_fixtures()):
        f = s["f"]
        for r in ours[f["date"], f["home"], f["away"]]:
            if r["taker_person_id"] and zones.name_score(s["player"], r["taker"]) and base.same_penalty(
                    s["minute"], s["player"], f[s["side"]], s["outcome"] == "goal", r):
                found[s["id"]].add(r["taker_person_id"])
    return found


def load_archive() -> list:
    return [r for r in footy.load_archive(everything=True) if int(r["season"][:4]) not in SEASONS]


def to_csv(header: list, rows: list) -> bytes:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def build(archive: list) -> tuple:
    with ProcessPoolExecutor(3) as pool:  # each one reads its own archive
        known, espn, goals = pool.submit(records, archive), pool.submit(read_espn), pool.submit(read_transfermarkt)
        matches, events, names, keepers = read_matches()
        known, espn, goals = known.result(), espn.result(), goals.result()
    check_season(matches, events)
    penalties = read_penalties(matches, events, names, keepers)
    days = defaultdict(list)
    for m in matches:
        days[m["date"]].append(m)
    espn = [s for s in espn if base.fixture_of(s, days)]
    told, listed = tie_to(penalties, espn), tie_to(penalties, goals)
    scored = {p["key"] for p in penalties if p["outcome"] == "goal"}
    if len(told) != len(espn) or {p["key"] for p, _ in listed} != scored or len(goals) != len(scored):
        raise ValueError(f"Las fuentes no coinciden: ESPN {len(told)} de {len(espn)}, Transfermarkt {len(listed)} de {len(goals)}, goles {len(scored)}")
    spelt, accents, accepted = {p["key"]: s["player"] for p, s in told}, {p["key"]: s["player"] for p, s in listed}, {}
    for p in penalties:
        if p["key"] in accepted:
            raise ValueError(f"Dos penaltis en el mismo minuto: {p['key']}")
        player = lineups.with_accents(spelt.get(p["key"], p["told"]), [accents.get(p["key"], ""), p["told"]])
        accepted[p["key"]] = p = dict(p, player=player, source=Path(PENALTIES).name, url=footy.URL, name=NAMES.get(p["id"]))
        if p["id"] in KNOWN:
            p["known"], p["how"] = KNOWN[p["id"]][0], "confirmed"
        elif len(known[p["id"]]) == 1:
            p["known"], p["how"] = min(known[p["id"]]), "same_id"
    rows = base.identify(accepted, archive, {})
    people = defaultdict(set)
    for r in rows:
        if re.match(r"\S{1,2}\. ", r[6]):  # an older record known by an initial
            r[6] = accepted[r[0]]["player"]
        people[accepted[r[0]]["id"]].add(r[5])
    if split := {k: v for k, v in people.items() if len(v) > 1}:
        raise ValueError(f"Un id de 11footy con varias fichas: {split}")
    changes = read_changes(matches, events, names, keepers, {p["f"]["prefix"] for p in penalties})
    files = {
        MATCHES: to_csv(["event_key", "date", "home", "away", "home_goals", "away_goals"],
                        [[m["prefix"], m["date"], m["home"], m["away"], *m["score"]] for m in matches]),
        INCIDENTS: to_csv(["event_key", "side", "minute", "kind", "player", "player_in"], changes),
        PENALTIES: to_csv(base.FIELDS, rows),
    }
    return files, [(p["key"], p["told"], p["outcome"]) for p in penalties if p["key"] not in spelt]


def check_rows() -> int:
    """What can be proved without the archives."""
    matches = load_recent(ROOT)
    check_season(matches)
    by_prefix = {m["prefix"]: m for m in matches}
    with (ROOT / INCIDENTS).open(encoding="utf-8", newline="") as fh:
        incidents = list(csv.DictReader(fh))
    if len({r["event_key"] for r in incidents}) != len(incidents):
        raise SystemExit("Incidencias repetidas")
    for r in incidents:
        if (r["event_key"].rsplit(":", 1)[0] not in by_prefix or r["side"] not in ("home", "away") or not re.fullmatch(r"\d+(\+\d+)?", r["minute"])
                or r["kind"] not in ("Red Card", "Substitution") or not r["player"] or bool(r["player_in"]) != (r["kind"] == "Substitution")):
            raise SystemExit(f"{r['event_key']}: incidencia mal formada")
    with (ROOT / PENALTIES).open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if len({r["event_key"] for r in rows}) != len(rows):
        raise SystemExit("Claves repetidas")
    goals = Counter()
    for r in rows:
        if r["outcome"] not in ("goal", "save_confirmed", "woodwork", "not_scored_inferred"):
            raise SystemExit(f"{r['event_key']}: desenlace desconocido")
        prefix, minute = r["event_key"].rsplit(":c", 1)
        m = by_prefix[prefix]
        base_minute, _, added = r["minute"].partition("+")
        if r["team"] not in (m["home"], m["away"]) or int(minute) not in (int(base_minute), int(base_minute) + int(added or 0)):
            raise SystemExit(f"{r['event_key']}: equipo o minuto no son del partido")
        goals[prefix, r["team"]] += r["outcome"] == "goal"
    for (prefix, team), n in goals.items():
        m = by_prefix[prefix]
        if n > m["score"][team == m["away"]]:
            raise SystemExit(f"{prefix}: más goles de penalti que goles")
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        print(f"{Path(PENALTIES).name}: {check_rows()} filas cumplen las reglas")
        needed = [footy.RAW / f"{part}.csv.zip" for part in lineups.FOOTY] + [zones.RAW / "espn.zip", zones.RAW / "tm.zip"]
        if not all(p.exists() for p in needed):
            print("Sin los archivos originales no se regenera")
            return
    files, silent = build(load_archive())
    for rel, data in files.items():
        if not args.check:
            (ROOT / rel).write_bytes(data)
        elif (ROOT / rel).read_bytes() != data:
            raise SystemExit(f"{rel} no coincide con lo regenerado")
        print(f"{rel}: {data.count(b'\n') - 1} filas")
    print("Sin la narración de ESPN:", *silent)
    print("OK")


if __name__ == "__main__":
    main()
