"""Who was in goal at each league penalty, from public line-ups: one CSV per source.

Built by scripts/build_match_keepers.py. Each source keeps its own file so that it can be allowed or
withdrawn by itself in config/rights/sources_rights.json. They only fill the penalties whose
goalkeeper no other source gives.
"""
import csv
from pathlib import Path

# In order of preference: the first one that knows the match gives the name of the method.
KEEPER_SOURCES = (
    "config/history/match_keepers_transfermarkt.csv",
    "config/history/match_keepers_espn.csv",
    "config/history/match_keepers_11footy.csv",
)
METHODS = {"starter": "lineup+schoch_subs", "substitute": "lineup_sub+schoch_subs"}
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
    """(person_id, method). None when no source tells or two of them name different goalkeepers."""
    told = [rows[s] for s in KEEPER_SOURCES if s in rows]
    if len({r["person_id"] for r in told}) != 1:
        return None
    return told[0]["person_id"], METHODS[told[0]["role"]]
