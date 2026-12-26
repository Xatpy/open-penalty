"""Build config/history/penalties_11footy.csv: league penalties that only 11footy tells.

11footy lists the penalties of its matches, scored, saved or missed, with the taker and the minute. Where
the archive already had the penalty both give the same result in all but a handful of cases. A penalty is
added only when all of these hold:
  * its match is one of ours: clubs, final score and day (build_match_keepers.tie);
  * none of our penalties with the same result, the ones of the commentary included, can be the same one
    (build_commentary_penalties.same_penalty), and that team has none within TEAM_MINUTES, whatever its
    result, unless 11footy lists that one too: it could be the same shot told in another way;
  * if it was scored, Schoch lists a goal of that player, for that team, within GOAL_MINUTES: in the file of
    the match or, for the LaLiga matches of 2001-03 whose file is empty, in its list of goals.
Everything else is left out and counted.

The result: saved -> save_confirmed; missed, with the woodwork named -> woodwork; missed without more
-> off_target. The taker is the record that took the other penalties of the same 11footy id, when they all
have the same one (`same_id`). Otherwise the rules of build_commentary_penalties.py; a scorer is called as
Schoch does. KNOWN and NAMES hold the human decisions. One id of 11footy is always one record.

It has its own CSV so that it can be withdrawn by itself. Licence of 11footy: CC BY-NC 4.0.

Usage:
  python3 scripts/build_11footy_penalties.py           # read data/raw/zones/11footy/ and write the CSV
  python3 scripts/build_11footy_penalties.py --check   # what can be proved without the archives; with
                                                       # them, byte equality
"""
import argparse
import csv
import hashlib
import io
import json
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.export_static import _ensure_v2_connection  # noqa: E402
from pipeline.history import read_goals  # noqa: E402
from scripts import build_commentary_penalties as base  # noqa: E402
from scripts import build_match_keepers as lineups  # noqa: E402
from scripts import build_shot_zones as zones  # noqa: E402

OUT = ROOT / "config/history/penalties_11footy.csv"
RAW = zones.RAW / "11footy"
SOURCE = "penalties_11footy.csv"
URL = "https://github.com/fm-devlab/11footy-dataset"
TEAM_MINUTES = 5
OUTCOMES = {("penalty_saved", ""): "save_confirmed", ("penalty_missed", "woodwork"): "woodwork", ("penalty_missed", ""): "off_target"}
# Human decisions, by the id of 11footy: the record we already had, and what settles it.
KNOWN = {
    "1495": ("sc:de:lincoln", "Cássio de Souza Soares, Lincoln: Schalke 04 2004/05 y 2006/07"),
    "34847": ("OP00007", "Víctor Manuel Fernández Gutiérrez: Villarreal 2000-2003, mismo club"),
    "35156": ("OP00082", "David Cubillo: 11footy da el nombre completo; Recreativo 2002/03 y Getafe 2004/05"),
    "34743": ("OP00083", "Luis García Tevenet: 11footy lo llama Luis Tevenet; Las Palmas 2001/02 y Numancia 2004/05"),
}
# Misses of the list that a match report tells otherwise.
ENDINGS = {
    # It hit the crossbar: https://arsenal.com/node/93963; StatsBomb measures it at 2.65 m, on the bar.
    "en:2003/04:322:c90": "woodwork",
}
# The full name of a new record when neither source writes it in its usual order.
NAMES = {
    "26242": "Jorge Larena",
    "33192": "Denílson de Oliveira",
    "34688": "Víctor Sánchez del Amo",
    "34824": "Moisés Arteaga",
    "34878": "Vicente Engonga",
    "34927": "Antonio Ramiro Pérez",
    "35031": "Roger García",
    "35124": "Ismael Ruiz",
    "35139": "Julio Álvarez Mosquera",
    "35523": "Gustavo Reggi",
    "36933": "Malcolm Christie",  # 11footy: "Chris Malcolm"; "Christie M." plays for that club in the files of Schoch
}


