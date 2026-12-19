"""Build config/history/leagues.json: Premier League 2002-2017, Bundesliga, Serie A and Ligue 1
from David Schoch's football-data (pinned commit 6ba5e7e, ODC-By 1.0).

Rules (all derived from the data, never from memory):
  * 2017/18 is skipped for the four leagues: the Wyscout pilot already covers it.
  * Premier League 2018/19+ is skipped: config/history/england.json already covers it.
  * A season is excluded when more than 2 % of its matches carry no incidents
    (the provider only started logging events in 2002-2004 depending on the league).
  * Only the double round-robin is kept. Relegation play-offs / tie-breakers are listed
    as excluded games. Ligue 1 2019/20 (suspended, 279 matches) is a documented exception.
  * Team display names: england.json > Wyscout 2017/18 names > Schoch goals_time CSV name.

Usage:
  python3 scripts/build_schoch_leagues.py --fetch   # download missing raw files, write config
  python3 scripts/build_schoch_leagues.py --check   # regenerate in memory, require byte equality
"""
import argparse
import csv
import hashlib
import json
import sqlite3
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
OUT = ROOT / "config/history/leagues.json"
COMMIT = "6ba5e7e8f8657b6ccdeb0e89778765423f8d5aaf"
BASE = f"https://raw.githubusercontent.com/schochastics/football-data/{COMMIT}/data/"
MAX_MISSING = 0.02

