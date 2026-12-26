"""Where each league penalty went, outside the Wyscout season: one CSV per source.

Built by scripts/build_shot_zones.py. Each source keeps its own file so that it can be allowed or
withdrawn by itself in config/rights/sources_rights.json. Sides are the taker's: the author of the
hand-made 2016/17 file states it, and the commentary and Wyscout use the same left and right. The
hand-made 2020-24 file agrees with the commentary (tests/test_shot_zones.py).

The match reports of 2002 to 2012 were read one by one: a person kept the words that name a side of the
goalkeeper, turned into the taker's, or the middle.

The coordinates (2020/21 to 2024/25) are metres on the goal line. CENTRE and MIDDLE are where the words of
the commentary change: with them, each side and height it tells comes out of the coordinates (same tests).
"""
import csv
import re
from pathlib import Path

# In order of preference when several sources describe the same shot.
ZONE_SOURCES = {
    "config/history/shot_zones_espn_european.csv": "match_commentary",
    "config/history/shot_zones_espn_2024.csv": "match_commentary",
    "config/history/shot_zones_football_events.csv": "match_commentary",
    "config/history/shot_zones_fotmob.csv": "shot_coordinates",
    "config/history/shot_zones_statsbomb.csv": "shot_coordinates",
    "config/history/shot_zones_premier_2016.csv": "manual_video",
    "config/history/shot_zones_arede.csv": "manual_video",
    "config/history/shot_zones_reports.csv": "match_report",
    "config/history/shot_zones_11footy.csv": "event_list",
}
ZONE_FIELDS = ("side", "height", "foot", "target")
CSV_FIELDS = ("event_key", "source_match_id", "source_date", "source_minute", "source_player",
              "source_zone", *ZONE_FIELDS, "evidence_url")
# Kicks of international shoot-outs, by the event_key of pipeline/tournaments_shootouts.py.
SHOOTOUT_ZONES = "config/history/shootout_zones_statsbomb.csv"
DIVE = "keeper_side"  # extra column of the files that also say where the goalkeeper went
SIDES = {"left": "left", "right": "right", "centre": "center"}
ENDED = {"scored": "goal", "saved": "goal", "woodwork": "post", "missed": "out"}  # the event list: no side
CENTRE, MIDDLE = 1.40, 1.24  # metres from the centre of the goal, and from the ground
MEASURED = re.compile(r"(goal|saved|post|out), (\d+\.\d\d) m (left|right), (\d+\.\d\d) m high")


def classify(zone: str, scored: bool) -> tuple:
    """(side, height, target) for the provider's own words. Unknown parts stay empty, never guessed."""
    inside = "goal" if scored else None
    if m := re.fullmatch(r"(bottom|top) (left|right) corner", zone):
        return SIDES[m[2]], "low" if m[1] == "bottom" else "high", "goal"
    if m := re.fullmatch(r"wide of the (bottom|top) (left|right) corner", zone):
        return m[2], "low" if m[1] == "bottom" else "high", "out"
    if m := re.fullmatch(r"(high |top |low )?centre of the goal", zone):
        return "center", {None: "", "low ": "low"}.get(m[1], "high"), "goal"
    if m := re.fullmatch(r"(left|right) post", zone):
        return m[1], "", "post"
    if zone == "bar":
        return "", "high", "post"
    if m := re.fullmatch(r"(high and wide|wide) to the (left|right)", zone):
        return m[2], "high" if m[1].startswith("high") else "", "out"
    if zone == "too high":
        return "", "high", "out"
    if zone in ENDED:
        return "", "", ENDED[zone]
    if m := MEASURED.fullmatch(zone):
        return (m[3] if float(m[2]) > CENTRE else "center", "high" if float(m[4]) > MIDDLE else "low",
                {"saved": "goal"}.get(m[1], m[1]))
    if m := re.fullmatch(r"saved to the (left|right)", zone):  # a report that tells no height
        return m[1], "", "goal"
    if m := re.fullmatch(r"kick (left|right|centre)", zone):  # hand-made file: side only
        return SIDES[m[1]], "", inside or ""
    raise ValueError(f"Zona desconocida: {zone}")


def load_zones(root: Path) -> dict:
    """{event_key: {source path: row}} for the files that exist."""
    found = {}
    for rel in ZONE_SOURCES:
        path = root / rel
        if path.exists():
            with path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    found.setdefault(row["event_key"], {})[rel] = row
    return found


MISSES = {"goal": "save_confirmed", "post": "woodwork", "out": "off_target"}


def miss_ending(rows: dict) -> tuple | None:
    """(outcome, method) of a penalty that was not scored: from the commentary or, if it is silent, from the
    coordinates or the event list. None if nobody tells or two commentaries differ.

    A shot described inside the goal and not scored is one the text calls "Penalty saved"
    (scripts/build_shot_zones.py stops if a text says otherwise).
    """
    for method in ("match_commentary", "shot_coordinates", "event_list"):
        told = {MISSES[rows[s]["target"]] for s, how in ZONE_SOURCES.items() if how == method and s in rows}
        if told:
            return (told.pop(), method) if len(told) == 1 else None
    return None


def miss_outcome(rows: dict) -> str | None:
    return (miss_ending(rows) or (None,))[0]


def dive(rows: dict) -> str | None:
    """Where the goalkeeper went, seen by the taker like the ball. Only what a source says, never from the ball."""
    return next((rows[s][DIVE] for s in ZONE_SOURCES if s in rows and rows[s].get(DIVE)), None)


def resolve(rows: dict) -> dict | None:
    """The zone of a shot from what its sources say. None when two commentaries disagree on the side.

    The side leads: the first source that gives one also gives height, foot and target, so a
    published zone never mixes two descriptions. Exceptions: when the commentary tells the height
    or the target but no side ("too high"), another file only adds what it leaves empty; and the
    coordinates, which are the same measure put in numbers, add the height and the foot of that same side.
    The event list never tells a side: it only adds the foot.
    """
    ordered = [rows[s] for s in ZONE_SOURCES if s in rows]
    if len({rows[s]["side"] for s, how in ZONE_SOURCES.items()
            if how == "match_commentary" and s in rows and rows[s]["side"]}) > 1:
        return None
    best = next((r for r in ordered if r["side"]), ordered[0] if ordered else None)
    if best is None:
        return None
    # Same order, so a commentary found before "best" is one without a side.
    first = ordered[0] if ordered[0]["target"] in ("out", "post") else best
    zone = {f: first[f] or best[f] or None for f in ZONE_FIELDS}
    for source, how in ZONE_SOURCES.items():
        if how == "shot_coordinates" and source in rows and rows[source]["side"] == zone["side"]:
            zone["height"] = zone["height"] or rows[source]["height"]
            zone["foot"] = zone["foot"] or rows[source]["foot"]
        if how == "event_list" and source in rows:
            zone["foot"] = zone["foot"] or rows[source]["foot"] or None
    return zone
