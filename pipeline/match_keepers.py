"""Who was in goal at each league penalty, from public line-ups: one CSV per source.

Built by scripts/build_match_keepers.py, except DECISIONS: the penalties that no line-up settles, read one
by one in a match report or a club's own record, with its address and what it says. Each source keeps its own file so that it can be allowed or
withdrawn by itself in config/rights/sources_rights.json. They only fill the penalties whose
goalkeeper no other source gives.
"""
import csv
from pathlib import Path

# In order of preference: the first one that knows the match gives the name of the method.
DECISIONS = "config/history/keeper_decisions.csv"
KEEPER_SOURCES = (
    DECISIONS,
    "config/history/match_keepers_transfermarkt.csv",
    "config/history/match_keepers_espn.csv",
    "config/history/match_keepers_11footy.csv",
)
METHODS = {"starter": "lineup+schoch_subs", "substitute": "lineup_sub+schoch_subs",
           "documented": "documented_report", "outfield": "emergency+documented"}
PEOPLE = "config/history/match_keeper_people.csv"


def load_match_keepers(root: Path) -> dict:
    """{event_key: {source path: row}} for the files that exist."""
    found = {}
    for rel in KEEPER_SOURCES:
        path = root / rel
        if path.exists():
            with path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    found.setdefault(row["event_key"], {})[rel] = row
    return found


def keeper_of(rows: dict) -> tuple | None:
    """(person_id, method). None when no source tells or two line-ups name different goalkeepers.

    A decision settles what the line-ups leave open, so it goes first.
    """
    told = [rows[DECISIONS]] if DECISIONS in rows else [rows[s] for s in KEEPER_SOURCES if s in rows]
    if len({r["person_id"] for r in told}) != 1:
        return None
    return told[0]["person_id"], METHODS[told[0]["role"]]


def keeper_allowed(rows: dict, permitted: set) -> tuple | None:
    """keeper_of with the permitted sources only. None too when they name someone whom the rest correct."""
    told, best = keeper_of({s: r for s, r in rows.items() if s in permitted}), keeper_of(rows)
    return told if told and (best is None or told[0] == best[0]) else None
