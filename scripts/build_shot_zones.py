"""Build config/history/shot_zones_*.csv: side, height and foot of league penalties.

Four public datasets describe shots one by one. Three carry the match commentary shown by ESPN
("converts the penalty with a right footed shot to the bottom left corner"); the fourth was made by
its author watching every 2016/17 Premier League penalty. Only the facts are kept (class of zone,
foot, minute, player), never the sentences.

Rule for tying a described shot to one of ours. All of these must hold:
  * same day, give or take one (time zones; three days in the hand-made file, which uses match weeks);
  * the taker's name shares a surname or a word of five letters or more;
  * the two clubs are recognisable in the two clubs of our row;
  * the minutes differ by five at most;
  * both say it was scored, or both say it was not (rows with unknown outcome accept either).
Pairs are taken from best to worst and each side is used once. A tie is left out.
When two commentaries disagree on the side, the shot is left without a zone. The hand-made file only
fills gaps: against the commentary it agrees on 63 of 70 left/right shots, while the commentary agrees
with Wyscout on every one (pipeline/zones.resolve; tests/test_shot_zones.py keeps the figures).

Usage:
  python3 scripts/build_shot_zones.py           # read data/raw/zones/*.zip and write the CSVs
  python3 scripts/build_shot_zones.py --check   # every row still obeys the rule; if the archives
                                                # are present, also require byte equality
The archives are not in the repository (340 MB). DATASETS has their address, version and SHA-256.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import re
import sys
import tempfile
import unicodedata
import zipfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.export_static import _ensure_v2_connection  # noqa: E402
from pipeline.zones import CSV_FIELDS, ZONE_SOURCES, classify, load_zones  # noqa: E402

DB = ROOT / "data/open-penalty.sqlite"
RAW = ROOT / "data/raw/zones"
KAGGLE = "https://www.kaggle.com/datasets/"
ESPN = "https://www.espn.com/soccer/commentary/_/gameId/"
# CSV name: (archive, Kaggle dataset, version, SHA-256 of the archive)
DATASETS = {
    "shot_zones_espn_european.csv": (
        "jv.zip", "josephvm/european-club-football-dataset", 29,
        "da2ad4e306cc763db09df99dfd602d43340020c2113fe1868d76a2f94799cdba"),
    "shot_zones_espn_2024.csv": (
        "espn.zip", "excel4soccer/espn-soccer-data", 730,
        "708219545eb7ab86a4e636771cf31c46319d15c7aae598c9555edc3249673d99"),
    "shot_zones_football_events.csv": (
        "fe.zip", "secareanualin/football-events", 1,
        "6faa927faf0654503d35477de0c796ccaf571a7d9a589c6390fe3f0429c38b8e"),
    "shot_zones_premier_2016.csv": (
        "pl16.zip", "mauryashubham/english-premier-league-penalty-dataset-201617", 1,
        "5a58cfd2f397767c8d0385c1b2a0a0527525cd754c32858dd84c161594f769dc"),
}
DAYS = {"shot_zones_premier_2016.csv": 3}
MAX_MINUTES = 5
# Words that many clubs share and so say nothing about which one it is.
COMMON = {"fc", "ac", "as", "cf", "ud", "cd", "rc", "sc", "sv", "ss", "us", "ssc", "vfl", "vfb", "tsg", "real",
          "club", "de", "la", "le", "olympique", "stade", "sporting", "athletic", "united", "city", "county",
          "town", "saint", "st", "borussia", "hotspur", "calcio"}
# The only clubs whose two names share no word.
SAME_CLUB = {"psg": "paris", "cologne": "koln", "qpr": "queens"}
LETTERS = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ß": "s", "æ": "a", "ı": "i",
                         "ð": "d"})


def repair(s: str) -> str:
    """Undo UTF-8 that a dataset saved as Latin-1 ("TÃ©vez"), also after losing its tilde ("TA©vez")."""
    s = re.sub("A([\u00a0-\u00bf])", "\u00c3\\1", s)
    for enc in ("latin-1", "cp1252"):
        try:
            return s.encode(enc).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return s


def words(s: str) -> list:
    s = unicodedata.normalize("NFKD", repair(s).translate(LETTERS))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return [w for w in re.split(r"[^a-z]+", s) if len(w) > 1]


def name_score(a: str, b: str) -> float:
    a, b = words(a), words(b)
    if not a or not b:
        return 0
    if set(a) == set(b):
        return 3
    if set(a) & set(b):
        return 2 if a[-1] in b or b[-1] in a else 1.5
    return float(any(x[:5] == y[:5] for x in a for y in b if min(len(x), len(y)) >= 5))


def club_score(a: str, b: str) -> int:
    a, b = ({SAME_CLUB.get(w, w) for w in words(name)} for name in (a, b))
    if (a & b) - COMMON:
        return 2
    return int(bool(a & b) or any(x[:4] == y[:4] for x in a - COMMON for y in b - COMMON))


def pair_score(shot: dict, row: dict, days: int) -> float | None:
    """How well a described shot fits one of our rows; None when a condition fails."""
    gap = abs((dt.date.fromisoformat(shot["date"]) - dt.date.fromisoformat(row["local_date"])).days)
    name = name_score(shot["player"], row["taker"])
    minutes = abs(shot["minute"] - row["base_minute"])
    if gap > days or not name or minutes > MAX_MINUTES:
        return None
    if row["outcome"] != "unknown" and shot["scored"] != (row["outcome"] in ("goal", "goal_inferred")):
        return None
    if shot["home"] is None:  # --check has no club names: the archive is what proves them
        return name * 3 - minutes / 2 - gap / 5
    home, away = club_score(shot["home"], row["home"]), club_score(shot["away"], row["away"])
    if not home or not away:
        return None
    return name * 3 + home + away - minutes / 2 - gap / 5


# ---------- reading the archives ----------

def table(archive: zipfile.ZipFile, name: str, encoding: str = "utf-8"):
    csv.field_size_limit(10 ** 9)
    return csv.DictReader(io.TextIOWrapper(archive.open(name), encoding, errors="replace"))


PENALTY = re.compile(r"converts the penalty|penalty (?:saved|missed)[!.]", re.I)
TAKER = re.compile(r"(?:Goal!.*?\d+\. ?|Penalty saved[!.] ?|Penalty missed[!.] ?(?:Still .*?\d+\. ?)?"
                   r"(?:Bad penalty by ?)?)([^()]+?) ?\([^()]+(?:\([^)]*\))?\)")
ZONE = re.compile(r"(?P<corner>(?:bottom|top) (?:left|right) corner)|(?P<centre>(?:high |top )?centre of the goal)"
                  r"|hits the (?P<post>left post|right post|bar)\b"
                  r"|misses the (?P<near>(?:bottom|top) (?:left|right) corner)"
                  r"|(?P<wide>high and wide to the (?:left|right))|misses to the (?P<miss>left|right)"
                  r"|(?P<high>too high)")


def commentary(text: str, **shot) -> dict | None:
    """The facts in one sentence of commentary, or None if it does not describe the shot."""
    taker, zone = TAKER.search(text), ZONE.search(text)
    if not taker or not zone or shot["minute"] is None:
        return None
    foot = re.search(r"(left|right) footed", text)
    words_ = (f"wide to the {zone['miss']}" if zone["miss"] else f"wide of the {zone['near']}" if zone["near"]
              else next(g for g in zone.groups() if g))
    scored = "converts the penalty" in text
    if bool(re.search("penalty saved", text, re.I)) != (not scored and classify(words_, scored)[2] == "goal"):
        raise ValueError(f"Parada y zona no concuerdan: {text}")
    player = re.sub(r"^.*\d\. ", "", taker[1].strip())  # the score left by a club with a number: "1. FC Köln 1, Mainz 0. "
    return dict(shot, player=repair(player), scored=scored,
                zone=words_, foot=foot[1] if foot else "")


def minute(label: str | None) -> int | None:
    m = re.match(r"\d+", label or "")
    return int(m[0]) if m else None


def read_espn_european(z):
    matches = {m["id"]: m for m in table(z, "matches.csv")}
    for e in table(z, "events.csv"):
        m = matches.get(e["id"])
        if not m or not PENALTY.search(e["Event"]):
            continue
        # "Saturday, August 18" and the year the season starts: the weekday tells the calendar year.
        weekday, day = m["date"].split(", ")
        for year in (int(m["year"][:4]), int(m["year"][:4]) + 1):
            try:
                date = dt.datetime.strptime(f"{day} {year}", "%B %d %Y").date()
            except ValueError:  # 29 February
                continue
            if date.strftime("%A") == weekday:
                yield commentary(e["Event"], match=e["id"], date=date.isoformat(), home=m["home"], away=m["away"],
                                 minute=minute(e["Time"]), url=ESPN + e["id"])
                break


def read_espn_2024(z):
    clubs = {t["teamId"]: t["name"] for t in table(z, "base_data/teams.csv")}
    matches = {m["eventId"]: m for m in table(z, "base_data/fixtures.csv")}
    for name in sorted(z.namelist()):
        if not re.search(r"/commentary_\d+_(?:ENG|ESP|ITA|GER|FRA)\.1\.csv$", name):
            continue
        for e in table(z, name):
            m = matches.get(e["eventId"])
            if m and PENALTY.search(e["commentaryText"]):
                yield commentary(e["commentaryText"], match=e["eventId"], date=m["date"][:10],
                                 home=clubs.get(m["homeTeamId"], ""), away=clubs.get(m["awayTeamId"], ""),
                                 minute=minute(e["clockDisplayValue"]), url=ESPN + e["eventId"])


def read_football_events(z):
    matches = {m["id_odsp"]: m for m in table(z, "ginf.csv")}
    for e in table(z, "events.csv"):
        if PENALTY.search(e["text"]):
            m = matches[e["id_odsp"]]
            yield commentary(e["text"], match=e["id_odsp"].strip("/"), date=m["date"], home=m["ht"], away=m["at"],
                             minute=minute(e["time"]), url=KAGGLE + "secareanualin/football-events")


def read_premier_2016(z):
    for e in table(z, "penalty_data.csv", "cp1252"):
        side = {"L": "left", "R": "right", "C": "centre"}.get(e["Kick_Direction"].strip())
        when = minute(e["Time of Penalty Awarded"])
        if not side or when is None:
            continue
        home, away = re.split(r"\s*vs\s*", e["Match"].replace("\xa0", " ").replace("Man ", "Manchester "))
        yield dict(match=e["No."], date=dt.datetime.strptime(e["Date"].strip(), "%d-%b-%y").date().isoformat(),
                   home=home, away=away, minute=when, player=e["Player"].strip(),
                   scored=e["Scored"].strip() == "Scored", zone=f"kick {side}",
                   foot={"L": "left", "R": "right"}.get(e["Foot"].strip(), ""),
                   url=KAGGLE + "mauryashubham/english-premier-league-penalty-dataset-201617")


READERS = {"shot_zones_espn_european.csv": read_espn_european, "shot_zones_espn_2024.csv": read_espn_2024,
           "shot_zones_football_events.csv": read_football_events, "shot_zones_premier_2016.csv": read_premier_2016}


# ---------- tying and writing ----------

def our_rows() -> list:
    with tempfile.TemporaryDirectory() as tmp, closing(_ensure_v2_connection(DB, Path(tmp), ROOT)) as db:
        cols = ("event_key", "local_date", "home", "away", "taker", "base_minute", "outcome")
        return [dict(zip(cols, r)) for r in db.execute(
            f"SELECT {','.join(cols)} FROM v2_attempts_view ORDER BY event_key")]


def tie(shots: list, by_date: dict, days: int) -> list:
    """[(our row, shot)] one to one, best pairs first."""
    pairs = []
    for i, shot in enumerate(shots):
        date = dt.date.fromisoformat(shot["date"])
        for k in range(-days, days + 1):
            for row in by_date.get((date + dt.timedelta(k)).isoformat(), ()):
                score = pair_score(shot, row, days)
                if score is not None:
                    pairs.append((score, i, row["event_key"], row))
    pairs.sort(key=lambda p: (-p[0], p[1], p[2]))
    best = defaultdict(list)
    for p in pairs:
        best["shot", p[1]].append(p[0])
        best["row", p[2]].append(p[0])
    used, out = set(), []
    for score, i, key, row in pairs:
        if ("shot", i) in used or ("row", key) in used:
            continue
        used |= {("shot", i), ("row", key)}
        if best["shot", i].count(score) == 1 and best["row", key].count(score) == 1:
            out.append((row, shots[i]))
    return out


def build(name: str, by_date: dict) -> bytes:
    archive, _, _, sha = DATASETS[name]
    path = RAW / archive
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError(f"Huella inesperada: {path}")
    with zipfile.ZipFile(path) as z:
        seen, shots = set(), []
        for shot in READERS[name](z):
            key = shot and (shot["match"], shot["minute"], shot["player"], shot["zone"])
            if shot and key not in seen:  # some matches repeat their commentary
                seen.add(key)
                shots.append(shot)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(CSV_FIELDS)
    for row, s in sorted(tie(shots, by_date, DAYS.get(name, 1)), key=lambda p: p[0]["event_key"]):
        side, height, target = classify(s["zone"], s["scored"])
        w.writerow([row["event_key"], s["match"], s["date"], s["minute"], s["player"], s["zone"],
                    side, height, s["foot"], target, s["url"]])
    return out.getvalue().encode("utf-8")


def check_rows(rows: list) -> None:
    """What can be proved without the archives."""
    ours = {r["event_key"]: r for r in rows}
    for key, sources in load_zones(ROOT).items():
        for rel, z in sources.items():
            row = ours.get(key)
            if row is None:
                raise SystemExit(f"{rel}: {key} no existe")
            scored = row["outcome"] in ("goal", "goal_inferred")
            shot = dict(date=z["source_date"], player=z["source_player"], minute=int(z["source_minute"]),
                        scored=scored, home=None, away=None)
            if pair_score(shot, row, DAYS.get(Path(rel).name, 1)) is None:
                raise SystemExit(f"{rel}: {key} no cumple la regla de cruce")
            if (z["side"], z["height"], z["target"]) != classify(z["source_zone"], scored):
                raise SystemExit(f"{rel}: {key} no sale de «{z['source_zone']}»")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if {f"config/history/{n}" for n in DATASETS} != ZONE_SOURCES.keys():
        raise SystemExit("DATASETS y ZONE_SOURCES no coinciden")
    rows = our_rows()
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["local_date"]].append(r)
    if args.check:
        check_rows(rows)
    for name in DATASETS:
        path = ROOT / "config/history" / name
        if args.check and not (RAW / DATASETS[name][0]).exists():
            print(f"{name}: reglas comprobadas; sin el archivo original no se regenera")
            continue
        data = build(name, by_date)
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f"{name} no coincide con lo regenerado")
        else:
            path.write_bytes(data)
        lines = list(csv.DictReader(io.StringIO(data.decode())))
        print(f"{name}: {len(lines)} tiros, {dict(Counter(r['side'] or 'sin lado' for r in lines))}")
    print("OK")


if __name__ == "__main__":
    main()
