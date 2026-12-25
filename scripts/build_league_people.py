"""Build config/history/league_takers.csv: person records for the takers of the Schoch-only
league history (Premier League 2002-2017, Bundesliga, Serie A, Ligue 1; config/history/leagues.json),
config/history/league_person_merges.csv: records of one player joined afterwards,
and config/history/person_names.csv: full names for older records known by an initial or a surname.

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
     The scorers of that club in that season check the result: when exactly one of them has the
     surname and initial, a homonym takes his full name, and an inherited name with another first
     name gives way to his ("Werner T." at Augsburg is Tobias, not Timo).
  3. Across leagues, only the full name merges (Ibrahimović: Serie A, Ligue 1, Premier League).
     Single-word names (Diego, Nenê) never merge across leagues.
  4. Calendar check: one identity cannot play for two clubs in alternation within a season.
     Any violation stops the build.
  5. Existing records. An identity is attached to an existing person (LaLiga history, Premier
     League 2018-2025, Wyscout 2017/18) when the same league already uses that short name for exactly
     one person, or the display name equals the full name (or its "C. Immobile" form). With several
     candidates, the one with rows in the same league wins; a remaining tie creates a new record.
     A link that breaks the calendar check is refused. So is a link to a record whose Wyscout
     full name has another first name (James Rodríguez is not "J. Rodriguez", Jay).
  6. Duplicate records. Every record gets a full name from its own rows: the goal row, or the only
     scorer of that club and season with that surname and initial. Two records with the same full
     name (two words or more) are one player. Spelling variants and single-word names are only
     joined when listed in CONFIRMED_SAME, and DISTINCT keeps apart different players with the same
     name; both lists carry the club history that settles them. The joined record must pass the
     calendar check. The surviving id is the one that existed before the league history (OP, wy, en),
     or else the one with more rows; the retired id is published as former_ids.
     Where another source shows that the match file names the wrong player, the documented decision in
     config/history/outcome_decisions.csv (field_name = taker) gives the full name of the right one.
  7. Names. A Wyscout or BDFutbol record shown as "C. Immobile" or "Haaland" takes the full name of
     the scorers list when all its rows lead to the same one. LaLiga names (OP) are not touched.

Basis per row (column `basis`):
  goals_csv_fullname   the row's own goal row gives the full name
  schoch_fullname      the Schoch incident already carries a full name
  schoch_name_league   inherited from the same short name in the same league
  goals_csv_club_season  the only scorer of that club and season with that surname and initial
  schoch_name_only     no full name anywhere: the record is the short name
  correction           the match file names another player: decision with its source
  ambiguous_name       homonyms that cannot be told apart: no person

Usage:
  python3 scripts/build_league_people.py           # write the CSV
  python3 scripts/build_league_people.py --check   # regenerate in memory, require byte equality
"""
import argparse
import csv
import difflib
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

from pipeline.canonical import build_canonical_v2  # noqa: E402
from pipeline.v2_build import _goal_match  # noqa: E402
from pipeline.history import read_goals  # noqa: E402
from scripts.build_person_merges import calendar_conflict  # noqa: E402

RAW = ROOT / "data/raw"
CFG = ROOT / "config/history/leagues.json"
OUT = ROOT / "config/history/league_takers.csv"
DECISIONS = ROOT / "config/history/outcome_decisions.csv"
MERGES_OUT = ROOT / "config/history/league_person_merges.csv"
DB = ROOT / "data/open-penalty.sqlite"
COMP = {"en": "Premier League", "de": "Bundesliga", "it": "Serie A", "fr": "Ligue 1"}
NAMES_OUT = ROOT / "config/history/person_names.csv"
NAME_FIELDS = ["person_id", "display_name", "previous_name", "goals_row"]
MERGE_FIELDS = ["former_id", "person_id", "rule", "former_name", "name", "evidence"]
LETTERS = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ı": "i",
                         "ß": "ss", "æ": "ae", "Æ": "Ae", "ð": "d", "þ": "th"})