def load_archive(everything: bool = False) -> list:
    """Our league penalties without the ones this script adds nor the seasons of build_recent_seasons.py, unless everything is asked for."""
    cols = ("event_key", "competition", "season", "local_date", "home", "away", "team", "base_minute", "taker_person_id", "taker",
            "outcome", "outcome_method")
    with tempfile.TemporaryDirectory() as tmp, closing(_ensure_v2_connection(zones.DB, Path(tmp), ROOT)) as db:
        rows = [dict(zip(cols, r)) for r in db.execute(f"SELECT {','.join(cols)} FROM v2_attempts_view ORDER BY event_key")]
    return [r for r in rows if everything or r["outcome_method"] != "event_list_only" and int(r["season"][:4]) < 2025]


def load_fixtures() -> dict:
    """{(date, home, away): fixture}, with the goals of Schoch's list where the file of a LaLiga match has none."""
    spain = json.loads((ROOT / "config/history/spain.json").read_text(encoding="utf-8"))
    listed = read_goals(ROOT / "data/raw" / spain["goals"]["schoch"])
    found = {(f["date"], f["home"], f["away"]): f for day in base.load_fixtures().values() for f in day}
    for (date, home, away), f in found.items():
        if not f["goals"] and f["prefix"].startswith("es:"):
            label = f"{home} vs. {away} {f['score'][0]}:{f['score'][1]}"
            f["goals"] = [(side, zones.minute(g["time"]), g["scoring_player"].strip()) for side, team in (("home", home), ("away", away))
                          for _, g in listed.get((date, label, team), ())]
    return found


def read_penalties(fixtures: dict):
    """The penalties of the matches we have, with the fixture and the side of the taker."""
    for part, sha in lineups.FOOTY.items():
        if hashlib.sha256((RAW / f"{part}.csv.zip").read_bytes()).hexdigest() != sha:
            raise ValueError(f"Huella inesperada: {part}")
    matches = {m["match"]: key for key, m in lineups.tie(lineups.read_11footy(RAW), lineups.load_incidents()).items()}
    with zipfile.ZipFile(RAW / "players.csv.zip") as z:
        names = {p["player_id"]: " ".join(p["name"].split()) for p in zones.table(z, "players.csv")}
    for part in list(lineups.FOOTY)[:5]:
        with zipfile.ZipFile(RAW / f"{part}.csv.zip") as z:
            home = {m["match_id"]: m["home_team_id"] for m in zones.table(z, "matches.csv")}
            seen = set()
            for e in zones.table(z, "match_events.csv"):
                if not e["kind"].startswith("penalty_") or e["layer"] == "play_by_play" or matches.get(e["match_id"]) not in fixtures:
                    continue
                same = tuple(e[c] for c in ("match_id", "player_id", "minute", "added_minute", "kind"))
                if same in seen:
                    continue
                seen.add(same)
                yield dict(f=fixtures[matches[e["match_id"]]], match=e["match_id"], id=e["player_id"], side="home" if e["team_id"] == home[e["match_id"]] else "away",
                           minute=int(e["minute"]), player=names.get(e["player_id"], ""), outcome="goal" if e["kind"] == "penalty_goal" else OUTCOMES[e["kind"], e["detail"]])


def problem(minute: int, player: str, team: str, side: str, scored: bool, f: dict, rows: list, told: list = None) -> str:
    """Why a penalty cannot be added, or ''. `told`: every penalty of the match in 11footy, when at hand."""
    if any(base.same_penalty(minute, player, team, scored, r) for r in rows):
        return "ya está en el archivo"
    if told is not None and any(
            r["team"] == team and abs(r["base_minute"] - minute) <= TEAM_MINUTES
            and not any(base.same_penalty(t["minute"], t["player"], team, t["outcome"] == "goal", r) for t in told) for r in rows):
        return "podría ser otro nuestro"
    if not player:
        return "sin nombre"
    if scored and not scorer(minute, player, side, f):
        return "gol que Schoch no tiene"
    return ""


def scorer(minute: int, player: str, side: str, f: dict) -> str:
    """The name Schoch gives to the scorer of that goal, or ''."""
    found = [(abs(m - minute), p) for t, m, p in f["goals"] if t == side and m is not None and abs(m - minute) <= base.GOAL_MINUTES
             and zones.name_score(p, player)]
    return min(found)[1] if found else ""


