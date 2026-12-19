"""Build config/history/league_takers.csv: person records for the takers of the Schoch-only
league history (Premier League 2002-2017, Bundesliga, Serie A, Ligue 1; config/history/leagues.json).

The Schoch incident files only give a short name ("Immobile C."). Identity is resolved with data
from the same pinned source and the archive itself, never from memory:

  1. Full name. A scored penalty is matched to its row in the Schoch goals_time CSV (same date,
     fixture, scoring team, minute ±1 and a shared name token: canonical._goal_match). That row
     carries the scorer's full name ("Ciro Immobile").
  2. Short name inside one league. Every penalty with the same short name in the same league takes
     that full name when the name has exactly one. When it has several (real homonyms such as
     "Johnson A." = Andy / Adam Johnson) a penalty without its own goal row takes the full name only
     if it is the only one seen for that club and season; otherwise it stays without a person.
     A short name with no goal row at all is matched to a unique full name of the same league with
     the same surname and initial; failing that it becomes its own record (identity by short name).
  3. Across leagues, only the full name merges (Ibrahimović: Serie A, Ligue 1, Premier League).
     Single-word names (Diego, Nenê) never merge across leagues.
  4. Calendar check: one identity cannot play for two clubs in alternation within a season.
     Any violation stops the build.
  5. Existing records. An identity is attached to an existing person (LaLiga history, Premier
     League 2018-2025, Wyscout 2017/18) when the same league already uses that short name for exactly
     one person, or the display name equals the full name (or its "C. Immobile" form). With several
     candidates, the one with rows in the same league wins; a remaining tie creates a new record.
     A link that breaks the calendar check is refused.

Basis per row (column `basis`):
  goals_csv_fullname   the row's own goal row gives the full name
  schoch_fullname      the Schoch incident already carries a full name
  schoch_name_league   inherited from the same short name in the same league
  schoch_name_only     no full name anywhere: the record is the short name
  ambiguous_name       homonyms that cannot be told apart: no person

Usage:
  python3 scripts/build_league_people.py           # write the CSV
  python3 scripts/build_league_people.py --check   # regenerate in memory, require byte equality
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
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.canonical import _goal_match, build_canonical_v2  # noqa: E402
from pipeline.history import read_goals  # noqa: E402

RAW = ROOT / "data/raw"
CFG = ROOT / "config/history/leagues.json"
OUT = ROOT / "config/history/league_takers.csv"
DB = ROOT / "data/open-penalty.sqlite"
COMP = {"en": "Premier League", "de": "Bundesliga", "it": "Serie A", "fr": "Ligue 1"}
FIELDS = ["event_key", "person_id", "display_name", "basis", "full_name", "goals_row"]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[-.'’`]", " ", s).split())


def short_parts(name: str):
    """'Immobile C.' -> ('immobile', 'c'); None for a full name."""
    m = re.match(r"^(.+?)\s+([^\s.]{1,3})\.$", name.strip())
    return (norm(m.group(1)), norm(m.group(2))[:1]) if m else None


def short_forms(full_norm: str) -> set:
    t = full_norm.split()
    return {(" ".join(t[i:]), t[0][0]) for i in range(1, len(t))} if len(t) > 1 else set()


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")


def league_rows():
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    rows = []
    for lg in cfg["leagues"]:
        key = lg["key"]
        goals = read_goals(RAW / lg["goals"]["schoch"])
        names = lg["goals_csv_names"]
        for spec in lg["seasons"]:
            year = spec["year"]
            season = f"{year}/{(year + 1) % 100:02d}"
            games = json.loads((RAW / spec["schoch"]).read_text(encoding="utf-8"))
            skip = {g["game_idx"] for g in spec.get("excluded_games", [])}
            for gidx, game in enumerate(games):
                if gidx in skip:
                    continue
                for inc_idx, inc in enumerate(game["incident"]["incidents"]):
                    if inc.get("incident_type") != "Penalty Awarded":
                        continue
                    full, goal_row = None, None
                    if "home_score" in inc and game["home"] in names and game["away"] in names:
                        hit = _goal_match(goals, game, names, inc)
                        if hit is not None:
                            label = f"{names[game['home']]} vs. {names[game['away']]} {game['GH']}:{game['GA']}"
                            full = next(r["scoring_player"] for i, r in goals[(game["date"], label, names[game[inc["team"]]])] if i == hit)
                            goal_row = hit
                    rows.append(dict(
                        event_key=f"{key}:{season}:{gidx}:{inc_idx}", league=key, season=season,
                        date=game["date"], team=lg["teams"][game[inc["team"]]],
                        name=inc["player_name"].strip(), full=full, goal_row=goal_row,
                    ))
    return rows


def existing_people(league_keys: set):
    """People and rows from every collection except the Schoch-only leagues (read-only source)."""
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "v2.sqlite"
        with closing(sqlite3.connect(f"{DB.resolve().as_uri()}?mode=ro", uri=True)) as src, \
                closing(sqlite3.connect(staged)) as dst:
            src.backup(dst)
        with closing(sqlite3.connect(staged)) as db:
            build_canonical_v2(db, root=ROOT, league_people=False)
            data = db.execute("""
                SELECT event_key, competition, season, local_date, team, raw_name, taker_person_id, taker
                FROM v2_attempts_view WHERE taker_person_id IS NOT NULL""").fetchall()
    rows = [r for r in data if r[0] not in league_keys]
    display = {pid: name for *_, pid, name in rows}
    return rows, display


def resolve(rows, ex_rows, ex_display):
    # 1-2. Identity per row.
    by_short = defaultdict(list)
    for i, r in enumerate(rows):
        by_short[(r["league"], r["name"])].append(i)
    league_fulls = defaultdict(set)
    for r in rows:
        if r["full"]:
            league_fulls[r["league"]].add(norm(r["full"]))
    ident, basis = {}, {}
    for (league, name), idx in sorted(by_short.items()):
        fulls = Counter(norm(rows[i]["full"]) for i in idx if rows[i]["full"])
        if len(fulls) == 1:
            f = next(iter(fulls))
            for i in idx:
                ident[i] = f
                basis[i] = "goals_csv_fullname" if rows[i]["full"] else "schoch_name_league"
        elif len(fulls) > 1:
            seen = defaultdict(set)
            for i in idx:
                if rows[i]["full"]:
                    ident[i], basis[i] = norm(rows[i]["full"]), "goals_csv_fullname"
                    seen[(rows[i]["season"], rows[i]["team"])].add(ident[i])
            for i in idx:
                if i in ident:
                    continue
                c = seen.get((rows[i]["season"], rows[i]["team"]), set())
                if len(c) == 1:
                    ident[i], basis[i] = next(iter(c)), "schoch_name_league"
                else:
                    basis[i] = "ambiguous_name"
        else:
            sp = short_parts(name)
            if sp is None:
                f, b = norm(name), "schoch_fullname"
            else:
                cands = {f for f in league_fulls[league] if sp in short_forms(f)}
                f, b = (next(iter(cands)), "schoch_name_league") if len(cands) == 1 else (f"short:{league}:{sp[0]} {sp[1]}", "schoch_name_only")
            for i in idx:
                ident[i], basis[i] = f, b
    # 3. Single-word names stay inside their league.
    for i, f in list(ident.items()):
        if " " not in f and not f.startswith("short:"):
            ident[i] = f"{f}@{rows[i]['league']}"

    groups = defaultdict(list)
    for i, f in ident.items():
        groups[f].append(i)

    def alternates(items):
        """True when one identity plays for two clubs in alternation within a season."""
        by_season = defaultdict(list)
        for season, date, team in items:
            by_season[season].append((date, team))
        for lst in by_season.values():
            teams = [t for _, t in sorted(lst)]
            if sum(1 for a, b in zip(teams, teams[1:]) if a != b) > 1:
                return True
        return False

    # 4. Calendar check inside the new rows.
    broken = [f for f, idx in groups.items() if alternates([(rows[i]["season"], rows[i]["date"], rows[i]["team"]) for i in idx])]
    if broken:
        raise SystemExit(f"Identidades incoherentes en el calendario: {broken[:10]}")

    # 5. Link to existing people.
    raw_to = defaultdict(set)
    by_display = defaultdict(set)
    ex_by_person = defaultdict(list)
    for _, comp, season, date, team, raw, pid, _name in ex_rows:
        raw_to[(comp, raw.strip())].add(pid)
        ex_by_person[pid].append((comp, season, date, team))
    for pid, name in ex_display.items():
        by_display[norm(name)].add(pid)
    person_of, links, refused = {}, {}, []
    for f, idx in sorted(groups.items()):
        comps = {COMP[rows[i]["league"]] for i in idx}
        pool = set()
        for i in idx:
            pool |= raw_to.get((COMP[rows[i]["league"]], rows[i]["name"]), set())
        base = f.split("@")[0]
        if not base.startswith("short:"):
            names = {base}
            t = base.split()
            if len(t) > 1:
                names.add(f"{t[0][0]} {' '.join(t[1:])}")
            for n in names:
                for pid in by_display.get(n, set()):
                    # Single-word display names only link inside a league the person already plays in.
                    if " " in base or any(c in comps for c, *_ in ex_by_person[pid]):
                        pool.add(pid)
        if len(pool) > 1:
            weight = {p: sum(1 for c, *_ in ex_by_person[p] if c in comps) for p in pool}
            top = max(weight.values())
            pool = {p for p, w in weight.items() if w == top} if top else pool
        pid = None
        if len(pool) == 1:
            cand = next(iter(pool))
            items = [(rows[i]["season"], rows[i]["date"], rows[i]["team"]) for i in idx]
            items += [(s, d, t) for _, s, d, t in ex_by_person[cand]]
            if alternates(items):
                refused.append((f, cand))
            else:
                pid = cand
                links[f] = cand
        if pid is None:
            pid = f"sc:{slug(base)}" if " " in base and not base.startswith("short:") else \
                f"sc:{base.split(':')[1]}:{slug(base.split(':', 2)[2])}" if base.startswith("short:") else \
                f"sc:{f.split('@')[1]}:{slug(base)}"
        for i in idx:
            person_of[i] = pid

    # Display names: existing name, else the most frequent full spelling, else "C. Immobile".
    display = {}
    spellings = defaultdict(Counter)
    for i, pid in person_of.items():
        if rows[i]["full"]:
            spellings[pid][rows[i]["full"].strip()] += 1
        elif basis[i] == "schoch_fullname":
            spellings[pid][rows[i]["name"]] += 1
    for i, pid in person_of.items():
        if pid in display:
            continue
        if pid in ex_display:
            display[pid] = ex_display[pid]
        elif spellings[pid]:
            display[pid] = sorted(spellings[pid].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        else:
            m = re.match(r"^(.+?)\s+([^\s.]{1,3})\.$", rows[i]["name"])
            display[pid] = f"{m.group(2)}. {m.group(1)}" if m else rows[i]["name"]
    return person_of, basis, display, links, refused


def render(rows, person_of, basis, display) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    for i, r in sorted(enumerate(rows), key=lambda kv: kv[1]["event_key"]):
        pid = person_of.get(i, "")
        w.writerow(dict(event_key=r["event_key"], person_id=pid, display_name=display.get(pid, ""),
                        basis=basis[i], full_name=r["full"] or "",
                        goals_row="" if r["goal_row"] is None else r["goal_row"]))
    return buf.getvalue()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    rows = league_rows()
    ex_rows, ex_display = existing_people({r["event_key"] for r in rows})
    person_of, basis, display, links, refused = resolve(rows, ex_rows, ex_display)
    text = render(rows, person_of, basis, display)
    people = set(person_of.values())
    summary = {
        "rows": len(rows), "with_person": len(person_of), "people": len(people),
        "linked_existing": len({p for p in people if not p.startswith("sc:")}),
        "new_people": len({p for p in people if p.startswith("sc:")}),
        "refused_links": refused, "basis": dict(Counter(basis.values())),
    }
    print(json.dumps(summary, ensure_ascii=False))
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            raise SystemExit("league_takers.csv no es reproducible")
        print("league_takers.csv reproducible")
        return
    OUT.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