# Human decisions: (retired id, surviving id) -> club history in the archive that settles them.
CONFIRMED_SAME = {
    ("sc:it:kaka", "OP00177"): "Kaká: Milan 2005-09 y Real Madrid 2009-13, consecutivos",
    ("sc:it:ronaldinho", "OP00054"): "Ronaldinho: Barcelona 2003-08 y Milan 2008-10, consecutivos",
    ("sc:en:robinho", "OP00089"): "Robinho: Real Madrid 2005/06 y Manchester City 2008/09",
    ("sc:it:robinho", "OP00089"): "Robinho: Manchester City 2008/09 y Milan 2012/13",
    ("sc:fr:grafite", "sc:de:grafite"): "Grafite: Le Mans 2006/07 y Wolfsburg 2007-11, consecutivos",
    ("sc:de:ewerthon", "OP00092"): "Ewerthon: Borussia Dortmund 2003-05 y Real Zaragoza 2005-10, consecutivos",
    ("sc:it:jonathas", "OP00289"): "Jonathas: Torino 2012/13 y Elche 2014/15",
    ("sc:de:joselu", "OP00408"): "Joselu: Eintracht Frankfurt 2013/14, Hannover 96 2014/15 y Newcastle 2017/18",
    ("sc:fr:raphinha", "OP00489"): "Raphinha: Rennes 2019/20, Leeds 2021/22 y Barcelona desde 2022",
    ("sc:en:chicharito", "sc:de:chicharito"): "Chicharito Hernández: Manchester United 2011/12 y Bayer Leverkusen 2015-17",
    ("sc:de:amoroso", "OP00078"): "Márcio Amoroso: Borussia Dortmund 2003/04 y Málaga 2004/05, consecutivos",
    ("sc:it:amoroso", "OP00078"): "Márcio Amoroso: Málaga 2004/05 y Milan 2005/06",
    ("sc:it:beto", "en:bdf:25907"): "Beto: Udinese 2022/23 y Everton 2023/24, consecutivos",
    ("sc:fr:nene", "OP00086"): "Nenê: Espanyol 2008/09 y Monaco 2009/10, consecutivos",
    ("sc:szabolcz-huszti", "sc:szabolcs-huszti"): "Dos grafías de la misma fuente, mismo club (Hannover 96)",
    ("sc:christiano-doni", "sc:cristiano-doni"): "Dos grafías de la misma fuente, mismo club y temporada (Sampdoria 2003/04)",
    ("sc:andrew-johnson", "sc:andy-johnson"): "Dos grafías de la misma fuente, mismo club y temporada (Crystal Palace 2004/05)",
    ("sc:fr:juninho", "sc:juninho-pernambucano"): "Mismo club y temporada (Olympique Lyonnais 2007/08)",
    ("sc:alessandro-faiolhe-amantino-mancini", "sc:it:mancini"): "Mismo club y temporada (Roma 2005/06)",
    ("sc:alberto-costa", "OP00216"): "Alberto Facundo «Tino» Costa: Montpellier 2009/10 y Valencia 2011/12, consecutivos (Wikidata Q366556)",
    ("sc:daniel-osvaldo", "OP00200"): "Pablo Daniel Osvaldo: Espanyol 2010/11 y Roma 2012/13",
    ("sc:en:krkic-b", "OP00207"): "Bojan Krkić: Barcelona 2010/11 y Stoke City 2014-17",
    ("sc:fr:jese", "OP00341"): "Jesé Rodríguez: PSG y Las Palmas en 2016/17 (cesión en enero)",
    ("sc:en:soldado", "OP00166"): "Roberto Soldado: Valencia hasta 2012/13, Tottenham 2013-15, Villarreal 2016/17",
    ("sc:de:erdinc-m", "sc:mevlut-erdinc"): "Mevlüt Erdinç: Saint-Étienne 2014/15, Hannover 96 2015/16, Metz 2016/17",
    ("sc:it:kolo-muani-r", "sc:randal-kolo-muani"): "Randal Kolo Muani: PSG y Juventus en 2024/25 (cesión en enero)",
}
# Same published name, different players.
DISTINCT = {
    ("en:bdf:27706", "wy:player:116171"): "João Pedro Junqueira (Brighton) y João Pedro Galvão (Cagliari)",
}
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


def fold(s: str) -> str:
    """norm() that also spells ø, ł, đ, ß... in ASCII. norm() drops them and stays as is because ids depend on it."""
    return norm(s.translate(LETTERS))


def club_season_scorers() -> dict:
    """(league, season, club) -> {full name: goals_time CSV row of one goal}."""
    index = defaultdict(dict)
    for lg in json.loads(CFG.read_text(encoding="utf-8"))["leagues"]:
        club = {csv_name: lg["teams"][slug_] for slug_, csv_name in lg["goals_csv_names"].items()}
        with (RAW / lg["goals"]["schoch"]).open(encoding="utf-8", newline="") as f:
            for i, g in enumerate(csv.DictReader(f)):
                # Clubs promoted after 2017 (Premier League) are not in leagues.json: same name in both.
                team = club.get(g["scoring_team"], g["scoring_team"])
                season = f"{g['season'][:4]}/{g['season'][-2:]}"
                index[(lg["key"], season, team)].setdefault(g["scoring_player"].strip(), i)
    return index


