"""Build config/history/person_merges.csv: one person record for players who have both an
Open Penalty record (OPxxxxx: LaLiga history, LaLiga keepers, Premier League 2018-2025) and a
Wyscout 2017/18 record (wy:player:N) because in 2017/18 they played outside LaLiga
(Agüero at Manchester City, Lewandowski at Bayern, Cavani at PSG...).

Rule, using only the archive's own pinned sources:

  1. Candidates: OP records without a Wyscout id, and Wyscout 2017/18 players who take or face a
     penalty in that season and are not already an OP record.
  2. Name evidence. Wyscout gives each player's full legal name (players.full_name, e.g.
     "Sergio Leonel Agüero del Castillo"). An OP record of two or more words matches when all
     its words appear, in order, in that full name (accents and case ignored) and the Wyscout
     short name has the same surname ("S. Agüero"). Single-word names (Neymar, Joselu) only
     merge when they are listed in CONFIRMED_SINGLE_WORD with the club history that settles them.
  3. Uniqueness. A candidate with more than one match on either side is not merged.
  4. Calendar check: the merged record cannot play for two clubs in alternation within one
     season, nor for two clubs on the same day. Any violation stops the build.

The OP id is kept (it is the older, published one) and the Wyscout id becomes an external id.
The retired id wy:player:N is kept as a former id so old links keep working.

Usage:
  python3 scripts/build_person_merges.py           # write the CSV
  python3 scripts/build_person_merges.py --check   # regenerate in memory, require byte equality
"""
import argparse
import csv
import io
import json
import re
import sqlite3
import sys
import tempfile
import unicodedata
from collections import defaultdict
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.canonical import build_canonical_v2  # noqa: E402

DB = ROOT / "data/open-penalty.sqlite"
OUT = ROOT / "config/history/person_merges.csv"

# Single-word names are too common to merge on the name alone (two different "Ederson" exist).
# Each entry is checked by hand against the club history already in the archive.
CONFIRMED_SINGLE_WORD = {
    ("OP00262", 40810): "Barcelona 2013-17, PSG desde 2017/18 (Neymar da Silva Santos Junior)",
    ("OP00408", 3327): "Newcastle 2017/18; Alavés, Espanyol y Real Madrid después (José Luis Sanmartín Mato)",
    ("OP00289", 20728): "Elche 2014/15 y Hannover 96 2017-19 (Jonathas Cristian de Jesus)",
}


def words(s: str) -> list:
    s = s.replace("ı", "i")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", s).split()


def is_subsequence(needle: list, hay: list) -> bool:
    it = iter(hay)
    return all(w in it for w in needle)


def staged_build():
    """v2 people and rows without merges (read-only source, temporary copy)."""
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "v2.sqlite"
        with closing(sqlite3.connect(f"{DB.resolve().as_uri()}?mode=ro", uri=True)) as src, \
                closing(sqlite3.connect(staged)) as dst:
            src.backup(dst)
        with closing(sqlite3.connect(staged)) as db:
            build_canonical_v2(db, root=ROOT, person_merges=False)
            people = db.execute(
                "SELECT person_id, display_name, wyscout_id, primary_role FROM v2_people").fetchall()
            wy_used = {r[0] for r in db.execute(
                "SELECT taker_id FROM penalties UNION SELECT keeper_id FROM penalties") if r[0] is not None}
            players = {i: (n, f) for i, n, f in db.execute("SELECT id, name, full_name FROM players")}
            rows = db.execute("""
                SELECT taker_person_id, season, local_date, team FROM v2_attempts_view WHERE taker_person_id IS NOT NULL
                UNION ALL
                SELECT keeper_person_id, season, local_date, defending_team FROM v2_attempts_view WHERE keeper_person_id IS NOT NULL
            """).fetchall()
    by_person = defaultdict(list)
    for pid, season, date, team in rows:
        by_person[pid].append((season, date, team))
    return people, wy_used, players, by_person


def calendar_conflict(items) -> str | None:
    by_season = defaultdict(list)
    by_day = defaultdict(set)
    for season, date, team in items:
        by_season[season].append((date, team))
        by_day[date].add(team)
    for day, teams in by_day.items():
        if len(teams) > 1:
            return f"{day}: {sorted(teams)}"
    for season, lst in by_season.items():
        teams = [t for _, t in sorted(lst)]
        if sum(1 for a, b in zip(teams, teams[1:]) if a != b) > 1:
            return f"{season}: {teams}"
    return None


def propose(people, wy_used, players):
    op = {pid: (name, role) for pid, name, wy, role in people if pid.startswith("OP") and wy is None}
    wy_people = {pid for pid, *_ in people if pid.startswith("wy:player:")}
    wy = {int(pid.rsplit(":", 1)[1]) for pid in wy_people} & wy_used
    found = []
    for pid, (name, role) in sorted(op.items()):
        w = words(name)
        for wid in sorted(wy):
            short, full = players[wid]
            if len(w) >= 2:
                ok = is_subsequence(w, words(full)) and words(short)[-1] == w[-1]
                rule = "wyscout_full_name"
            else:
                ok = (pid, wid) in CONFIRMED_SINGLE_WORD and words(short) == w
                rule = "single_word_confirmed"
            if ok:
                found.append((pid, wid, rule))
    per_op = defaultdict(int)
    per_wy = defaultdict(int)
    for pid, wid, _ in found:
        per_op[pid] += 1
        per_wy[wid] += 1
    merges, ambiguous = [], []
    for pid, wid, rule in found:
        (merges if per_op[pid] == 1 and per_wy[wid] == 1 else ambiguous).append((pid, wid, rule))
    return op, merges, ambiguous


def render(op, players, merges) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["person_id", "display_name", "primary_role", "wyscout_id", "former_id",
                "wyscout_name", "wyscout_full_name", "rule", "note"])
    for pid, wid, rule in sorted(merges):
        name, role = op[pid]
        short, full = players[wid]
        w.writerow([pid, name, role, wid, f"wy:player:{wid}", short, full, rule,
                    CONFIRMED_SINGLE_WORD.get((pid, wid), "")])
    return buf.getvalue()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    people, wy_used, players, by_person = staged_build()
    op, merges, ambiguous = propose(people, wy_used, players)
    conflicts = {}
    for pid, wid, _ in merges:
        c = calendar_conflict(by_person[pid] + by_person[f"wy:player:{wid}"])
        if c:
            conflicts[pid] = c
    if conflicts:
        raise SystemExit(f"Fusiones incoherentes en el calendario: {conflicts}")
    text = render(op, players, merges)
    print(json.dumps({
        "merges": len(merges), "ambiguous": len(ambiguous),
        "rows_moved": sum(len(by_person[f"wy:player:{wid}"]) for _, wid, _ in merges),
        "rules": {r: sum(1 for m in merges if m[2] == r) for r in ("wyscout_full_name", "single_word_confirmed")},
    }, ensure_ascii=False))
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            raise SystemExit("person_merges.csv no es reproducible")
        print("person_merges.csv reproducible")
        return
    OUT.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
