"""Build config/history/shot_zones_*.csv: side, height and foot of league penalties.

Eight public datasets describe shots one by one. Three carry the match commentary shown by ESPN
("converts the penalty with a right footed shot to the bottom left corner"); two, the point of the goal
in metres (FotMob and StatsBomb); the other two were made
by their authors watching the penalties (Premier League 2016/17 and 2023/24, Serie A 2020/21 and
2022/23). The last one, 11footy, tells no side: only the foot and how a miss ended, and it is only used
where the others leave them blank. Only the facts are kept (class of zone, foot, minute, player), never the sentences.

Rule for tying a described shot to one of ours. All of these must hold:
  * same day, give or take one (time zones; three days in the hand-made file, which uses match weeks);
  * the taker's name shares a surname or a word of five letters or more;
  * the two clubs are recognisable in the two clubs of our row;
  * the minutes differ by five at most;
  * both say it was scored, or both say it was not (rows with unknown outcome accept either).
Pairs are taken from best to worst and each side is used once. A tie is left out. Two exceptions:
  * the penalties of one taker in one match are paired in their order when both sides have the same number;
  * up to LATE minutes of difference are accepted for a goal when it is the only penalty that player scored
    in the match, here and there (stoppage time counted as 103' there and as 90' here).
Most matches before 2008/09 have no such sentences, but some were told by hand; WRITTEN has what a person
read in them, with the words that say it.
shot_zones_arede.csv has no date and no clubs, so its rule is another one (season_score): same league and
season, the taker's name and the result, plus the minute, home or away and the score before the shot, of
which one at most may differ. It also says where the goalkeeper went (column keeper_side).
When two commentaries disagree on the side, the shot is left without a zone. The coordinates give the same
side as the commentary in every shot that both describe. The hand-made file only
fills gaps: against the commentary it agrees on 63 of 70 left/right shots, while the commentary agrees
with Wyscout on every one (pipeline/zones.resolve; tests/test_shot_zones.py keeps the figures).

shot_zones_reports.csv is not built here: a person read those shots one by one in match reports of 2002 to 2012,
each with its address and the words that say it. Only what leaves no doubt about the view is kept: the side of the
goalkeeper by name ("to Kirkland's right", turned into the taker's), a save that tells the dive, or the middle.
"The left corner" without more is left out: in reports of shots we know, it was sometimes the goalkeeper's.
--check demands the rule above and that no other source tells the side, except StatsBomb if it says the same.

shot_zones_statsbomb.csv is StatsBomb Open Data (scripts/fetch_statsbomb.py), in metres like FotMob; when a goalkeeper
saved the shot, the point is where he touched it. shootout_zones_statsbomb.csv has the kicks of the international
shoot-outs: a shoot-out is ours only if, that day give or take one, its kicks are the same number, by the same takers in the same
order and with the same results.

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
import json
import re
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing, nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.export_static import _ensure_v2_connection  # noqa: E402
from pipeline.tournaments_shootouts import build_all_shootouts  # noqa: E402
from pipeline.zones import CSV_FIELDS, DIVE, SHOOTOUT_ZONES, SIDES, ZONE_SOURCES, classify, load_zones, miss_outcome, resolve  # noqa: E402

from scripts.fetch_statsbomb import COMMIT, LEAGUES  # noqa: E402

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
    "shot_zones_fotmob.csv": ("fotmob", "JaseZiv/worldfootballR_data", "fotmob_match_details, 2024-09-18", None),
    "shot_zones_statsbomb.csv": ("statsbomb/penalties.json", "statsbomb/open-data", COMMIT,
                                 "346d92704a811825b574c907432ebaae0ae5df06d91a4950769a45a3200e688a"),
    "shot_zones_premier_2016.csv": (
        "pl16.zip", "mauryashubham/english-premier-league-penalty-dataset-201617", 1,
        "5a58cfd2f397767c8d0385c1b2a0a0527525cd754c32858dd84c161594f769dc"),
    "shot_zones_arede.csv": (
        "arede.zip", "rodrigoarede2003/penalty-kick-dataset-20202025", 2,
        "cfe15ae0a085f8bc6b3938ea49f2bd252c976c2cfd18c67201082db55def53ea"),
    "shot_zones_11footy.csv": ("11footy", "fm-devlab/11footy-dataset", "11footy-2026-11-10", None),
}
# The files of that release, one per league, all in the same folder.
FOTMOB = {
    "47_match_details.csv": "28450c923e6091fc04cd7f40ff1c25d94d4a213edaeec64c2f189d24ac440006",
    "87_match_details.csv": "7c3b692ac84c9ff2535c2fcbf11af5a9fd91625e2d2fdd0762b13a1f757f89fa",
    "54_match_details.csv": "3480e08739337e8dabe41098c6c87b131853596d537f5f62a40046087f0f31f4",
    "55_match_details.csv": "fe5c42d2fe8feb3c76e95e4d07f30cfc8874d82e7575fcc92f1e71c6c1b17076",
    "53_match_details.csv": "793ac1e76ef69e0adbd0a3c90b9ec4d6d3800f6150219991fafdb2e3de0b1fd8",
}
FOTMOB_URL = "https://github.com/JaseZiv/worldfootballR_data/releases/tag/fotmob_match_details"
HALF_GOAL = 3.66  # metres
SEASONAL = "shot_zones_arede.csv"
FOOTY = "shot_zones_11footy.csv"
STATSBOMB = "shot_zones_statsbomb.csv"
REPORTS = "shot_zones_reports.csv"  # read by hand, not built: see check_reports
FOOTY_URL = "https://github.com/fm-devlab/11footy-dataset"
FOOTY_WORDS = {"penalty_goal": "scored", "penalty_saved": "saved", "penalty_missed": "missed"}
# Until this day "missed" without more was always off target (42 of 42 that we knew); later, sometimes the woodwork.
MISSED_IS_OUT = "2012-07-01"
SEASONS = {("23/24", "England"): ("en", "Premier League", "2023/24"), ("22/23", "Italy"): ("it", "Serie A", "2022/23"),
           ("20/21", "Italy"): ("it", "Serie A", "2020/21")}  # its Portuguese league is not in the archive
# Takers this file calls by a first name or misspells: (name there, season) -> surname.
NICKNAMES = {("McBrunie", "2023/24"): "McBurnie", ("Dominic", "2023/24"): "Calvert-Lewin",
             ("James W.", "2023/24"): "Ward-Prowse", ("Morgan G.", "2023/24"): "Gibbs-White",
             ("Grob", "2023/24"): "Groß", ("Diaz", "2023/24"): "Brereton"}  # Ben Brereton Díaz
DAYS = {"shot_zones_premier_2016.csv": 3}
MAX_MINUTES = 5
LATE = 15
# Our name for a taker -> the name in the commentary, when they share no word of five letters.
ALSO = {"Chicharito": "Javier Hernández", "Juanpi": "Juan Pablo Añor", "P. N'Tep": "Paul-Georges Ntep", "Kouka": "Koka"}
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


def pair_score(shot: dict, row: dict, days: int, limit: int = MAX_MINUTES) -> float | None:
    """How well a described shot fits one of our rows; None when a condition fails."""
    gap = abs((dt.date.fromisoformat(shot["date"]) - dt.date.fromisoformat(row["local_date"])).days)
    name = max(name_score(shot["player"], n) for n in (row["taker"], ALSO.get(row["taker"], "")))
    minutes = abs(shot["minute"] - row["base_minute"])
    if gap > days or not name or minutes > limit:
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


PENALTY = re.compile(r"converts the penalty|penalty (?:saved|missed)[!.]|the penalty kick with his (?:left|right) foot", re.I)
TAKER = re.compile(r"(?:Goal!.*?\d+\. ?|Penalty saved[!.] ?|Penalty missed[!.] ?(?:Still .*?\d+\. ?)?"
                   r"(?:Bad penalty by ?)?)([^()]+?) ?\([^()]+(?:\([^)]*\))?\)")
ZONE = re.compile(r"(?P<corner>(?:bottom|top) (?:left|right) corner)|(?P<centre>(?:high |top )?centre of the goal)"
                  r"|hits the (?P<post>left post|right post|bar)\b"
                  r"|misses the (?P<near>(?:bottom|top) (?:left|right) corner)"
                  r"|(?P<wide>high and wide to the (?:left|right))|misses to the (?P<miss>left|right)"
                  r"|(?P<high>too high)")


# The wording of part of 2007/08. Left and right are the taker's: checked with the match reports of Murphy
# (26 April 2008, "low to his right" of the goalkeeper), Downing (11 May, "his left hand side") and McFadden (23 February).
KICK = re.compile(r"^(?P<player>.+?) (?:places|powers) the penalty kick with his (?P<foot>left|right) foot (?:"
                  r"to the (?P<height>lower|upper) (?P<side>left|right) corner|(?P<middle>low|high) through the middle"
                  r"|and sends it (?P<wide>high and wide|wide) (?P<miss>left|right))")


def kick(text: str, **shot) -> dict | None:
    m = KICK.search(text)
    if not m or shot["minute"] is None:
        return None
    zone = (f"{'bottom' if m['height'] == 'lower' else 'top'} {m['side']} corner" if m["side"] else
            f"{m['middle']} centre of the goal" if m["middle"] else f"{m['wide']} to the {m['miss']}")
    return dict(shot, player=repair(m["player"]), scored="and scores" in text, zone=zone, foot=m["foot"])


def commentary(text: str, **shot) -> dict | None:
    """The facts in one sentence of commentary, or None if it does not describe the shot."""
    if "the penalty kick with his" in text:
        return kick(text, **shot)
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


# Penalties told by hand in the ESPN archive: (match, minute there, taker, scored, zone, the words that say it).
# The side of the goalkeeper is turned into the taker's. Left out: the sentences that can be read both ways
# ("Zaki went right, Hart went left"). Rooney's clipped the post on its way out; two reports say wide.
WRITTEN = (
    ("71473", 15, "Thierry Henry", True, "kick left", "placing the ball into the left of the goal"),
    ("107421", 78, "Michael Owen", True, "high centre of the goal", "lashing it high into the middle of the net"),
    ("108151", 27, "Paolo Di Canio", True, "centre of the goal", "chips the ball down the centre"),
    ("108229", 41, "Frank Lampard", True, "kick left", "smashes a drive past Given's right"),
    ("108766", 54, "Thierry Henry", True, "kick right", "diving to his left, got a glove to the ball"),
    ("108907", 28, "Jimmy Floyd Hasselbaink", True, "kick right", "slots it to Kiely's left"),
    ("150154", 92, "Robbie Keane", True, "top right corner", "places his penalty high to Lehmann's left"),
    ("184452", 26, "Jermain Defoe", False, "bottom left corner", "goes low to the left-hand corner"),
    ("184821", 84, "Steven Gerrard", True, "bottom right corner", "slotting his shot low to the right"),
    ("189533", 31, "Steven Gerrard", False, "bottom left corner", "goes low to Lehmann's right"),
    ("199130", 12, "Gilberto Silva", False, "saved to the left", "made the stop diving away to his right"),
    ("211541", 44, "Cristiano Ronaldo", True, "bottom right corner", "buries it in the bottom right hand corner"),
    ("199361", 25, "Andrew Johnson", True, "centre of the goal", "Right down the middle"),
    ("199456", 49, "David Unsworth", True, "bottom left corner", "slots it in the bottom left hand corner"),
    ("230590", 24, "Gary McSheffrey", True, "centre of the goal", "smashed it down the middle"),
    ("253079", 69, "Samuel Eto'o", False, "saved to the right", "flings himself to his left and at full stretch parries away"),
    ("243992", 22, "Cristiano Ronaldo", True, "kick left", "Puts it to the keeper's right"),
    ("269810", 55, "Steven Gerrard", True, "centre of the goal", "slams it right down the middle"),
    ("270045", 77, "Carlos Tevez", True, "bottom left corner", "made sure he found the bottom left corner"),
    ("270063", 44, "Alessandro Diamanti", False, "saved to the right", "dives to his left and saves from Diamanti"),
    ("269767", 38, "Mido", False, "bottom left corner", "dives low down to his right and pushes the ball round the post"),
    ("269763", 14, "Jermain Defoe", True, "kick left", "Hard and to the keeper's right"),
    ("269758", 32, "Frank Lampard", True, "bottom left corner", "low and hard into the bottom left of the goal"),
    ("269758", 67, "Didier Drogba", True, "kick left", "off the left hand post and in"),
    ("292946", 39, "Cesc Fabregas", False, "saved to the right", "medium height to Harts left"),
    ("293062", 45, "Shola Ameobi", True, "bottom left corner", "low to the bottom left corner"),
    ("293186", 41, "Didier Drogba", True, "centre of the goal", "slams the penalty down the middle of the goal"),
    ("292866", 11, "Mark Noble", True, "kick left", "rolls the ball into the left-hand side of the goal"),
    ("292866", 25, "Mark Noble", True, "top right corner", "smashes it into the top right corner"),
    ("292866", 80, "Wayne Rooney", True, "kick right", "rolled the ball into the right-hand corner"),
    ("318226", 83, "Frank Lampard", True, "centre of the goal", "the ball was sent into the centre"),
    ("318202", 16, "Scott Sinclair", True, "bottom right corner", "converts into the bottom right corner"),
    ("318163", 34, "Emmanuel Adebayor", True, "kick right", "puts the ball to the keepers left"),
    ("318170", 19, "Dirk Kuyt", False, "bottom left corner", "gets down low to his right to save"),
    ("318101", 25, "Nicklas Bendtner", True, "bottom left corner", "finishes low to Krul's right"),
    ("318101", 82, "Demba Ba", False, "bottom right corner", "saves low to his left"),
    ("345832", 80, "Hatem Ben Arfa", True, "bottom right corner", "Tucked calmly into the bottom right-hand corner"),
    ("345821", 22, "Eden Hazard", True, "kick left", "beats Krul to his right"),
    ("345753", 45, "Wayne Rooney", False, "wide to the left", "drags it to the left and it clips the post and bounces wide"),
    ("345568", 67, "Robin van Persie", True, "bottom right corner", "slots it home into the bottom-right corner"),
)


def read_written(matches: dict, events: dict):
    """The rows of WRITTEN; stops if the archive does not have those words at that minute."""
    for match, when, player, scored, zone, quote in WRITTEN:
        if not any(quote in text for text in events[match, when]):
            raise ValueError(f"{match}, minuto {when}: la narración no dice «{quote}»")
        yield dict(matches[match], minute=when, player=player, scored=scored, zone=zone, foot="")


def read_espn_european(z):
    matches = {m["id"]: m for m in table(z, "matches.csv")}
    by_hand, dated, told = {w[0] for w in WRITTEN}, {}, defaultdict(list)
    for e in table(z, "events.csv"):
        m = matches.get(e["id"])
        if e["id"] in by_hand:
            told[e["id"], minute(e["Time"])].append(e["Event"])
        if not m or not (PENALTY.search(e["Event"]) or e["id"] in by_hand and e["id"] not in dated):
            continue
        # "Saturday, August 18" and the year the season starts: the weekday tells the calendar year.
        weekday, day = m["date"].split(", ")
        for year in (int(m["year"][:4]), int(m["year"][:4]) + 1):
            try:
                date = dt.datetime.strptime(f"{day} {year}", "%B %d %Y").date()
            except ValueError:  # 29 February
                continue
            if date.strftime("%A") == weekday:
                dated[e["id"]] = dict(match=e["id"], date=date.isoformat(), home=m["home"], away=m["away"], url=ESPN + e["id"])
                if PENALTY.search(e["Event"]):
                    yield commentary(e["Event"], **dated[e["id"]], minute=minute(e["Time"]))
                break
    yield from read_written(dated, told)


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


def read_fotmob(folder):
    """Metres from the centre of a pitch 68 wide, seen by the taker; the height, in half goals."""
    ended = {"Goal": "goal", "AttemptSaved": "saved", "Post": "post", "Miss": "out"}
    for name in FOTMOB:
        with (folder / name).open(encoding="utf-8", newline="") as f:
            for e in csv.DictReader(f):
                if e["situation"] != "Penalty" or e["period"] == "PenaltyShootout":
                    continue
                across = round(float(e["goal_crossed_y"]) - 34, 2)
                yield dict(match=e["match_id"], date=dt.datetime.strptime(e["match_time_utc"], "%a, %b %d, %Y, %H:%M UTC").date().isoformat(),
                           home=e["home_team"], away=e["away_team"], minute=int(e["min"]), player=" ".join(e["player_name"].split()),
                           scored=e["event_type"] == "Goal", foot={"LeftFoot": "left", "RightFoot": "right"}[e["shot_type"]],
                           zone=f"{ended[e['event_type']]}, {abs(across):.2f} m {'left' if across >= 0 else 'right'}, "
                                f"{float(e['on_goal_shot_y']) * HALF_GOAL:.2f} m high", url=FOTMOB_URL)


def statsbomb_shot(match: dict, kick: dict) -> dict:
    """Yards of a pitch 80 wide, seen by the taker; the goal is 8 wide and 2.67 high."""
    shot, detail = kick["shot"], kick["shot"]["shot"]
    ended = {"Goal": "goal", "Saved": "saved", "Saved to Post": "saved", "Post": "post", "Off T": "out", "Wayward": "out"}
    across, up = ((v - zero) * 0.9144 for v, zero in zip(detail["end_location"][1:], (40, 0)))
    player = shot["player"]
    return dict(match=str(match["match_id"]), date=match["date"], home=match["home"], away=match["away"],
                minute=min(shot["minute"] + 1, {1: 45, 2: 90}.get(shot["period"], 200)),
                player=match["nicknames"].get(str(player["id"]), player["name"]), scored=detail["outcome"]["name"] == "Goal",
                foot={"Left Foot": "left", "Right Foot": "right"}.get(detail["body_part"]["name"], ""),
                zone=f"{ended[detail['outcome']['name']]}, {abs(across):.2f} m {'left' if across <= 0 else 'right'}, {up:.2f} m high",
                url=f"https://github.com/statsbomb/open-data/blob/{COMMIT}/data/events/{match['match_id']}.json")


def read_statsbomb(path):
    for match in json.loads(path.read_text(encoding="utf-8")):
        if match["competition"] in LEAGUES.values():
            for kick in match["penalties"]:
                if len(kick["shot"]["shot"]["end_location"]) == 3:  # two saves lack the height, and with it the point
                    yield statsbomb_shot(match, kick)


def shootout_shots(path) -> dict:
    """{event_key: (our kick, shot)} of the international shoot-outs, those of Wyscout included."""
    by_date = defaultdict(list)
    for match in json.loads(path.read_text(encoding="utf-8")):
        kicks = sorted((k for k in match["penalties"] if k["shot"]["period"] == 5), key=lambda k: k["shot"]["index"])
        if kicks:
            by_date[match["date"]].append((match, kicks))
    found = {}
    for ours in build_all_shootouts(zones_path=None)["shootouts"]:
        day = dt.date.fromisoformat(ours["local_date"])  # theirs is a day later in America
        for match, kicks in (m for k in (-1, 0, 1) for m in by_date.get((day + dt.timedelta(k)).isoformat(), ())):
            shots = [statsbomb_shot(match, k) for k in kicks]
            if len(shots) == len(ours["kicks"]) and all(
                    name_score(s["player"], ALSO.get(k["taker"], k["taker"])) and s["scored"] == (k["outcome"] == "goal")
                    for s, k in zip(shots, ours["kicks"])):
                found |= {k["event_key"]: (k, s) for k, s in zip(ours["kicks"], shots)}
    return found


def build_shootouts() -> bytes:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(CSV_FIELDS)
    for key, (kick, s) in sorted(shootout_shots(RAW / DATASETS["shot_zones_statsbomb.csv"][0]).items()):
        if not key.startswith("wy:"):  # Wyscout already tells those of 2016 and 2018
            side, height, target = classify(s["zone"], s["scored"])
            w.writerow([key, s["match"], s["date"], kick["global_turn"], s["player"], s["zone"], side, height, s["foot"], target, s["url"]])
    return out.getvalue().encode("utf-8")


def check_shootouts() -> int:
    """What can be proved without the archive: the date, the turn, the taker and the result of each kick."""
    ours = {k["event_key"]: k for k in build_all_shootouts(zones_path=None)["kicks"]}
    with (ROOT / SHOOTOUT_ZONES).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for z in rows:
        k = ours.get(z["event_key"])
        if (k is None or k["provider_side"] or int(z["source_minute"]) != k["global_turn"]
                or abs((dt.date.fromisoformat(z["source_date"]) - dt.date.fromisoformat(k["local_date"])).days) > 1
                or not name_score(z["source_player"], ALSO.get(k["taker"], k["taker"]))
                or (k["outcome"] == "goal") != z["source_zone"].startswith("goal,")
                or (z["side"], z["height"], z["target"]) != classify(z["source_zone"], k["outcome"] == "goal")):
            raise SystemExit(f"{SHOOTOUT_ZONES}: {z['event_key']} no cumple la regla de cruce")
    return len(rows)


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


def read_arede(z):
    """The rows of the first sheet of its workbook, read as XML."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(z.read("real_data.xlsx"))) as book:
        texts = ["".join(t.text or "" for t in s.iter(ns + "t")) for s in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
    side = {"L": "left", "R": "right", "C": "centre"}
    for line in sheet.iter(ns + "row"):
        cell = {}
        for c in line:
            v = c.find(ns + "v")
            if v is not None:
                cell[re.sub(r"\d", "", c.get("r"))] = texts[int(v.text)].strip() if c.get("t") == "s" else v.text
        season = SEASONS.get((cell.get("A"), cell.get("B")))
        if season:
            # Column H is 1 for a goal; some misses carry a stray clock time instead of 0.
            yield dict(match=line.get("r"), season=season, player=cell["D"], keeper=cell["I"], scored=cell["H"] == "1",
                       minute=int(cell["M"]), before=(int(cell["K"]), int(cell["L"])), at_home=cell["N"] == "H",
                       zone=f"kick {side[cell['F']]}", keeper_side={"C": "center"}.get(cell["G"], side[cell["G"]]),
                       foot={"L": "left", "R": "right"}[cell["E"]],
                       url=KAGGLE + "rodrigoarede2003/penalty-kick-dataset-20202025")


def footy_files() -> dict:
    from scripts.build_match_keepers import FOOTY as hashes  # that script imports this one
    return {f"{part}.csv.zip": sha for part, sha in hashes.items()}


def read_footy_league(path: Path) -> list:
    """The penalties of one league, with the foot of the shot that has their taker and minute."""
    with zipfile.ZipFile(path) as z:
        clubs = {t["team_id"]: t["name"] for t in table(z, "teams.csv")}
        matches = {m["match_id"]: m for m in table(z, "matches.csv")}
        events = [e for e in table(z, "match_events.csv") if e["kind"] in FOOTY_WORDS and e["layer"] != "play_by_play"]
        feet = defaultdict(list)
        for s in table(z, "shots.csv"):
            if s["is_penalty"] == "1":
                feet[s["match_id"], s["player_id"]].append((int(s["minute"]), s["body_part"].removesuffix("_foot")))
    shots = []
    for e in events:
        m = matches[e["match_id"]]
        near = [foot for when, foot in feet[e["match_id"], e["player_id"]] if abs(when - int(e["minute"])) <= 1]
        zone = "woodwork" if e["detail"] == "woodwork" else FOOTY_WORDS[e["kind"]]
        shots.append(dict(match=e["match_id"], date=m["local_date"], home=clubs[m["home_team_id"]], away=clubs[m["away_team_id"]],
                          minute=int(e["minute"]), player=e["player_id"], scored=zone == "scored", zone=zone,
                          foot=near[0] if len(near) == 1 and near[0] in ("left", "right") else "", url=FOOTY_URL))
    return shots


def read_footy(folder):
    with zipfile.ZipFile(folder / "players.csv.zip") as z:
        names = {p["player_id"]: " ".join(p["name"].split()) for p in table(z, "players.csv")}
    with ProcessPoolExecutor(3) as pool:
        for shots in pool.map(read_footy_league, [folder / part for part in footy_files() if not part.startswith("players")]):
            yield from (dict(s, player=names.get(s["player"], "")) for s in shots)


def adds(shot: dict, row: dict, others: dict) -> bool:
    """Whether 11footy tells something that the other sources do not."""
    foot = shot["foot"] and not (resolve(others) or {}).get("foot")
    # "event_list": this very file already told it; "shot_coordinates": StatsBomb did, which is not among the others. The last season has it from its own list of penalties.
    unexplained = row["outcome"] == "not_scored_inferred" or row["outcome_method"] in ("event_list", "shot_coordinates") and shot["date"] < "2025-07-01"
    ending = unexplained and not miss_outcome(others) and (
        shot["zone"] != "missed" or shot["date"] < MISSED_IS_OUT)
    return bool(foot and (shot["zone"] != "missed" or shot["date"] < MISSED_IS_OUT) or ending)


READERS = {"shot_zones_espn_european.csv": read_espn_european, "shot_zones_espn_2024.csv": read_espn_2024,
           "shot_zones_football_events.csv": read_football_events, "shot_zones_fotmob.csv": read_fotmob, "shot_zones_statsbomb.csv": read_statsbomb,
           "shot_zones_premier_2016.csv": read_premier_2016,
           SEASONAL: read_arede, FOOTY: read_footy}


# ---------- tying and writing ----------

def our_rows() -> list:
    with tempfile.TemporaryDirectory() as tmp, closing(_ensure_v2_connection(DB, Path(tmp), ROOT)) as db:
        cols = ("event_key", "local_date", "home", "away", "taker", "base_minute", "outcome", "outcome_method", "team", "keeper")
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
    out = one_to_one(in_order(pairs, shots), shots)
    return out + tie_late(shots, by_date, days, out)


def in_order(pairs: list, shots: list) -> list:
    """The same pairs; those of a taker with several penalties in a match go first when they follow the same order."""
    groups, fits = defaultdict(set), {(i, key): row for _, i, key, row in pairs}
    for i, key in fits:
        s = shots[i]
        groups[s["date"], s["home"], s["player"]].add((i, key))
    first = set()
    for group in groups.values():
        theirs = sorted({i for i, _ in group}, key=lambda i: shots[i]["minute"])
        ours = sorted({(row["base_minute"], key) for i, key in group for row in (fits[i, key],)})
        if (1 < len(theirs) == len(ours) and len({shots[i]["minute"] for i in theirs}) == len({m for m, _ in ours}) == len(ours)
                and all((i, key) in group for i, (_, key) in zip(theirs, ours))):
            first |= {(i, key) for i, (_, key) in zip(theirs, ours)}
    return [(score + 100 * ((i, key) in first), i, key, row) for score, i, key, row in pairs]


def tie_late(shots: list, by_date: dict, days: int, tied: list) -> list:
    """The goals whose minute differs too much, when their taker scored no other penalty in the match."""
    rows_used, shots_used = {row["event_key"] for row, _ in tied}, {id(s) for _, s in tied}
    ours, theirs = defaultdict(list), defaultdict(list)
    for i, shot in enumerate(shots):
        date = dt.date.fromisoformat(shot["date"])
        for k in range(-days, days + 1) if shot["scored"] else ():
            for row in by_date.get((date + dt.timedelta(k)).isoformat(), ()):
                if (row["outcome"] != "unknown" and pair_score(shot, row, days, 200) is not None
                        and name_score(shot["player"], ALSO.get(row["taker"], row["taker"])) >= 2):
                    ours[i].append(row)
                    theirs[row["event_key"]].append(i)
    return [(rows[0], shots[i]) for i, rows in ours.items()
            if len(rows) == 1 == len(theirs[rows[0]["event_key"]]) and id(shots[i]) not in shots_used
            and rows[0]["event_key"] not in rows_used and pair_score(shots[i], rows[0], days, LATE) is not None]


def one_to_one(pairs: list, shots: list) -> list:
    """The best pairs of (score, shot index, event key, row), each side once and without ties."""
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


def seasonal_name(shot: dict, row: dict) -> float:
    return name_score(NICKNAMES.get((shot["player"], shot["season"][2]), shot["player"]), row["taker"])


def scores_before(rows: list) -> dict:
    """{event key: (home, away) goals before the penalty}, from the match file."""
    games, out = {}, {}
    leagues = {lg["key"]: lg["seasons"] for lg in json.loads((ROOT / "config/history/leagues.json").read_text())["leagues"]}
    leagues["en"] = json.loads((ROOT / "config/history/england.json").read_text())["seasons"]
    for row in rows:
        key, season, game, incident = row["event_key"].split(":")
        if incident.startswith("c"):
            continue
        if (key, season) not in games:
            spec = next(s for s in leagues[key] if s["year"] == int(season[:4]))
            games[key, season] = json.loads((ROOT / "data/raw" / spec["schoch"]).read_text(encoding="utf-8"))
        score = (0, 0)
        for inc in games[key, season][int(game)]["incident"]["incidents"][:int(incident)]:
            if "home_score" in inc:
                score = int(inc["home_score"]), int(inc["away_score"])
        out[row["event_key"]] = score
    return out


def season_score(shot: dict, row: dict, before: tuple, keeper_clubs: dict) -> float | None:
    """How well a shot without date or clubs fits one of our rows; None when it cannot be that one."""
    name = seasonal_name(shot, row)
    gap = abs(shot["minute"] - row["base_minute"])
    same = (gap <= 2, shot["at_home"] == (row["team"] == row["home"]), shot["before"] == before)
    if not name or gap > 10 or sum(same) < 2 or shot["scored"] != (row["outcome"] in ("goal", "goal_inferred")):
        return None
    club = row["away"] if row["team"] == row["home"] else row["home"]
    keeper = bool(row["keeper"] and name_score(shot["keeper"], row["keeper"])) or keeper_clubs.get(shot["keeper"]) == club
    return name + 3 * keeper + 2 * sum(same) - gap / 2


def tie_seasons(shots: list, rows: list) -> list:
    """[(our row, shot)] one to one. The shots that fit a single row tell the club of each goalkeeper, which
    settles most of the others (Berardi scored twice in the 71st minute of 2022/23)."""
    wanted = {s["season"][::2] for s in shots}
    rows = [r for r in rows if tuple(r["event_key"].split(":")[:2]) in wanted]
    before = scores_before(rows)
    out = []
    for season in sorted({s["season"] for s in shots}):
        ours = [r for r in rows if r["event_key"].startswith(f"{season[0]}:{season[2]}:") and r["event_key"] in before]
        theirs = [s for s in shots if s["season"] == season]
        clubs = {}
        for final in (False, True):
            fits = {i: [(p, r) for r in ours if (p := season_score(s, r, before[r["event_key"]], clubs)) is not None]
                    for i, s in enumerate(theirs)}
            if not final:
                seen = defaultdict(set)
                for i, found in fits.items():
                    if len(found) == 1:
                        r = found[0][1]
                        seen[theirs[i]["keeper"]].add(r["away"] if r["team"] == r["home"] else r["home"])
                clubs = {k: min(v) for k, v in seen.items() if len(v) == 1}
        out += one_to_one([(p, i, r["event_key"], r) for i, found in fits.items() for p, r in found], theirs)
    return out


def build(name: str, rows: list, by_date: dict) -> bytes:
    """The CSV of a dataset. The one of 11footy needs the others already written."""
    archive, _, _, sha = DATASETS[name]
    path = RAW / archive
    for file, expected in ((path, sha),) if sha else ((path / part, h) for part, h in (footy_files() if name == FOOTY else FOTMOB).items()):
        if hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Huella inesperada: {file}")
    with zipfile.ZipFile(path) if path.suffix == ".zip" else nullcontext(path) as z:
        seen, shots = set(), []
        for shot in READERS[name](z):
            key = shot and (shot["match"], shot["minute"], shot["player"], shot["zone"])
            if shot and key not in seen:  # some matches repeat their commentary
                seen.add(key)
                shots.append(shot)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    seasonal = name == SEASONAL
    w.writerow((*CSV_FIELDS, DIVE) if seasonal else CSV_FIELDS)
    pairs = tie_seasons(shots, rows) if seasonal else tie(shots, by_date, DAYS.get(name, 1))
    if name == FOOTY:
        # Without StatsBomb, so that this file still fills those gaps if that one is withdrawn.
        others = {k: {s: z for s, z in v.items() if not s.endswith((FOOTY, STATSBOMB))} for k, v in load_zones(ROOT).items()}
        pairs = [(row, s) for row, s in pairs if not row["event_key"].startswith("wy:") and adds(s, row, others.get(row["event_key"], {}))]
    for row, s in sorted(pairs, key=lambda p: p[0]["event_key"]):
        side, height, target = classify(s["zone"], s["scored"])
        w.writerow([row["event_key"], s["match"], s["season"][2] if seasonal else s["date"], s["minute"], s["player"],
                    s["zone"], side, height, s["foot"], target, s["url"], *([s[DIVE]] if seasonal else [])])
    return out.getvalue().encode("utf-8")


def check_reports(zones: dict) -> int:
    """The shots read by hand only fill gaps, and each carries its page and its words."""
    n = 0
    for key, sources in zones.items():
        for rel, z in sources.items():
            if rel.endswith(REPORTS):
                n += 1
                measured = sources.get(f"config/history/{STATSBOMB}")  # came later: it must say the same
                if any(o["side"] for s, o in sources.items() if s != rel and o is not measured) or measured and measured["side"] != z["side"]:
                    raise SystemExit(f"{rel}: {key} ya tiene lado en otra fuente")
                if not z["side"] or z[DIVE] not in ("", *SIDES.values()) or not z["words"].strip() or not z["evidence_url"].startswith("http"):
                    raise SystemExit(f"{rel}: {key} está incompleta")
    return n


def check_rows(rows: list) -> None:
    """What can be proved without the archives."""
    ours = {r["event_key"]: r for r in rows}
    for key, sources in load_zones(ROOT).items():
        for rel, z in sources.items():
            row = ours.get(key)
            if row is None:
                raise SystemExit(f"{rel}: {key} no existe")
            scored = row["outcome"] in ("goal", "goal_inferred")
            if rel.endswith(SEASONAL):  # the score before the shot and the side of the draw are only in the archive
                shot = dict(player=z["source_player"], season=(key[:2], None, z["source_date"]))
                if (key.split(":")[1] != z["source_date"] or not seasonal_name(shot, row) or z[DIVE] not in SIDES.values()
                        or abs(int(z["source_minute"]) - row["base_minute"]) > 10):
                    raise SystemExit(f"{rel}: {key} no cumple la regla de cruce")
                if (z["side"], z["height"], z["target"]) != classify(z["source_zone"], scored):
                    raise SystemExit(f"{rel}: {key} no sale de «{z['source_zone']}»")
                continue
            shot = dict(date=z["source_date"], player=z["source_player"], minute=int(z["source_minute"]),
                        scored=scored, home=None, away=None)
            if pair_score(shot, row, DAYS.get(Path(rel).name, 1), LATE if scored else MAX_MINUTES) is None:
                raise SystemExit(f"{rel}: {key} no cumple la regla de cruce")
            if (z["side"], z["height"], z["target"]) != classify(z["source_zone"], scored):
                raise SystemExit(f"{rel}: {key} no sale de «{z['source_zone']}»")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if {f"config/history/{n}" for n in (*DATASETS, REPORTS)} != ZONE_SOURCES.keys():
        raise SystemExit("DATASETS y ZONE_SOURCES no coinciden")
    rows = our_rows()
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["local_date"]].append(r)
    if args.check:
        check_rows(rows)
        print(f"{REPORTS}: {check_reports(load_zones(ROOT))} tiros leídos a mano")
        print(f"{SHOOTOUT_ZONES}: {check_shootouts()} tiros de tanda")
    here = [name for name in DATASETS if not args.check or (RAW / DATASETS[name][0]).exists()]
    with ProcessPoolExecutor(3) as pool:
        built = {name: pool.submit(build, name, rows, by_date) for name in here if name != FOOTY}
    for name in DATASETS:
        path = ROOT / "config/history" / name
        if name not in here:
            print(f"{name}: reglas comprobadas; sin el archivo original no se regenera")
            continue
        data = built[name].result() if name in built else build(name, rows, by_date)
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f"{name} no coincide con lo regenerado")
        else:
            path.write_bytes(data)
        lines = list(csv.DictReader(io.StringIO(data.decode())))
        print(f"{name}: {len(lines)} tiros, {dict(Counter(r['side'] or 'sin lado' for r in lines))}")
    if "shot_zones_statsbomb.csv" in here:
        data = build_shootouts()
        if not args.check:
            (ROOT / SHOOTOUT_ZONES).write_bytes(data)
        elif (ROOT / SHOOTOUT_ZONES).read_bytes() != data:
            raise SystemExit(f"{SHOOTOUT_ZONES} no coincide con lo regenerado")
    print("OK")


if __name__ == "__main__":
    main()