def build(archive: list) -> tuple:
    fixtures = load_fixtures()
    ours = defaultdict(list)
    for r in archive:
        ours[r["local_date"], r["home"], r["away"]].append(r)
    why, accepted, doubts, record = Counter(), {}, [], defaultdict(set)
    found = defaultdict(list)
    for s in read_penalties(fixtures):
        found[s["match"]].append(s)
    for s in (s for match in found.values() for s in match):
        f = s["f"]
        team, scored = f[s["side"]], s["outcome"] == "goal"
        reason = problem(s["minute"], s["player"], team, s["side"], scored, f, ours[f["date"], f["home"], f["away"]], found[s["match"]])
        why[reason or "añadidos"] += 1
        if reason == "ya está en el archivo":
            record[s["id"]] |= {r["taker_person_id"] for r in ours[f["date"], f["home"], f["away"]]
                                if r["taker_person_id"] and base.same_penalty(s["minute"], s["player"], team, scored, r)}
        if reason:
            if reason != "ya está en el archivo":
                doubts.append((reason, f["prefix"], f["date"], team, s["minute"], s["player"], s["outcome"]))
            continue
        key = f"{f['prefix']}:c{s['minute']}"
        if key in accepted:
            raise ValueError(f"Dos penaltis en el mismo minuto: {key}")
        s["outcome"] = ENDINGS.get(key, s["outcome"])
        accepted[key] = dict(s, team=team, source=SOURCE, url=URL, told=s["player"],
                             player=scorer(s["minute"], s["player"], s["side"], f) if scored else s["player"])
    for s in accepted.values():
        if s["id"] in KNOWN or len(record[s["id"]]) == 1:
            s["known"], s["how"] = (KNOWN[s["id"]][0], "confirmed") if s["id"] in KNOWN else (min(record[s["id"]]), "same_id")
        s["name"] = NAMES.get(s["id"])
    rows = base.identify(accepted, archive, base.load_scorers())
    people = defaultdict(set)
    for r in rows:
        people[accepted[r[0]]["id"]].add(r[5])
    if split := {k: v for k, v in people.items() if len(v) > 1}:
        raise ValueError(f"Un id de 11footy con varias fichas: {split}")
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(base.FIELDS)
    w.writerows(rows)
    return out.getvalue().encode("utf-8"), why, doubts


def check_rows(archive: list) -> int:
    """What can be proved without the archives."""
    fixtures = {f["prefix"]: f for f in load_fixtures().values()}
    ours = defaultdict(list)
    for r in archive:
        ours[r["event_key"].rsplit(":", 1)[0]].append(r)
    with OUT.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if len({r["event_key"] for r in rows}) != len(rows):
        raise SystemExit("Claves repetidas")
    for r in rows:
        prefix, minute = r["event_key"].rsplit(":c", 1)
        f = fixtures[prefix]
        side = "home" if r["team"] == f["home"] else "away"
        if r["outcome"] not in ("goal", "save_confirmed", "woodwork", "off_target") or Path(r["source_id"]).name != SOURCE:
            raise SystemExit(f"{r['event_key']}: desenlace o fuente desconocidos")
        if r["team"] != f[side] or minute != r["minute"]:
            raise SystemExit(f"{r['event_key']}: equipo o minuto no son del partido")
        if reason := problem(int(minute), r["source_player"], r["team"], side, r["outcome"] == "goal", f, ours[prefix]):
            raise SystemExit(f"{r['event_key']}: {reason}")
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    archive = load_archive()
    if args.check:
        print(f"{OUT.name}: {check_rows(archive)} filas cumplen las reglas")
        if not all((RAW / f"{part}.csv.zip").exists() for part in lineups.FOOTY):
            print("Sin los archivos originales no se regenera")
            return
    data, why, doubts = build(archive)
    if args.check:
        if OUT.read_bytes() != data:
            raise SystemExit(f"{OUT.name} no coincide con lo regenerado")
    else:
        OUT.write_bytes(data)
        for d in doubts:
            print("  fuera:", *d)
    print(dict(why))
    print("OK")


if __name__ == "__main__":
    main()
