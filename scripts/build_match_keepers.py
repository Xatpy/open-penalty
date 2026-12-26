"""Build config/history/match_keepers_*.csv: who was in goal at each league penalty, from public line-ups.

Three public datasets give the line-ups of the league matches. One CSV per dataset, so that each can be
allowed or withdrawn by itself:
  transfermarkt  2013/14 on, with the position and an id of every player;
  espn           the line-ups shown by ESPN, up to 2021/22, names only;
  11footy        2001/02 on, with an id and the position of every player and the minute of the changes.

Who was in goal. The match is tied by clubs, score and day (give or take one). The club names of each
dataset are learnt from the matches themselves: the club of ours that shares most dates and scores. The
goalkeeper is the one of the starting line-up, unless the match file of our base (Schoch), which logs
substitutions and red cards with their minute, says that he had left before the penalty. Then it is the
one who came in, if he is a known goalkeeper of that club. Nothing is written when it cannot be told:
  * the goalkeeper was replaced in the same minute as the penalty, without a red card before;
  * he was sent off and no goalkeeper came in, or the one who came in is not a known goalkeeper;
  * a goalkeeper came in for someone else;
  * the line-up is not reliable (someone who usually plays elsewhere in that club listed in goal);
  * 11footy has the starter leaving before the penalty and our base does not log it.

Who he is. The same player is recognised across datasets because they put him in goal in the same
matches. An existing record is his when it is in goal in those matches too. A taker with the same full
name and club is the same person (Hans-Jörg Butt). Otherwise he gets a new record, gk:full-name. CONFIRMED
holds the human decisions. No record may play for two clubs in alternation within a season.

The rows also cover the penalties whose goalkeeper was already known: they only serve to compare
(tests/test_match_keepers.py keeps the figures).

Usage:
  python3 scripts/build_match_keepers.py           # read data/raw/zones/*.zip and write the CSVs
  python3 scripts/build_match_keepers.py --check   # what can be proved without the archives; with
                                                   # them, byte equality
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import re
import sqlite3
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.canonical import build_canonical_v2  # noqa: E402
from pipeline.keepers import MatchClock  # noqa: E402
from pipeline.match_keepers import DECISIONS, keeper_of, load_match_keepers  # noqa: E402
from pipeline.recent import load_recent  # noqa: E402
from scripts import build_shot_zones as zones  # noqa: E402
from scripts.build_league_people import fold  # noqa: E402
from scripts.build_person_merges import calendar_conflict  # noqa: E402

HISTORY = ROOT / "config/history"
KEY = {"LaLiga": "es", "Premier League": "en", "Bundesliga": "de", "Serie A": "it", "Ligue 1": "fr"}
FIELDS = ["event_key", "source_match_id", "source_player_id", "source_player", "role", "person_id", "evidence_url"]
PEOPLE = "match_keeper_people.csv"
PEOPLE_FIELDS = ["person_id", "display_name", "previous_name", "former_id", "note"]
# CSV name: (archive, Kaggle dataset, version, SHA-256 of the archive)
DATASETS = {
    "match_keepers_transfermarkt.csv": (
        "tm.zip", "davidcariboo/player-scores", 679,
        "5971ec002b9d7b3e99358ed28b0518e7f384549db53075efc273cc57f7dacdf1"),
    "match_keepers_espn.csv": zones.DATASETS["shot_zones_espn_european.csv"],
    "match_keepers_11footy.csv": ("11footy", "fm-devlab/11footy-dataset", "11footy-2026-11-10", None),
}
# The files of that release, all in the same folder.
FOOTY_CSV = "match_keepers_11footy.csv"
FOOTY = {
    "spain.la-liga": "fec44a4ae8114758dbae3b8ab48ea3a935b4237fa49b76cb8416d304225ad190",
    "england.premier-league": "1611ac251fbb98f1abe4ea1a4e7b5f8dcd77906f7a6c1b57f62108d7b1c08d7f",
    "germany.bundesliga": "e22ea9b5e6ad57adf9c1f2a578dec0522430e4c23f219a10840812b2a6efb70f",
    "italy.serie-a": "58f473c1eba5bd7c291a6380dadd3aba8ae67a47d17b92828e6f9b5a3b50b0c6",
    "france.ligue-1": "8b6560f4c91b97eadb9c7e84068e060520be0337c735826b1adf8789ef057281",
    "players": "0dc2de647cf946216189c7e6e0e00d17fa025a0b93b4806d60f185df79028e68",
}
# Human decisions.
# Player of a dataset -> (existing record, what settles it).
CONFIRMED = {
    ("match_keepers_transfermarkt.csv", "207834"): ("OP00517", "Yassine Bounou, «Bono»: Girona 2016-2020 y Sevilla desde 2019 (https://en.wikipedia.org/wiki/Yassine_Bounou)"),
    ("match_keepers_transfermarkt.csv", "40792"): ("sc:de:riemann-m", "Manuel Riemann, portero del Bochum desde 2015, falló un penalti con el Bochum en 2021/22 (https://www.wikidata.org/wiki/Q1521799)"),
    ("match_keepers_transfermarkt.csv", "631693"): ("OP00573", "Jesús Owono: el suplente documentado del Valencia-Alavés de 2024/25"),
    ("match_keepers_transfermarkt.csv", "363541"): ("OP00597", "Samu Pérez: el suplente documentado del Valladolid en 2019/20"),
    ("match_keepers_espn.csv", "Roberto @ Real Zaragoza"): ("OP00593", "Roberto Jiménez: Zaragoza en 2010 y 2011-2013, Málaga 2017-2018 y Valladolid desde 2020 (https://en.wikipedia.org/wiki/Roberto_Jiménez_(footballer,_born_1986))"),
}
# Two records of one player: (retired id, surviving id) -> what settles it.
CONFIRMED_SAME = {
    ("wy:player:7848", "en:bdf:84032"): "Damián Emiliano «Dibu» Martínez: Getafe 2017/18, Arsenal 2019/20 y Aston Villa desde 2020/21",
}
# Records that this script published and now belong to an older one: surviving id -> retired id.
RETIRED = {"sc:de:riemann-m": "gk:manuel-riemann"}
# One player in several clubs under a single name, which no rule joins -> his club history.
ONE_PLAYER = {
    ("Esteban @ Sevilla", "Esteban @ Celta Vigo", "33731"): "Esteban Andrés Suárez: Sevilla 2003-2005, Celta 2005-2008 y Almería 2008-2014 (https://en.wikipedia.org/wiki/Esteban_(footballer))",
    ("Armando @ Cádiz", "Armando @ Athletic Bilbao"): "Armando Ribeiro: Cádiz 1999-2008 y Athletic desde enero de 2008 (https://en.wikipedia.org/wiki/Armando_Ribeiro)",
    ("César @ Real Zaragoza", "César @ Valencia"): "César Sánchez: Zaragoza 2005-2008 y Valencia 2009-2011 (https://en.wikipedia.org/wiki/César_Sánchez)",
    ("Júlio César @ Queens Park Rangers", "4137"): "Júlio César Soares Espíndola: Inter 2005-2012 y Queens Park Rangers 2012-13 (https://www.wikidata.org/wiki/Q182459)",
    ("Rubinho @ Genoa", "42702"): "Rubinho: Genoa 2006-2009, Palermo 2009-2011 y Genoa 2017 (https://en.wikipedia.org/wiki/Rubinho_(footballer))",
}
# Two goalkeepers with one full name (Inter and Granada, both in 2011/12): the name alone does not join them.
NAMESAKES = {"Júlio César"}
# Penalties left empty: only ESPN gives the goalkeeper and another public line-up of that match names someone else.
DOUBTFUL = {
    "es:2008/09:371:c68",  # Esteban or Diego Alves (Almería)
    "es:2010/11:153:11",  # Jordi Codina or Óscar Ustari (Getafe)
    "es:2010/11:326:c64",  # Francesc Arnau or Rubén (Málaga)
    "fr:2007/08:8:c45",  # Stéphane Cassard, replaced in added time of that half (Strasbourg)
}
# Three clubs in one season, one after the other, with one id in 11footy: Southampton, Liverpool (January) and Wolves.
THREE_CLUBS = {"gk:paul-jones": "2003/04"}
# Outfield players that ESPN lists in goal in 2003/04 (11footy has the goalkeeper of those matches).
NOT_KEEPERS = {"Michael Delura", "Lukas Sinkiebicz", "Winfried Sanou"}
# Two ids of 11footy for one player, with two spellings of his name.
FOOTY_SAME = {
    ("32938", "33540"): "Jérémie Janot (https://www.wikidata.org/wiki/Q703606)",
    ("33252", "33816"): "Christophe Marichez (https://www.wikidata.org/wiki/Q2966381)",
    ("38358", "39642"): "Doni: Roma 2005-2011 (https://www.wikidata.org/wiki/Q223229)",
    ("3573", "4481"): "Juan Pablo Colinas: Alavés 2002-2005 (https://www.wikidata.org/wiki/Q2531218)",
    ("34698", "35829"): "Ricardo López Felipe: Valladolid, Racing 2003-04 y Osasuna 2005-2012 (https://www.wikidata.org/wiki/Q442911)",
    ("39434", "39724"): "Dimitrios Eleftheropoulos: Ascoli 2006-07 y Siena 2007-2009 (https://www.wikidata.org/wiki/Q537688)",
}
# Names that a source writes without accents, in another order or by a nickname (Wikidata id of the player).
SPELLING = {
    "César Sanchez": "César Sánchez",
    "Adriano Zancope": "Adriano Zancopè",  # Q3605790
    "Cesar Lainez": "César Láinez",  # Q2475224
    "Christopher Marichez": "Christophe Marichez",  # Q2966381
    "Diego Saja": "Sebastián Saja",  # Q672864, Brescia 2003
    "Enrique Kike": "Kike Burgos",  # Q2398131, Alavés 1998-2002
    "Fabian Carini": "Fabián Carini",  # Q430729
    "Garcia Orlando Quintana": "Orlando Quintana",
    "German Burgos": "Germán Burgos",
    "Ignacio Nacho Gonzalez": "Nacho González",  # Las Palmas 2001/02: the goalkeeper who took its penalties (OP00023)
    "Jose Ceballos": "José Ceballos",
    "Juan Carlos Unzue": "Juan Carlos Unzué",
    "Garcia Juanmi": "Juanmi García",  # Q3392804, Zaragoza 1994-2002 and Murcia 2003-2007
    "Javier Sanchez Broto": "Javier Sánchez Broto",  # Q2471319
    "Jeremy Janot": "Jérémie Janot",  # Q703606
    "Julio César De León": "Júlio César",  # Q182459: 11footy gives the goalkeeper of Inter the name of a midfielder
    "Juan Manuel Juanma": "Juanma Barrero",  # Q2196257, Atlético 2003-04
    "Recber Rustu": "Rüştü Reçber",  # Q201900
    "Sebastien Frey": "Sébastien Frey",  # Q311108
    "Sebastian Cejas": "Sebastián Cejas",  # Q711672
    "Sistachs Toni Jimenez": "Toni Jiménez",  # Q2144303, Espanyol
    "Stephane Cassard": "Stéphane Cassard",  # Q3501660
    "Stephane Porato": "Stéphane Porato",  # Q929226
    "Theofanis Katergiannakis": "Fanis Katergiannakis",  # Q2469197
    "Zeljko Kalac": "Željko Kalac",
}
# Published records known by one word that now can say who they are. The id does not change.
FULL_NAME = {
    "gk:alberto": "Alberto López",  # Real Sociedad; 11footy: Alberto López Fernández
    "gk:armando": "Armando Ribeiro",  # Q678786
    "gk:ali-al-habsi": "Ali Al-Habsi",
    "gk:apoula-edima-edel": "Apoula Edima Edel",
    "gk:casto-espinosa": "Casto Espinosa",
    "gk:cesar-sanchez": "César Sánchez",
    "gk:elinton-andrade": "Elinton Andrade",
    "gk:jody-viviani": "Jody Viviani",
    "gk:elia": "Juantxo Elía",  # Q360166, Osasuna 2002-2008
    "gk:jacobo": "Jacobo Sanz",  # Q2267771, Getafe 2008-09
    "gk:jorquera": "Albert Jorquera",  # Q313687
    "gk:ricardo-2005": "Ricardo López Felipe",  # Q442911, Osasuna 2005-2012
    "gk:ricardo-2007": "Ricardo Pereira",  # Q492484, Betis 2007-2011
}
# Published ids do not change, even if the spelling that gave them came from a source that is no longer used.
PUBLISHED = {
    "gk:andrade": "gk:elinton-andrade",
    "gk:casto": "gk:casto-espinosa",
    "gk:cesar": "gk:cesar-sanchez",
    "gk:dimitris-eleftheropoulos": "gk:dimitrios-eleftheropoulos",
    "gk:francesc-arnau": "gk:francesco-arnau",
    "gk:frederic-lohe": "gk:fredric-lohe",
    "gk:jodi-viviani": "gk:jody-viviani",
    "gk:juan-calatayud": "gk:juan-jesus-calatayud",
    "gk:julio-cesar-2012": "gk:julio-cesar-2008",
    "gk:leo-franco": "gk:leonardo-franco",
    "gk:pablo-alcolea": "gk:pablo-alcolea-guerrero",
    "gk:sebastien-frey": "gk:sebastian-frey",
    "gk:sergio-aragoneses": "gk:sergio-aragones",
    "gk:yohann-thuram-ulien": "gk:yohan-thuram-ulien",
}


# ---------- reading: every dataset as the same kind of match ----------
# dict(league, match, date, home, away, score, url, starter={side: (id, name) or None}, bench={side: [(id, name)]})

def read_transfermarkt(z):
    league = {"ES1": "es", "GB1": "en", "L1": "de", "IT1": "it", "FR1": "fr"}
    games = {g["game_id"]: g for g in zones.table(z, "games.csv") if g["competition_id"] in league}
    starter, bench = defaultdict(list), defaultdict(list)
    with z.open("game_lineups.csv") as raw:
        text = io.TextIOWrapper(raw, encoding="utf-8")
        header = next(csv.reader([next(text)]))
        for r in csv.reader(line for line in text if "Goalkeeper" in line):
            r = dict(zip(header, r))
            if r["game_id"] in games:
                (starter if r["type"] == "starting_lineup" else bench)[r["game_id"], r["club_id"]].append(
                    (r["player_id"], r["player_name"].strip()))
    for gid, g in games.items():
        side = {s: (gid, g[f"{s}_club_id"]) for s in ("home", "away")}
        yield dict(league=league[g["competition_id"]], match=gid, date=g["date"], home=g["home_club_name"] or g["home_club_id"],
                   away=g["away_club_name"] or g["away_club_id"], score=(g["home_club_goals"], g["away_club_goals"]), url=g["url"],
                   starter={s: starter[k][0] if len(starter[k]) == 1 else None for s, k in side.items()},
                   bench={s: bench[k] for s, k in side.items()})


def words(name: str) -> list:
    """Also "Schaefer" and "Schäfer" are one word."""
    return [re.sub(r"(?<=[aou])e", "", w) for w in zones.words(name)]


def read_espn(z):
    league = {"English Premier League": "en", "Spanish La Liga": "es", "German Bundesliga": "de", "Italian Serie A": "it",
              "French Ligue 1": "fr"}
    matches = [m for m in zones.table(z, "matches.csv") if m["League"] in league]
    place = defaultdict(Counter)  # {(name, club): how often in goal or elsewhere}
    for m in matches:
        for s in ("home", "away"):
            for k in range(1, 12):
                place[zones.repair(m[f"{s}_starting_{k}"]).strip(), m[s]][k == 1] += 1
    for m in matches:
        try:
            weekday, day = m["date"].split(", ")
        except ValueError:
            continue
        for year in (int(m["year"][:4]), int(m["year"][:4]) + 1):
            try:
                date = dt.datetime.strptime(f"{day} {year}", "%B %d %Y").date()
            except ValueError:
                continue
            if date.strftime("%A") == weekday:
                break
        else:
            continue
        starter = {}
        for s in ("home", "away"):
            name = zones.repair(m[f"{s}_starting_1"]).strip()
            seen = place[name, m[s]]
            starter[s] = (f"{name} @ {m[s]}", name) if name and name not in NOT_KEEPERS and seen[True] > seen[False] else None
        yield dict(league=league[m["League"]], match=m["id"], date=date.isoformat(), home=m["home"], away=m["away"],
                   score=(m["home_score"], m["away_score"]), url=zones.ESPN.replace("commentary", "match") + m["id"],
                   starter=starter, bench={"home": [], "away": []})


def read_11footy(folder):
    league = dict(zip(FOOTY, ("es", "en", "de", "it", "fr")))
    with zipfile.ZipFile(folder / "players.csv.zip") as z:
        called = {p["player_id"]: " ".join(p["name"].split()) for p in zones.table(z, "players.csv") if p["usual_position_group"] == "goalkeeper"}
    broken, found = set(), []
    for part, key in league.items():
        with zipfile.ZipFile(folder / f"{part}.csv.zip") as z:
            teams = {t["team_id"]: t["name"] for t in zones.table(z, "teams.csv")}
            keepers, place, club = defaultdict(list), defaultdict(Counter), {}
            for r in zones.table(z, "match_players.csv"):
                if called.get(r["player_id"]) and r["position_group"]:
                    place[r["player_id"]][r["position_group"] == "goalkeeper"] += 1
                    if r["position_group"] == "goalkeeper":
                        if club.setdefault((r["match_id"], r["player_id"]), r["team_id"]) != r["team_id"]:
                            broken.add(r["player_id"])  # an id that stands for several goalkeepers ("Fausto Rossini")
                        keepers[r["match_id"], r["team_id"]].append(r)
            for m in zones.table(z, "matches.csv"):
                if m["status"] != "played":
                    continue
                starter, bench, left = {}, {}, {}
                for side in ("home", "away"):
                    here = [r for r in keepers[m["match_id"], m[f"{side}_team_id"]] if place[r["player_id"]][True] > place[r["player_id"]][False]]
                    first = [r for r in here if r["started"] == "1"]
                    starter[side] = (first[0]["player_id"], called[first[0]["player_id"]]) if len(first) == 1 else None
                    left[side] = int(first[0]["minute_off"]) if len(first) == 1 and first[0]["minute_off"] else None
                    bench[side] = [(r["player_id"], called[r["player_id"]]) for r in here if r["started"] != "1"]
                found.append(dict(league=key, match=m["match_id"], date=m["local_date"], home=teams[m["home_team_id"]], away=teams[m["away_team_id"]],
                           score=(m["home_goals"], m["away_goals"]), url="https://github.com/fm-devlab/11footy-dataset",
                           starter=starter, bench=bench, left=left))
    for m in found:
        m["starter"] = {s: k if k and k[0] not in broken else None for s, k in m["starter"].items()}
        m["bench"] = {s: [k for k in b if k[0] not in broken] for s, b in m["bench"].items()}
    return found


READERS = dict(zip(DATASETS, (read_transfermarkt, read_espn, read_11footy)))


# ---------- our side ----------

def load_archive() -> tuple:
    """(penalties, {person_id: name}, matches of 2017/18) of the model without what this script adds."""
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "v2.sqlite"
        with closing(sqlite3.connect(f"{zones.DB.resolve().as_uri()}?mode=ro", uri=True)) as src, \
                closing(sqlite3.connect(staged)) as dst:
            src.backup(dst)
        with closing(sqlite3.connect(staged)) as db:
            build_canonical_v2(db, root=ROOT, match_keepers=False)
            cols = ("event_key", "competition", "season", "local_date", "home", "away", "team", "defending_team", "clock", "taker_person_id",
                    "keeper_person_id", "keeper", "keeper_method")
            rows = [dict(zip(cols, r)) for r in db.execute(f"SELECT {','.join(cols)} FROM v2_attempts_view ORDER BY event_key")]
            names = dict(db.execute("SELECT person_id, display_name FROM v2_people"))
            league = {"LaLiga": "es", "Premier League": "en", "Bundesliga": "de", "Serie A": "it", "Ligue 1": "fr"}
            wyscout = {(date, home, away): (league[comp], 2017, (gh, ga), []) for date, home, away, gh, ga, comp in db.execute("""
                SELECT f.local_date, h.canonical_name, a.canonical_name, f.home_goals, f.away_goals, c.name
                FROM v2_fixtures f JOIN v2_editions e USING(edition_id) JOIN v2_competitions c USING(competition_id)
                JOIN v2_teams h ON h.team_id = f.home_team_id JOIN v2_teams a ON a.team_id = f.away_team_id
                WHERE e.season = '2017/18'""") if comp in league}
    return rows, names, wyscout


def load_incidents() -> dict:
    """{(date, home, away): (league, season, score, incidents)} of every league match of the base."""
    found = {}
    cfg = {n: json.loads((HISTORY / f"{n}.json").read_text(encoding="utf-8")) for n in ("spain", "england", "leagues")}
    groups = [("es", cfg["spain"]["teams"], cfg["spain"]["seasons"]), ("en", cfg["england"]["teams"], cfg["england"]["seasons"])]
    groups += [(lg["key"], lg["teams"], lg["seasons"]) for lg in cfg["leagues"]["leagues"]]
    for key, teams, seasons in groups:
        for spec in seasons:
            skip = {g["game_idx"] for g in spec.get("excluded_games", [])}
            for i, g in enumerate(json.loads((ROOT / "data/raw" / spec["schoch"]).read_text(encoding="utf-8"))):
                if i not in skip:
                    found[g["date"], teams[g["home"]], teams[g["away"]]] = (
                        key, spec["year"], (g["GH"], g["GA"]), g["incident"]["incidents"])
    for m in load_recent(ROOT):
        found[m["date"], m["home"], m["away"]] = m["league"], m["year"], m["score"], m["incidents"]
    return found


def tie(matches: list, fixtures: dict) -> dict:
    """{(date, home, away) of ours: match of the dataset}, learning which club is which."""
    by_day = defaultdict(list)
    for (date, home, away), (league, _, score, _) in fixtures.items():
        by_day[league, date].append((home, away, tuple(map(str, score))))

    def near(m):
        day = dt.date.fromisoformat(m["date"])
        for k in (0, -1, 1):
            date = (day + dt.timedelta(k)).isoformat()
            for home, away, score in by_day[m["league"], date]:
                if score == m["score"]:
                    yield abs(k), date, home, away

    votes = defaultdict(Counter)
    for m in matches:
        for _, _, home, away in near(m):
            votes[m["league"], m["home"]][home] += 1
            votes[m["league"], m["away"]][away] += 1
    club = {}
    for k, seen in votes.items():
        (best, n), (_, second) = (seen.most_common(2) + [(None, 0)])[:2]
        if n > 2 * second or zones.club_score(k[1], best) == 2:
            club[k] = best
    tied = {}
    for m in matches:
        found = [x for x in near(m) if x[2] == club.get((m["league"], m["home"])) and x[3] == club.get((m["league"], m["away"]))]
        if found:
            _, *key = min(found)
            tied.setdefault(tuple(key), m)
    return tied


# ---------- who was in goal ----------

PARTICLES = {"da", "de", "del", "den", "der", "di", "do", "dos", "el", "la", "le", "van"}
SWAPPED = 3  # minutes: some matches log the new goalkeeper before the red card that brought him in


def is_short_for(short: str, full: str, first: bool = False) -> bool:
    """"Bajza P." and "Pavol Bajza". "De Rossi D." is not "Morgan De Sanctis", nor "Diego Godin" "Diego López".

    "Kameni I. C." is Carlos Kameni; with `first`, only the first initial counts ("Lopez R. A.", López Rekarte)."""
    m = re.match(r"^(.+?)\s+((?:[^\s.]{1,3}\.\s*)+)$", short.strip())
    surname, initials = (m[1], [words(i + "a")[0][0] for i in re.findall(r"[^\s.]+", m[2])[:1 if first else None]]) if m else (short, [])
    ours, full = [w for w in words(surname) if w not in PARTICLES], [w for w in words(full) if w not in PARTICLES]
    common = set(ours) & set(full)
    if not common or len(full) == 1:
        return bool(common)
    if initials:
        return any(w.startswith(i) for i in initials for w in set(full) - common)
    return len(common) > 1 or len(ours) == 1 or ours[-1] == full[-1] and ours[0][0] == full[0][0]


def in_goal(incidents: list, side: str, label: str, starter: tuple, known: list, who=lambda k: k[0]) -> tuple:
    """(goalkeeper, role) at the minute of the penalty, or (None, why not). `who` tells if two ids are one player."""
    def at(text):
        c = MatchClock.from_label(text)
        return c.base_minute, c.added_minute

    now, keeper, role, sent_off, dismissed = at(label), starter, "starter", False, False
    events = []
    for inc in incidents:
        if inc["team"] != side or not inc.get("minute"):
            continue
        kind = inc["incident_type"]
        if kind == "Red Card" and inc.get("player_name"):
            events.append((at(inc["minute"]), 0, inc["player_name"], None))
        elif kind == "Substitution":
            events.append((at(inc["minute"]), 1, inc.get("player_out"), inc.get("player_in")))
        elif kind == "Substitution - Out":  # the pair comes in two lines and the other one is not tied to it
            events.append((at(inc["minute"]), 1, inc.get("player_name"), None))
    for when, kind, out, came in sorted(events, key=lambda e: e[:2]):
        if when > now and not (sent_off and when[0] - now[0] <= 2):
            break
        if kind == 0:
            sent_off = sent_off or is_short_for(out, keeper[1])
            continue
        found = {k for k in known if came and k != keeper and is_short_for(came, k[1])}
        gone = bool(out) and is_short_for(out, keeper[1], first=not found)
        if not gone and not sent_off:
            if found and not is_short_for(came, keeper[1]):
                if not any(k == 0 and is_short_for(name, keeper[1]) and 0 <= t[0] - when[0] <= SWAPPED and t <= now for t, k, name, _ in events):
                    return None, "cambio dudoso"
                gone, dismissed = True, True
            else:
                continue
        if sent_off and not found:
            continue  # another change; the goalkeeper may come in later
        if when == now and not sent_off and not dismissed and now != (46, 0):
            return None, "cambio en el mismo minuto"
        if len({fold(k[1]) for k in found}) != 1 and len({who(k) for k in found}) != 1:
            return None, "suplente sin identificar"
        keeper, role, sent_off = min(found, key=lambda k: (k[0][0] != starter[0][0], k)), "substitute", False  # better, of the same dataset
    return (None, "expulsado sin suplente") if sent_off else (keeper, role)


# ---------- who he is ----------

class Groups:
    def __init__(self):
        self.up = {}

    def find(self, x):
        self.up.setdefault(x, x)
        while self.up[x] != x:
            x = self.up[x]
        return x

    def join(self, a, b):
        a, b = sorted((self.find(a), self.find(b)))
        self.up[b] = a


def same_name(a: str, b: str) -> bool:
    a, b = words(a), words(b)
    return bool(set(a) & set(b)) or any(x[:5] == y[:5] for x in a for y in b if min(len(x), len(y)) >= 5)


def with_accents(name: str, others: list) -> str:
    """The spelling of each word that keeps its accents, when another source has it: "Rodak", "Rodák"."""
    spelt = {}
    for w in " ".join(others).split():
        if not w.isascii() and words(w):
            spelt.setdefault(tuple(words(w)), w)
    name = " ".join(w if not w.isascii() else spelt.get(tuple(words(w)), w) for w in name.split())
    initial = next((o[0] for o in others if re.match(r"^\S\. ", o) and not o[0].isascii()), "")
    return initial + name[1:] if initial and fold(initial) == fold(name[0]) else name  # "Ł. Fabiański"


def slug(name: str) -> str:
    return "-".join(re.sub(r"[^a-z0-9]+", " ", fold(name)).split())


def build(raw: Path = zones.RAW) -> tuple:
    rows, names, wyscout = load_archive()
    fixtures = {**wyscout, **load_incidents()}  # Wyscout already gives the goalkeepers of 2017/18: it helps to recognise them
    tied, notes = {}, Counter()
    for name, (archive, _, _, sha) in DATASETS.items():
        path = raw / archive
        for file, expected in ((path, sha),) if sha else ((path / f"{part}.csv.zip", h) for part, h in FOOTY.items()):
            if hashlib.sha256(file.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Huella inesperada: {file}")
        if sha:
            with zipfile.ZipFile(path) as z:
                tied[name] = tie(list(READERS[name](z)), fixtures)
        else:
            tied[name] = tie(list(READERS[name](path)), fixtures)
        notes[f"{name}: partidos"] = len(tied[name])

    # Same matches, compatible names: the same player.
    groups, called, seen_at = Groups(), defaultdict(Counter), defaultdict(set)
    side_of = lambda key, side: key[1] if side == "home" else key[2]  # noqa: E731
    apart = []
    for key in sorted(fixtures):
        for side in ("home", "away"):
            here = [(name, *m["starter"][side]) for name, t in tied.items() if (m := t.get(key)) and m["starter"][side]]
            for name, pid, player in here:
                called[name, pid][player] += 1
                seen_at[name, pid].add((side_of(key, side), fixtures[key][1]))
            for i, a in enumerate(here):
                for b in here[i + 1:]:
                    if same_name(a[2], b[2]):
                        groups.join(a[:2], b[:2])
                    else:
                        apart.append((key, side, a, b))
            for m in (t[key] for t in tied.values() if key in t):
                for pid, player in m["bench"][side]:
                    node = next(n for n, t in tied.items() if t.get(key) is m), pid
                    called[node][player] += 1
                    seen_at[node].add((side_of(key, side), fixtures[key][1]))
    # One full name in several clubs or datasets: the same player when only one has an id in Transfermarkt.
    full = defaultdict(set)
    for node, seen in called.items():
        name = seen.most_common(1)[0][0]
        if len(zones.words(name)) > 1 and name not in NAMESAKES:
            full[" ".join(sorted(words(name)))].add(node)
    for nodes in full.values():
        roots = {groups.find(n) for n in nodes}
        ids = {m for n in called if groups.find(n) in roots for m in [n] if n[0] != "match_keepers_espn.csv"}
        per = Counter(n[0] for n in ids)
        if max(per.values(), default=0) <= 1:
            first, *rest = sorted(roots)
            for other in rest:
                groups.join(first, other)

    # 11footy gives some players two ids: the same full name with the same date of birth or,
    # if one has none, a club in common.
    twins = defaultdict(list)
    for node in sorted(called):
        if node[0] == FOOTY_CSV and len(words(name := called[node].most_common(1)[0][0])) > 1:
            twins[" ".join(sorted(words(name)))].append(node)
    with zipfile.ZipFile(raw / "11footy/players.csv.zip") as z:
        born = {p["player_id"]: p["birth_date"] for p in zones.table(z, "players.csv")}
    for nodes in twins.values():
        for i, a in enumerate(nodes):
            for b in nodes[i + 1:]:
                if born[a[1]] and born[b[1]]:
                    same = born[a[1]] == born[b[1]]
                else:
                    same = {c for c, _ in seen_at[a]} & {c for c, _ in seen_at[b]}
                if same:
                    groups.join(a, b)

    for a, b in FOOTY_SAME:
        groups.join((FOOTY_CSV, a), (FOOTY_CSV, b))
    for nodes in ONE_PLAYER:
        found = sorted(n for n in called if n[1] in nodes and n[0] != "match_keepers_transfermarkt.csv")
        for other in found[1:]:
            groups.join(found[0], other)

    # The records we already have, by the matches in which they are in goal.
    members = defaultdict(list)
    for node in called:
        members[groups.find(node)].append(node)
    label = {}
    for root, nodes in members.items():
        # The published ids come from the other sources: 11footy only names whom they do not know.
        nodes = [n for n in nodes if n[0] != FOOTY_CSV] or nodes
        order = sorted(nodes, key=lambda n: (list(DATASETS).index(n[0]), n[1]))
        best = [called[n].most_common(1)[0][0] for n in order]
        best = [re.sub(r"[\s,\d]+$", "", n) for n in best]
        name = best[0] if order[0][0].endswith("transfermarkt.csv") else max(best, key=lambda s: len(words(s)))
        label[root] = with_accents(name, best)
        label[root] = SPELLING.get(label[root], label[root])
    linked = defaultdict(Counter)
    for r in rows:
        if r["keeper_person_id"]:
            side = "away" if r["team"] == r["home"] else "home"
            for name, t in tied.items():
                m = t.get((r["local_date"], r["home"], r["away"]))
                if m and m["starter"][side]:
                    node = groups.find((name, m["starter"][side][0]))
                    linked[r["keeper_person_id"]][node, same_name(names[r["keeper_person_id"]], label[node])] += 1
                for pid, player in m["bench"][side] if m else ():  # he came on during the match
                    if same_name(names[r["keeper_person_id"]], player):
                        linked[r["keeper_person_id"]][groups.find((name, pid)), True] += 1
    person = {}
    for pid, seen in sorted(linked.items()):
        named = [n for (n, ok), _ in seen.most_common() if ok]
        if not named and len(seen) == 1 and sum(seen.values()) >= 3:
            named = [n for n, _ in seen]  # known by another name ("Bono")
        node = named[0] if named else None
        if node:
            if node in person:
                if (pid, person[node]) not in CONFIRMED_SAME:
                    raise ValueError(f"Dos fichas de la misma persona: {person[node]} y {pid} ({label[node]})")
                continue
            person[node] = pid
    unlinked = {pid: seen for pid, seen in linked.items() if pid not in person.values()}
    # Goalkeepers who also took penalties.
    clubs = defaultdict(set)
    for r in rows:
        if r["taker_person_id"]:
            clubs[r["taker_person_id"]].add((r["team"], int(r["season"][:4])))
    by_name = defaultdict(set)
    for pid in clubs:
        if len(zones.words(names[pid])) > 1:
            by_name[" ".join(sorted(words(names[pid])))].add(pid)
    takers = []
    for root, nodes in sorted(members.items()):
        if root in person:
            continue
        here = {x for n in nodes for x in seen_at[n]}
        for pid in sorted(by_name.get(" ".join(sorted(words(label[root]))), ())):
            if any(c == t and abs(y - u) <= 1 for c, y in here for t, u in clubs[pid]) and pid not in person.values():
                person[root] = pid
                takers.append((pid, label[root]))
    for node, (pid, _) in CONFIRMED.items():
        if person.setdefault(groups.find(node), pid) != pid:
            raise ValueError(f"{node}: ya es {person[groups.find(node)]}")

    # Who was in goal at each penalty.
    pool = defaultdict(set)
    for node, places in seen_at.items():
        for club, year in places:
            for y in (year - 1, year, year + 1):
                pool[club, y].add((node, called[node].most_common(1)[0][0]))
    out, stints, why = defaultdict(list), defaultdict(set), Counter()
    ids = Counter()
    for r in rows:
        key = r["local_date"], r["home"], r["away"]
        if r["event_key"].startswith("wy:") or r["event_key"] in DOUBTFUL:
            continue
        side = "away" if r["team"] == r["home"] else "home"
        club, year, incidents = side_of(key, side), fixtures[key][1], fixtures[key][3]
        for name, t in tied.items():
            m = t.get(key)
            if not m or not m["starter"][side]:
                why[name, "sin alineación"] += 1
                continue
            pid, player = m["starter"][side]
            keeper, role = in_goal(incidents, side, r["clock"], ((name, pid), player), sorted(pool[club, year]),
                                   lambda k: groups.find(k[0]))
            left = m.get("left", {}).get(side)
            logged = any(i["team"] == side and i["incident_type"].startswith("Substitution") and
                         is_short_for(i.get("player_out") or i.get("player_name") or "", player) for i in incidents)
            if role == "starter" and left is not None and left <= int(re.match(r"\d+", r["clock"])[0]) and not logged:
                keeper, role = None, "salió antes según la alineación"
            why[name, role] += 1
            if keeper:
                node = groups.find(keeper[0])
                out[name].append((r, m, keeper, role, node))
                stints[node].add((r["season"], r["local_date"], club))
    used = {x[4] for v in out.values() for x in v}
    slugs = defaultdict(list)
    for node in sorted(used - person.keys()):
        slugs[slug(label[node])].append(node)
    for s, nodes in slugs.items():
        known = {n: [m for m in members[n] if m[0] != FOOTY_CSV] for n in nodes}
        first = [n for n in nodes if known[n]] or nodes
        for node in nodes:
            alone = len(first) == 1 and node in first
            person[node] = f"gk:{s}" if alone else f"gk:{s}-{min(y for n in known[node] or members[node] for _, y in seen_at[n])}"
    person = {n: PUBLISHED.get(pid, pid) for n, pid in person.items()}
    problems = {person[n]: c for n in used if (c := calendar_conflict(sorted(stints[n])))
                and not c.startswith(f"{THREE_CLUBS.get(person[n])}:")}
    shown = {}
    for node in used:
        old, new = names.get(person[node]), label[node]
        # A record known by a surname or an initial takes the full name.
        short = old and (len(words(old)) < 2 or re.match(r"^\S{1,2}\. ", old))
        shown[node] = new if not old else with_accents(new, [old]) if short and same_name(old, new) and len(words(new)) > 1 else old
        shown[node] = FULL_NAME.get(person[node], shown[node])
    files = {}
    for name in DATASETS:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(FIELDS)
        for r, m, keeper, role, node in out[name]:
            w.writerow([r["event_key"], m["match"], keeper[0][1], keeper[1], role, person[node], m["url"]])
        files[name] = buf.getvalue().encode("utf-8")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(PEOPLE_FIELDS)
    retired = {new: (old, why) for (old, new), why in CONFIRMED_SAME.items()}
    retired |= {pid: (old, next(why for p, why in CONFIRMED.values() if p == pid)) for pid, old in RETIRED.items()}
    decided = {pid: why for _, (pid, why) in CONFIRMED.items()}
    decided |= {person[groups.find(next(n for n in called if n[1] == nodes[0] and n[0] == "match_keepers_espn.csv"))]: why for nodes, why in ONE_PLAYER.items()}
    for pid, name in sorted({person[n]: shown[n] for n in used}.items()):
        old, reason = retired.get(pid, ("", decided.get(pid, "")))
        w.writerow([pid, name, "" if names.get(pid) in (None, name) else names[pid], old, reason])
    files[PEOPLE] = buf.getvalue().encode("utf-8")
    if problems:
        raise ValueError(f"Calendario imposible: {problems}")
    report = dict(notes=notes, why=why, apart=apart, unlinked=unlinked, takers=takers, problems=problems, slugs={s: n for s, n in slugs.items() if len(n) > 1},
                  names=names, label=label, shown={person[n]: (names.get(person[n]), shown[n]) for n in used}, rows=rows, out=out, person=person)
    return files, report


def check_decisions(ours: dict, fixtures: dict, people: set) -> int:
    """The penalties settled one by one: none that the line-ups already settle, and a red card before an outfield player."""
    lineups = load_match_keepers(ROOT)
    with (ROOT / DECISIONS).open(encoding="utf-8", newline="") as f:
        decisions = list(csv.DictReader(f))
    if [d["event_key"] for d in decisions] != sorted({d["event_key"] for d in decisions}):
        raise SystemExit(f"{DECISIONS}: claves repetidas o sin ordenar")
    called = {}
    for d in decisions:
        key, r = d["event_key"], ours[d["event_key"]]
        if keeper_of({s: row for s, row in lineups[key].items() if s != DECISIONS}):
            raise SystemExit(f"{DECISIONS} {key}: las alineaciones ya dan el portero")
        if not d["evidence_url"].startswith("https://") or not d["rationale"]:
            raise SystemExit(f"{DECISIONS} {key}: sin evidencia")
        if d["person_id"] not in people and called.setdefault(d["person_id"], d["source_player"]) != d["source_player"]:
            raise SystemExit(f"{DECISIONS} {key}: {d['person_id']} con dos nombres")
        side = "away" if r["team"] == r["home"] else "home"
        minute = int(re.match(r"\d+", r["clock"])[0])
        sent_off = any(i["team"] == side and "Red Card" in i["incident_type"] and int(re.match(r"\d+", i["minute"])[0]) <= minute + 1
                       for i in fixtures[r["local_date"], r["home"], r["away"]][3])
        if d["role"] not in ("documented", "outfield") or (d["role"] == "outfield" and not sent_off):
            raise SystemExit(f"{DECISIONS} {key}: jugador de campo sin expulsión anterior")
    return len(decisions)


def check_rows() -> int:
    """What can be proved without the archives: the match, the change of goalkeeper and the records."""
    fixtures = load_incidents()
    rows, *_ = load_archive()
    ours = {r["event_key"]: r for r in rows}
    with (HISTORY / PEOPLE).open(encoding="utf-8", newline="") as f:
        people = {r["person_id"] for r in csv.DictReader(f)}
    total = 0
    for name in DATASETS:
        with (HISTORY / name).open(encoding="utf-8", newline="") as f:
            claims = list(csv.DictReader(f))
        if len({c["event_key"] for c in claims}) != len(claims):
            raise SystemExit(f"{name}: claves repetidas")
        for c in claims:
            r = ours[c["event_key"]]
            side = "away" if r["team"] == r["home"] else "home"
            changed = in_goal(fixtures[r["local_date"], r["home"], r["away"]][3], side, r["clock"], ("", c["source_player"]), [])
            if c["role"] == "starter" and changed != (("", c["source_player"]), "starter"):
                raise SystemExit(f"{name} {c['event_key']}: {c['source_player']} ya no estaba")
            if c["role"] not in ("starter", "substitute"):
                raise SystemExit(f"{name} {c['event_key']}: papel desconocido «{c['role']}»")
            # A change of goalkeeper leaves a trace: somebody of that team left before the kick.
            minute = int(re.match(r"\d+", r["clock"])[0])
            if c["role"] == "substitute" and not any(
                    i["team"] == side and i["incident_type"] in ("Substitution", "Red Card", "Yellow Red Card", "Yellow-Red Card", "Second Yellow Card")
                    and int(re.match(r"\d+", i["minute"])[0]) <= minute + 1 for i in fixtures[r["local_date"], r["home"], r["away"]][3]):
                raise SystemExit(f"{name} {c['event_key']}: entra {c['source_player']} sin cambio anterior")
            if c["person_id"] not in people:
                raise SystemExit(f"{name} {c['event_key']}: sin ficha")
        total += len(claims)
    return total + check_decisions(ours, fixtures, people)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        print(f"{check_rows()} filas cumplen las reglas")
        if not all((zones.RAW / d[0]).exists() for d in DATASETS.values()):
            print("Sin los archivos originales no se regenera")
            return
    files, report = build()
    for name, data in files.items():
        if not args.check:
            (HISTORY / name).write_bytes(data)
        elif (HISTORY / name).read_bytes() != data:
            raise SystemExit(f"{name} no coincide con lo regenerado")
        print(f"{name}: {data.count(b'\n') - 1} filas")
    for (name, reason), n in sorted(report["why"].items()):
        print(f"  {name} {reason}: {n}")
    print("OK")


if __name__ == "__main__":
    main()