def only_scorer(scorers, league, season, team, name):
    """(full name, goal row) of the only scorer of that club and season with this surname and initial."""
    sp = short_parts(name.translate(LETTERS))
    hits = {fold(full): (full, row) for full, row in reversed(scorers.get((league, season, team), {}).items())
            if sp in short_forms(fold(full))} if sp else {}
    return next(iter(hits.values())) if len(hits) == 1 else None


def same_first_name(first: str, full_name: list) -> bool:
    """The first name, a short form of it (Max / Maximilian) or another spelling (Serhou / Sehrou) is there."""
    return any(w.startswith(first) or (len(w) > 1 and first.startswith(w))
               or difflib.SequenceMatcher(None, first, w).ratio() >= 0.75 for w in full_name)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")


def league_rows():
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    with DECISIONS.open(encoding="utf-8", newline="") as f:
        right = {r["event_key"]: r["decided_value"] for r in csv.DictReader(f) if r["field_name"] == "taker"}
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
                    decided = right.pop(f"{key}:{season}:{gidx}:{inc_idx}", None)
                    if not decided and "home_score" in inc and game["home"] in names and game["away"] in names:
                        hit = _goal_match(goals, game, names, inc)
                        if hit is not None:
                            label = f"{names[game['home']]} vs. {names[game['away']]} {game['GH']}:{game['GA']}"
                            full = next(r["scoring_player"] for i, r in goals[(game["date"], label, names[game[inc["team"]]])] if i == hit)
                            goal_row = hit
                    rows.append(dict(
                        event_key=f"{key}:{season}:{gidx}:{inc_idx}", league=key, season=season,
                        date=game["date"], team=lg["teams"][game[inc["team"]]],
                        name=decided or inc["player_name"].strip(), full=full, goal_row=goal_row, decided=bool(decided),
                    ))
    right = {k for k in right if not k.startswith("es:")}  # those of LaLiga are applied by pipeline/v2_build.py
    if right:
        raise SystemExit(f"Decisiones sobre lanzadores que no existen: {sorted(right)}")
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
            full_names = {pid: norm(full).split() for pid, full in db.execute(
                "SELECT v.person_id, p.full_name FROM v2_people v JOIN players p ON p.id = v.wyscout_id")}
    rows = [r for r in data if r[0] not in league_keys]
    display = {pid: name for *_, pid, name in rows}
    return rows, display, full_names


def resolve(rows, scorers, ex_rows, ex_display, ex_full, ex_names):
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
    for i, r in enumerate(rows):
        if basis[i] not in ("schoch_name_only", "ambiguous_name", "schoch_name_league"):
            continue
        hit = only_scorer(scorers, r["league"], r["season"], r["team"], r["name"])
        if hit is None:
            continue
        if basis[i] == "schoch_name_league":
            if norm(hit[0])[:3] == ident[i][:3]:
                continue
            ident[i] = norm(hit[0])
        elif basis[i] == "ambiguous_name":
            ident[i] = norm(hit[0])
        # A record known only by its short name keeps its id here; step 6 uses the full name.
        basis[i], r["full"], r["goal_row"] = "goals_csv_club_season", *hit
    for i, r in enumerate(rows):
        if r["decided"]:
            basis[i] = "correction"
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
            for pid in sorted(pool):
                if (len(t) > 1 and pid in ex_full and base not in {norm(n) for n in ex_names[pid]}
                        and not same_first_name(t[0], ex_full[pid])):
                    refused.append((f, pid, "otro nombre de pila"))
                    pool.discard(pid)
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
                refused.append((f, cand, "calendario"))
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
        elif basis[i] in ("schoch_fullname", "correction"):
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


def names_from_scorers(ex_rows, scorers):
    """Full names of existing people: {person: names} and, for those in the scorers list, {person: {name: goal row}}."""
    league_of = {comp: key for key, comp in COMP.items()}
    names, listed = defaultdict(set), defaultdict(dict)
    for _, comp, season, _date, team, raw, pid, _name in ex_rows:
        if comp not in league_of:
            continue
        if short_parts(raw):
            hit = only_scorer(scorers, league_of[comp], season, team, raw.strip())
        else:  # the match file already has the full name; the list may order or accent it better
            club = scorers.get((league_of[comp], season, team), {})
            hit = next(((n, row) for n, row in club.items() if set(fold(n).split()) == set(fold(raw).split())), None)
            if " " in fold(raw):
                names[pid].add(raw.strip())
        if hit:
            names[pid].add(hit[0])
            listed[pid].setdefault(*hit)
    return names, listed


