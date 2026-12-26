"""League seasons that the base (Schoch) does not have yet: matches, changes of goalkeeper and penalties.

Built from 11footy by scripts/build_recent_seasons.py. The three files stand or fall together: without
permission for one of them the season is not published (config/rights/sources_rights.json).
"""
import csv
from collections import defaultdict
from pathlib import Path

MATCHES = "config/history/recent_matches.csv"
INCIDENTS = "config/history/recent_incidents.csv"
PENALTIES = "config/history/recent_penalties.csv"
SOURCE_ID = "11footy_recent_seasons"  # in the registry of rights
INITIAL = "name_before_recent_seasons"  # v2_person_external_ids: the name with an initial that this source completed


def _rows(path: Path) -> list:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_recent(root: Path) -> list:
    """The matches, each with the incidents about its goalkeepers in the words of the base."""
    incidents = defaultdict(list)
    for r in _rows(root / INCIDENTS):
        incident = dict(team=r["side"], minute=f"{r['minute']}'", incident_type=r["kind"])
        incident |= dict(player_name=r["player"]) if r["kind"] == "Red Card" else dict(player_out=r["player"], player_in=r["player_in"])
        incidents[r["event_key"].rsplit(":", 1)[0]].append(incident)
    found = []
    for r in _rows(root / MATCHES):
        league, season, match = r["event_key"].split(":")
        found.append(dict(prefix=r["event_key"], league=league, season=season, year=int(season[:4]), match=match, date=r["date"],
                          home=r["home"], away=r["away"], score=(int(r["home_goals"]), int(r["away_goals"])),
                          incidents=incidents[r["event_key"]]))
    return found
