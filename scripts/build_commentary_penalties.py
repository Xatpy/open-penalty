"""Build config/history/commentary_penalties.csv: league penalties that Schoch does not log.

Schoch's incident files barely log missed penalties before 2012/13 and give some scored ones as plain
goals. The match commentary behind config/history/shot_zones_*.csv (scripts/build_shot_zones.py) tells
them, and so do the events of StatsBomb. A described penalty is added only when all of these hold:
  * its two clubs and its day (give or take one) are those of one of our league fixtures, and the final
    score of the dataset, when it has one, is ours;
  * the club it gives the taker is one of the two;
  * none of our penalties with the same result (scored or not) can be the same one: a taker with a shared
    name within NAMESAKE_MINUTES, or the same team within SAME_TEAM_MINUTES whoever took it (nicknames);
  * if it was scored, Schoch lists a goal of that player, for that team, within GOAL_MINUTES;
  * no other dataset has already given it.
Everything else is left out and counted. In 2017/18, where Wyscout logs every penalty, the rule adds none.

The taker is one of our records when, among the records with a compatible name, exactly one took a
penalty for that club that season or in the ones next to it (`club_season`), or exactly one has the same
full name (`full_name`). The scorers list of that club completes a short name first. CONFIRMED holds the
human decisions. Otherwise the taker gets a new record (`new_record`). No record may play for two
clubs in alternation within a season (build_person_merges.calendar_conflict).

Usage:
  python3 scripts/build_commentary_penalties.py           # read data/raw/zones/*.zip and write the CSV
  python3 scripts/build_commentary_penalties.py --check   # every row still obeys what can be proved
                                                          # without the archives; with them, byte equality
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import re
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from contextlib import closing, nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.export_static import _ensure_v2_connection  # noqa: E402
from pipeline.history import read_goals  # noqa: E402
from pipeline.public import FOOTY_PENALTIES  # noqa: E402
from scripts import build_shot_zones as zones  # noqa: E402
from scripts.build_league_people import fold  # noqa: E402
from scripts.build_person_merges import calendar_conflict  # noqa: E402

OUT = ROOT / "config/history/commentary_penalties.csv"
FIELDS = ["event_key", "team", "minute", "outcome", "source_player", "person_id", "display_name", "basis",
          "source_id", "source_match_id", "evidence_url", "former_id"]
SOURCES = ("shot_zones_espn_european.csv", "shot_zones_espn_2024.csv", "shot_zones_football_events.csv", zones.STATSBOMB)
NAMESAKE_MINUTES, SAME_TEAM_MINUTES, GOAL_MINUTES = 15, 1, 3
OUTCOMES = {"goal": "save_confirmed", "post": "woodwork", "out": "off_target"}
CLUB = re.compile(r"\(([^()]+(?:\([^)]*\))?)\)")
# Human decisions: (name in the commentary, club) -> (person_id, what settles it). Two names of one player that no
# rule joins, or two players of one name.
CONFIRMED = {
    ("Naldo", "Werder Bremen"): ("sc:de:naldo", "mismo club, 2007/08 y 2009/10"),
    ("Benedict McCarthy", "Blackburn Rovers"): ("sc:benni-mccarthy", "Benni McCarthy: mismo club, 2006-09"),
    ("Francesc Fabregas", "Arsenal"): ("OP00258", "Cesc Fàbregas: mismo club y temporada"),
    ("Jonathan Walters", "Stoke City"): ("sc:jon-walters", "Jon Walters: mismo club y temporada"),
    ("Javier Hernández", "Manchester United"): ("sc:de:chicharito", "Chicharito: mismo club, 2011-13"),
    ("Jose Jurado", "RCD Mallorca"): ("sc:de:jurado", "José Manuel Jurado: Mallorca 2008/09 y Schalke 04 2010/11"),
    ("Francisco Puñal", "CA Osasuna"): ("OP00037", "Patxi Puñal: mismo club, 2003-09"),
    ("Francisco Javier Yeste", "Athletic Bilbao"): ("OP00056", "Fran Yeste: mismo club y temporada"),
    ("Francisco Casquero", "Getafe CF"): ("OP00172", "Javier Casquero: mismo club y temporada"),
    ("Gonzalo Castro", "RCD Mallorca"): ("OP00191", "Chory Castro: mismo club; el Gonzalo Castro del Leverkusen es otro"),
    ("Adrián", "Racing Santander"): ("OP00332", "Adrián González Morales: Racing 2010-2012, Eibar 2016/17 y Málaga 2017/18 (https://www.wikidata.org/wiki/Q377945)"),
    ("Eliseu", "Málaga CF"): ("OP00239", "mismo club, 2010/11 y 2012/13"),
    ("Christian Stuani", "Racing Santander"): ("OP00219", "Cristhian Stuani: mismo club y temporada"),
    ("Luis García", "Real Zaragoza"): ("OP00038", "Luis García Fernández: Espanyol 2010/11 y Zaragoza 2011/12, consecutivos"),
    ("Fabián Monzón", "Nice"): ("sc:luciano-monzon", "Luciano Fabián Monzón: mismo club y temporada"),
    ("Alejandro Gómez", "Calcio Catania"): ("wy:player:21077", "Papu Gómez: Catania 2011/12 y Atalanta 2016/17"),
    ("Pablo Osvaldo", "Roma"): ("OP00200", "Dani Osvaldo: mismo club y temporada"),
    ("Pato", "Milan"): ("OP00322", "Alexandre Pato: Milan 2012/13 y Chelsea 2015/16"),
}
# Records that this script published before the decision above: (name, club) -> retired id.
RETIRED = {("Adrián", "Racing Santander"): "sc:es:adrian"}


def compatible(a: str, b: str) -> bool:
    """One name contains the other: "Negredo" and "Álvaro Negredo"."""
    a, b = set(zones.words(a)), set(zones.words(b))
    return bool(a and b) and (a <= b or b <= a)


def new_id(name: str, league: str) -> str:
    """As in build_league_people: a single-word name is only good inside its league."""
    words = fold(name).split()
    return "sc:" + ("" if len(words) > 1 else f"{league}:") + "-".join(words)


# ---------- fixtures and what the archive already has ----------

def load_fixtures() -> dict:
    """{date: [fixture]} of every league season with incidents."""
    found = defaultdict(list)
    cfg = {n: json.loads((ROOT / f"config/history/{n}.json").read_text(encoding="utf-8"))
           for n in ("spain", "england", "leagues")}
    groups = [("es", cfg["spain"]["teams"], cfg["spain"]["seasons"]), ("en", cfg["england"]["teams"], cfg["england"]["seasons"])]
    groups += [(lg["key"], lg["teams"], lg["seasons"]) for lg in cfg["leagues"]["leagues"]]
    for key, teams, seasons in groups:
        for spec in seasons:
            skip = {g["game_idx"] for g in spec.get("excluded_games", [])}
            games = json.loads((ROOT / "data/raw" / spec["schoch"]).read_text(encoding="utf-8"))
            for i, g in enumerate(games):
                if i not in skip:
                    found[g["date"]].append(dict(
                        prefix=f"{key}:{spec['year']}/{(spec['year'] + 1) % 100:02d}:{i}", date=g["date"], year=spec["year"],
                        home=teams[g["home"]], away=teams[g["away"]], score=(int(g["GH"]), int(g["GA"])),
                        goals=[(n["team"], zones.minute(n.get("minute")), n.get("player_name") or "")
                               for n in g["incident"]["incidents"] if n["incident_type"] == "Goal"]))
    return found


def load_archive() -> list:
    """Our league penalties without the ones this script adds."""
    cols = ("event_key", "competition", "season", "local_date", "home", "away", "team", "base_minute", "taker_person_id", "taker", "outcome")
    with tempfile.TemporaryDirectory() as tmp, closing(_ensure_v2_connection(zones.DB, Path(tmp), ROOT)) as db:
        rows = [dict(zip(cols, r)) for r in db.execute(f"SELECT {','.join(cols)} FROM v2_attempts_view ORDER BY event_key")]
    return [r for r in rows if not is_added(r["event_key"])]


def is_added(event_key: str) -> bool:
    return bool(re.fullmatch(r"[a-z]{2}:\d{4}/\d{2}:\d+:c\d+", event_key))


def same_penalty(minute: int, player: str, team: str, scored: bool, row: dict) -> bool:
    gap = abs(minute - row["base_minute"])
    if row["outcome"] != "unknown" and scored != (row["outcome"] in ("goal", "goal_inferred")):
        return False
    return (gap <= NAMESAKE_MINUTES and bool(zones.name_score(player, row["taker"]))
            or gap <= SAME_TEAM_MINUTES and team == row["team"])


# ---------- reading ----------

def described(name: str, archive: zipfile.ZipFile):
    """The penalties of a dataset with the club it gives the taker and its final score."""
    if name == zones.STATSBOMB:  # not a commentary: the club and the score are fields of its own
        matches = {str(m["match_id"]): m for m in json.loads(archive.read_text(encoding="utf-8"))}
        kicks = {(m, k["shot"]["minute"], k["shot"]["team"]["name"]): k for m, v in matches.items() for k in v["penalties"]}
        for (m, _, club), kick in kicks.items():
            if matches[m]["competition"] in zones.LEAGUES.values() and len(kick["shot"]["shot"]["end_location"]) == 3:
                yield dict(zones.statsbomb_shot(matches[m], kick), club=club, score=matches[m]["score"])
        return
    clubs, plain = {}, zones.commentary

    def with_club(text, **shot):
        found = plain(text, **shot)
        if found:
            taker = zones.TAKER.search(text)  # the wording of 2007/08 (zones.KICK) names no club
            m = taker and CLUB.search(text[taker.end(1):])
            clubs[found["match"], found["minute"], found["player"], found["zone"]] = zones.repair(m[1]) if m else ""
        return found

    zones.commentary = with_club
    try:
        shots = [s for s in zones.READERS[name](archive) if s]
    finally:
        zones.commentary = plain
    scores = {}
    if name == "shot_zones_espn_european.csv":
        scores = {m["id"]: (m["home_score"], m["away_score"]) for m in zones.table(archive, "matches.csv")}
    elif name == "shot_zones_espn_2024.csv":
        scores = {m["eventId"]: (m["homeTeamScore"], m["awayTeamScore"]) for m in zones.table(archive, "base_data/fixtures.csv")}
    seen = set()
    for s in shots:
        key = s["match"], s["minute"], s["player"], s["zone"]
        if key not in seen:  # some matches repeat their commentary
            seen.add(key)
            yield dict(s, club=clubs.get(key, ""), score=scores.get(s["match"]))


def fixture_of(shot: dict, fixtures: dict) -> dict | None:
    found = []
    for k in (0, -1, 1):
        for f in fixtures.get((dt.date.fromisoformat(shot["date"]) + dt.timedelta(k)).isoformat(), ()):
            home, away = zones.club_score(shot["home"], f["home"]), zones.club_score(shot["away"], f["away"])
            if home and away:
                found.append((home + away, -abs(k), f["prefix"], f))
    return max(found, key=lambda x: x[:3])[3] if found else None


def side_of(shot: dict, f: dict) -> str | None:
    fit = {side: max(zones.club_score(shot["club"], shot[side]), zones.club_score(shot["club"], f[side])) for side in ("home", "away")}
    return None if fit["home"] == fit["away"] else max(fit, key=fit.get)


def select(fixtures: dict, archive: list) -> tuple:
    """(accepted shots, Counter of reasons)."""
    ours = defaultdict(list)
    for r in archive:
        ours[r["local_date"], r["home"], r["away"]].append(r)
    listed = defaultdict(list)  # what 11footy adds stays with it: StatsBomb only gives the ones that nobody has
    with (ROOT / FOOTY_PENALTIES).open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            listed[r["event_key"].rsplit(":", 1)[0]].append(dict(r, base_minute=int(r["minute"]), taker=r["source_player"]))
    why, accepted, conflicts = Counter(), {}, []
    for name in SOURCES:
        path = zones.RAW / zones.DATASETS[name][0]
        if hashlib.sha256(path.read_bytes()).hexdigest() != zones.DATASETS[name][3]:
            raise ValueError(f"Huella inesperada: {path}")
        with zipfile.ZipFile(path) if path.suffix == ".zip" else nullcontext(path) as z:
            shots = list(described(name, z))
        for s in shots:
            f = fixture_of(s, fixtures)
            if f is None:
                why["otra competición"] += 1
                continue
            rows = ours[f["date"], f["home"], f["away"]] + (listed[f["prefix"]] if name == zones.STATSBOMB else [])
            side = side_of(s, f)
            team = f[side] if side else None
            hits = [r for r in rows if same_penalty(s["minute"], s["player"], team, s["scored"], r)]
            if hits:
                if not any(zones.name_score(s["player"], r["taker"]) for r in hits):
                    conflicts.append((f["date"], f["home"], f["away"], s["minute"], s["player"], hits[0]["event_key"], hits[0]["taker"]))
                why["ya está en el archivo"] += 1
                continue
            if side is None:
                why["club del lanzador ajeno al partido"] += 1
                continue
            if s["score"] and tuple(map(int, s["score"])) != f["score"]:
                why["otro marcador"] += 1
                continue
            if s["scored"] and not any(t == side and m is not None and abs(m - s["minute"]) <= GOAL_MINUTES
                                       and zones.name_score(p, s["player"]) for t, m, p in f["goals"]):
                why["gol que Schoch no tiene"] += 1
                continue
            if any(a["f"] is f and a["side"] == side and abs(a["minute"] - s["minute"]) <= zones.MAX_MINUTES
                   and a["scored"] == s["scored"] and zones.name_score(a["player"], s["player"]) and a["source"] != name
                   for a in accepted.values()):
                why["descrito ya por otro conjunto"] += 1
                continue
            key = f"{f['prefix']}:c{s['minute']}"
            if key in accepted:
                raise ValueError(f"Dos penaltis en el mismo minuto: {key}")
            accepted[key] = dict(s, f=f, side=side, team=team, source=name,
                                 outcome="goal" if s["scored"] else OUTCOMES[zones.classify(s["zone"], False)[2]])
            why["añadidos"] += 1
    return accepted, why, conflicts


# ---------- who took it ----------

def load_scorers() -> dict:
    """{(club, year the season starts): full names of its scorers}."""
    cfg = json.loads((ROOT / "config/history/leagues.json").read_text(encoding="utf-8"))["leagues"]
    files = {json.loads((ROOT / "config/history/spain.json").read_text(encoding="utf-8"))["goals"]["schoch"],
             *(lg["goals"]["schoch"] for lg in cfg)}
    label = {(lg["key"], lg["goals_csv_names"][s]): lg["teams"][s] for lg in cfg for s in lg["goals_csv_names"]}
    named = {n: club for (_, n), club in label.items()}
    out = defaultdict(set)
    for file in sorted(files):
        for (date, _, team), rows in read_goals(ROOT / "data/raw" / file).items():
            year = int(date[:4]) - (int(date[5:7]) < 7)
            out[named.get(team, team), year].update(g["scoring_player"].strip() for _, g in rows)
    return out


def identify(accepted: dict, archive: list, scorers: dict, confirmed: dict = CONFIRMED) -> list:
    """The rows of the CSV. When a shot has them, `told` is the name as its source writes it, `known` and
    `how` the record it already has and what settles it, and `name` the full name settled by hand."""
    names, stints, last = {}, defaultdict(list), defaultdict(set)
    for r in archive:
        if r["taker_person_id"]:
            names[r["taker_person_id"]] = r["taker"]
            stints[r["taker_person_id"]].append((r["season"], r["local_date"], r["team"]))
            last[r["taker_person_id"]].add((r["team"], int(r["season"][:4])))
    with (ROOT / "config/history/league_person_merges.csv").open(encoding="utf-8", newline="") as fh:
        retired = {r["former_id"] for r in csv.DictReader(fh)}
    people, rows = {}, []
    for key, s in sorted(accepted.items()):
        year, team, player = s["f"]["year"], s["team"], s["player"]
        full = {n for n in scorers.get((team, year), ()) if compatible(n, player)}
        full = full.pop() if len(full) == 1 else player
        full = s.get("name") or max(full, player, key=lambda n: len(zones.words(n)))
        near = {p for p, n in names.items() if (compatible(n, player) or compatible(n, full))
                and any(t == team and abs(y - year) <= 1 for t, y in last[p])}
        same = {p for p, n in names.items() if len(zones.words(n)) > 1
                and sorted(zones.words(n)) in (sorted(zones.words(full)), sorted(zones.words(player)))}
        if (player, team) in confirmed:
            pid, basis = confirmed[player, team][0], "confirmed"
        elif s.get("known"):
            pid, basis = s["known"], s["how"]
        elif len(near) == 1:
            pid, basis = near.pop(), "club_season"
        elif len(same) == 1:
            pid, basis = same.pop(), "full_name"
        else:
            pid, basis = new_id(full, key[:2]), "new_record"
        if basis == "new_record" and (pid in names or pid in retired):
            raise ValueError(f"{key}: {pid} ya es otra ficha")
        name = names.get(pid) or people.setdefault(pid, full)
        stints[pid].append((s["f"]["prefix"].split(":")[1], s["f"]["date"], team))
        rows.append([key, team, s["minute"], s["outcome"], s.get("told", player), pid, name, basis,
                     f"config/history/{s['source']}", s["match"], s["url"], RETIRED.get((player, team), "")])
    for pid in {r[5] for r in rows}:
        if problem := calendar_conflict(stints[pid]):
            raise ValueError(f"{pid} {names.get(pid)}: {problem}")
    return rows


def build(archive: list) -> tuple:
    accepted, why, conflicts = select(load_fixtures(), archive)
    rows = identify(accepted, archive, load_scorers())
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(FIELDS)
    w.writerows(rows)
    return out.getvalue().encode("utf-8"), why, conflicts


def check_rows(archive: list) -> int:
    """What can be proved without the archives."""
    fixtures = {f["prefix"]: f for day in load_fixtures().values() for f in day}
    ours = defaultdict(list)
    for r in archive:
        ours[r["event_key"].rsplit(":", 1)[0]].append(r)
    with OUT.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if len({r["event_key"] for r in rows}) != len(rows):
        raise SystemExit("Claves repetidas")
    for r in rows:
        f = fixtures[r["event_key"].rsplit(":", 1)[0]]
        minute = int(r["minute"])
        side = "home" if r["team"] == f["home"] else "away"
        if r["outcome"] not in ("goal", "save_confirmed", "woodwork", "off_target") or Path(r["source_id"]).name not in SOURCES:
            raise SystemExit(f"{r['event_key']}: desenlace o fuente desconocidos")
        if r["team"] != f[side] or r["event_key"].rsplit(":c", 1)[1] != r["minute"]:
            raise SystemExit(f"{r['event_key']}: equipo o minuto no son del partido")
        if r["outcome"] == "goal" and not any(t == side and m is not None and abs(m - minute) <= GOAL_MINUTES and
                                              zones.name_score(p, r["source_player"]) for t, m, p in f["goals"]):
            raise SystemExit(f"{r['event_key']}: Schoch no tiene ese gol")
        if any(same_penalty(minute, r["source_player"], r["team"], r["outcome"] == "goal", q)
               for q in ours[r["event_key"].rsplit(":", 1)[0]]):
            raise SystemExit(f"{r['event_key']}: ya está en el archivo")
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    archive = load_archive()
    if args.check:
        print(f"{OUT.name}: {check_rows(archive)} filas cumplen las reglas")
        if not all((zones.RAW / zones.DATASETS[n][0]).exists() for n in SOURCES):
            print("Sin los archivos originales no se regenera")
            return
    data, why, conflicts = build(archive)
    if args.check:
        if OUT.read_bytes() != data:
            raise SystemExit(f"{OUT.name} no coincide con lo regenerado")
    else:
        OUT.write_bytes(data)
        for c in conflicts:
            print("  otro lanzador:", *c)
    print(dict(why))
    print("OK")


if __name__ == "__main__":
    main()