LEAGUES = [
    # key, competition, prefix, goals csv, pilot 2017/18 config, years
    ("en", "Premier League", "england_premier-league", "eng-premier-league.csv",
     "premier-league-2017-18.json", range(2000, 2017)),
    ("de", "Bundesliga", "deutschland_bundesliga", "bundesliga.csv",
     "bundesliga-2017-18.json", [y for y in range(2000, 2025) if y != 2017]),
    ("it", "Serie A", "italien_serie-a", "ita-serie-a.csv",
     "serie-a-2017-18.json", [y for y in range(2000, 2025) if y != 2017]),
    ("fr", "Ligue 1", "frankreich_ligue-1", "fra-ligue-1.csv",
     "ligue-1-2017-18.json", [y for y in range(2000, 2025) if y != 2017]),
]
NAME_FIXES = {"Havre AC": "Le Havre AC"}  # goals_time CSV truncates the club name
PARTIAL_SEASONS = {
    ("fr", 2019): "Temporada suspendida por la COVID-19 tras 279 partidos (decisión de la LFP, abril de 2020).",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(name, folder, fetch):
    path = RAW / name
    if not path.exists():
        if not fetch:
            raise FileNotFoundError(path)
        req = urllib.request.Request(BASE + folder + name, headers={"User-Agent": "OpenPenaltyResearch/0.1"})
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = resp.read()
        tmp = path.with_suffix(path.suffix + ".part")
        tmp.write_bytes(data)
        tmp.replace(path)
    return path


def penalties(game):
    return sum(1 for r in game["incident"]["incidents"] if r.get("incident_type") == "Penalty Awarded")


def wyscout_names():
    """slug -> Wyscout team name for the 2017/18 pilot (read-only snapshot)."""
    db = sqlite3.connect(f"file:{ROOT / 'data/open-penalty.sqlite'}?mode=ro", uri=True)
    names = dict(db.execute("SELECT id, name FROM teams"))
    db.close()
    return names


def csv_names(goals_path, games_by_season):
    """slug -> goals_time CSV team name, voted over games with the same date and score."""
    index = defaultdict(list)
    with goals_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            game = row["game"]
            teams, score = game.rsplit(" ", 1)
            home, away = teams.split(" vs. ", 1)
            index[row["date"], score].append((home, away))
    votes = defaultdict(Counter)
    for games in games_by_season.values():
        for g in games:
            cands = set(index.get((g["date"], f"{g['GH']}:{g['GA']}"), []))
            if len(cands) == 1:
                home, away = cands.pop()
                votes[g["home"]][home] += 1
                votes[g["away"]][away] += 1
    return {slug: c.most_common(1)[0][0] for slug, c in votes.items()}


def league_games(key, year, games):
    homes = Counter(g["home"] for g in games)
    core = {t for t, n in homes.items() if n >= 10}
    seen, keep, dropped = set(), [], []
    # Files run from the last matchday backwards: the league game is the earliest one per pair.
    for i in sorted(range(len(games)), key=lambda i: (games[i]["date"], i)):
        g = games[i]
        pair = (g["home"], g["away"])
        if g["home"] in core and g["away"] in core and pair not in seen:
            seen.add(pair)
            keep.append(i)
        else:
            dropped.append(i)
    keep.sort()
    dropped.sort()
    n = len(core)
    full = n * (n - 1)
    if (key, year) in PARTIAL_SEASONS:
        if len(keep) >= full:
            raise ValueError(f"{key} {year}: excepción parcial ya no necesaria")
    elif len(keep) != full:
        raise ValueError(f"{key} {year}: {len(keep)} partidos de liga, se esperaban {full}")
    return core, keep, dropped


def build(fetch=False):
    wy = wyscout_names()
    england = json.loads((ROOT / "config/history/england.json").read_text())["teams"]
    leagues = []
    for key, comp, prefix, goals_name, pilot_cfg, years in LEAGUES:
        goals_path = get(goals_name, "goals_time/", fetch)
        pilot = json.loads((ROOT / "config" / pilot_cfg).read_text())
        pilot_path = get(pilot["schoch"], "goals_time2/", fetch)
        games_by_season = {y: json.loads(get(f"{prefix}-{y}-{y+1}.json", "goals_time2/", fetch).read_text())
                           for y in years}
        games_by_season[2017] = json.loads(pilot_path.read_text())
        from_csv = csv_names(goals_path, games_by_season)
        seasons, excluded, used = [], [], set()
        for y in years:
            name = f"{prefix}-{y}-{y+1}.json"
            games = games_by_season[y]
            missing = sum(1 for g in games if not g["incident"]["incidents"])
            if missing > MAX_MISSING * len(games):
                excluded.append(dict(year=y, schoch=name, games=len(games), games_without_incidents=missing,
                                     reason=f"{missing} de {len(games)} partidos sin incidencias en la fuente"))
                continue
            core, keep, dropped = league_games(key, y, games)
            used |= core
            spec = dict(year=y, schoch=name, sha256=sha(RAW / name), games=len(games), clubs=len(core),
                        league_games=len(keep), events=sum(penalties(games[i]) for i in keep),
                        games_without_incidents=missing)
            if dropped:
                spec["excluded_games"] = [
                    dict(game_idx=i, date=games[i]["date"], home=games[i]["home"], away=games[i]["away"],
                         events=penalties(games[i]), reason="Fuera del calendario de liga (promoción o desempate)")
                    for i in dropped]
            if (key, y) in PARTIAL_SEASONS:
                spec["partial_reason"] = PARTIAL_SEASONS[key, y]
            seasons.append(spec)
        teams, csv_map = {}, {}
        for slug in sorted(used):
            if key == "en" and slug in england:
                teams[slug] = england[slug]
            elif slug in pilot["teams"]:
                teams[slug] = wy[pilot["teams"][slug]]
            elif slug in from_csv:
                teams[slug] = NAME_FIXES.get(from_csv[slug], from_csv[slug])
            else:
                raise ValueError(f"Equipo sin nombre: {key} {slug}")
            if slug in from_csv:
                csv_map[slug] = from_csv[slug]
        if len(set(teams.values())) != len(teams):
            dup = [n for n, c in Counter(teams.values()).items() if c > 1]
            raise ValueError(f"Nombres duplicados en {key}: {dup}")
        leagues.append(dict(key=key, competition=comp, prefix=prefix,
                            goals=dict(schoch=goals_name, sha256=sha(goals_path)),
                            teams=teams, goals_csv_names=csv_map, seasons=seasons, excluded_seasons=excluded))
    cfg = dict(
        source=dict(id="schoch_football_data_6ba5e7e", commit=COMMIT, licence="ODC-By-1.0",
                    url=f"https://github.com/schochastics/football-data/tree/{COMMIT}/data/goals_time2"),
        policy=dict(
            skip="2017/18 (piloto Wyscout) y Premier League 2018/19+ (config/history/england.json).",
            missing_incidents=f"Se excluye una temporada si más del {MAX_MISSING:.0%} de sus partidos no tiene incidencias.",
            league_games="Solo el doble round-robin; promoción y desempates se listan como excluidos.",
            outcome="goal_inferred si la incidencia lleva marcador; not_scored_inferred si el marcador del partido cuadra; si no, cruce con goals_time CSV; si no, unknown.",
            identity="Sin ID de persona: el lanzador se publica con el nombre de la fuente y sin portero.",
        ),
        leagues=leagues,
    )
    return json.dumps(cfg, ensure_ascii=False, indent=1) + "\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    text = build(fetch=a.fetch)
    if a.check:
        if OUT.read_text() != text:
            sys.exit("leagues.json no coincide con la regeneración")
        print("leagues.json reproducible")
        return
    OUT.write_text(text)
    cfg = json.loads(text)
    for lg in cfg["leagues"]:
        print(lg["competition"], len(lg["seasons"]), "temporadas",
              sum(s["events"] for s in lg["seasons"]), "penaltis",
              "excluidas", [s["year"] for s in lg["excluded_seasons"]])


if __name__ == "__main__":
    main()