def full_names(ex_display, listed) -> dict:
    """Step 7. {person: (full name, goal row)}"""
    out = {}
    for pid, name in ex_display.items():
        w = fold(name).split()
        found = {fold(n) for n in listed.get(pid, {})}
        if pid.startswith(("wy:", "en:")) and (len(w) == 1 or len(w[0]) == 1) and len(found) == 1 and " " in min(found):
            out[pid] = min(listed[pid].items(), key=lambda kv: (kv[0].isascii(), kv[1]))
    return out


def merge_records(rows, person_of, display, ex_rows, ex_display, ex_names):
    """Step 6. {retired id: (surviving id, rule, evidence)} for records of the same player."""
    names, history = defaultdict(set), defaultdict(list)
    for pid, ns in ex_names.items():
        names[pid] = {fold(n) for n in ns}
    for i, pid in person_of.items():
        r = rows[i]
        history[pid].append((r["season"], r["date"], r["team"]))
        if r["full"]:
            names[pid].add(fold(r["full"]))
    for _, _comp, season, date, team, _raw, pid, _name in ex_rows:
        history[pid].append((season, date, team))
    for pid, name in {**ex_display, **display}.items():
        n = fold(name)
        if " " in n and len(n.split()[0]) > 1:
            names[pid].add(n)
    by_name = defaultdict(set)
    for pid, ns in names.items():
        for n in ns:
            if " " in n:
                by_name[n].add(pid)
    distinct = {p for pair in DISTINCT for p in pair}
    joined = {}
    for name, pids in sorted(by_name.items()):
        pids = sorted(pids - distinct, key=lambda p: (p.startswith("sc:"), -len(history[p]), p))
        for old in pids[1:]:
            if not old.startswith("sc:"):
                raise SystemExit(f"Dos fichas anteriores con el mismo nombre completo ({name}): {pids}")
            if joined.setdefault(old, (pids[0], "same_full_name", name))[0] != pids[0]:
                raise SystemExit(f"Fusión ambigua: {old} -> {joined[old][0]} o {pids[0]}")
    for (old, new), note in CONFIRMED_SAME.items():
        if old not in history or new not in history or not old.startswith("sc:"):
            raise SystemExit(f"CONFIRMED_SAME: fichas inexistentes {old}, {new}")
        joined.setdefault(old, (new, "confirmed", note))
    final = {}
    for old, (new, rule, note) in joined.items():
        while new in joined:
            new = joined[new][0]
        final[old] = (new, rule, note)
    members = defaultdict(list)
    for old, (new, *_) in final.items():
        members[new].append(old)
    for new, olds in members.items():
        conflict = calendar_conflict([x for p in (new, *olds) for x in history[p]])
        if conflict:
            raise SystemExit(f"Fusión incoherente en el calendario: {new} + {olds}: {conflict}")
    return final


def render_table(fields, records) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(fields)
    w.writerows(records)
    return buf.getvalue()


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
    ex_rows, ex_display, ex_full = existing_people({r["event_key"] for r in rows})
    scorers = club_season_scorers()
    ex_names, listed = names_from_scorers(ex_rows, scorers)
    person_of, basis, display, links, refused = resolve(rows, scorers, ex_rows, ex_display, ex_full, ex_names)
    merges = merge_records(rows, person_of, display, ex_rows, ex_display, ex_names)
    old_names = {old: display[old] for old in merges}
    person_of = {i: merges[pid][0] if pid in merges else pid for i, pid in person_of.items()}
    display.update({new: ex_display[new] for new, *_ in merges.values() if new in ex_display})
    renamed = full_names(ex_display, listed)
    display.update({pid: name for pid, (name, _) in renamed.items() if pid in display})
    text = render(rows, person_of, basis, display)
    outputs = {
        OUT: text,
        MERGES_OUT: render_table(MERGE_FIELDS, [
            [old, new, rule, old_names[old], display.get(new, ex_display.get(new)), note]
            for old, (new, rule, note) in sorted(merges.items())]),
        NAMES_OUT: render_table(NAME_FIELDS, [
            [pid, name, ex_display[pid], row] for pid, (name, row) in sorted(renamed.items())]),
    }
    people = set(person_of.values())
    summary = {
        "rows": len(rows), "with_person": len(person_of), "people": len(people),
        "linked_existing": len({p for p in people if not p.startswith("sc:")}),
        "new_people": len({p for p in people if p.startswith("sc:")}),
        "merged_records": dict(Counter(rule for _, rule, _ in merges.values())),
        "full_names": len(renamed), "refused_links": refused, "basis": dict(Counter(basis.values())),
    }
    print(json.dumps(summary, ensure_ascii=False))
    if args.check:
        for path, content in outputs.items():
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"{path.name} no es reproducible")
        print("Reproducibles:", ", ".join(p.name for p in outputs))
        return
    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
