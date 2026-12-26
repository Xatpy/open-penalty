"""Every penalty kick of StatsBomb Open Data in the competitions of this archive, from one fixed commit.

Reads about 2,600 public match files and keeps only their penalties: the shot, the events tied to it and the
nicknames of those players, with the SHA-256 of each file read. It can be stopped and run again.
The result is data/raw/zones/statsbomb/penalties.json (not in git), which scripts/build_shot_zones.py reads.

StatsBomb's licence does not allow handing out the data: see config/rights/sources_rights.json.

Usage: python3 scripts/fetch_statsbomb.py
"""
import gzip
import hashlib
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/raw/zones/statsbomb"
COMMIT = "4b73468fc5b0f1950f9f66fada70ad3a4f9327cb"  # 2026-09-07
BASE = f"https://raw.githubusercontent.com/statsbomb/open-data/{COMMIT}/data/"
LEAGUES = {11: "LaLiga", 2: "Premier League", 9: "Bundesliga", 7: "Ligue 1", 12: "Serie A"}  # men, since 2000
TOURNAMENTS = {43: "World Cup", 55: "Euro", 72: "Women's World Cup", 223: "Copa America"}


def get(path: str) -> bytes:
    request = urllib.request.Request(BASE + path, headers={"Accept-Encoding": "gzip", "User-Agent": "Mozilla/5.0 (compatible; research)"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=60) as r:
                data = r.read()
                return gzip.decompress(data) if r.headers.get("Content-Encoding") == "gzip" else data
        except OSError:
            if attempt == 5:
                raise
            time.sleep(2 ** attempt)


def penalties(competition: str, season: str, match: dict) -> dict:
    """The penalties of one match, kept on disk so that a second run does not ask again."""
    part = FOLDER / "matches" / f"{match['match_id']}.json"
    if part.exists():
        return json.loads(part.read_text(encoding="utf-8"))
    raw = get(f"events/{match['match_id']}.json")
    events = json.loads(raw)
    by_id = {e["id"]: e for e in events}
    kicks = [{"shot": e, "related": [by_id[i] for i in e.get("related_events", []) if i in by_id]}
             for e in events if e["type"]["name"] == "Shot" and e["shot"]["type"]["name"] == "Penalty"]
    names = {}
    if kicks:
        named = {e["player"]["id"] for k in kicks for e in (k["shot"], *k["related"]) if "player" in e}
        names = {str(p["player_id"]): p["player_nickname"] for team in json.loads(get(f"lineups/{match['match_id']}.json"))
                 for p in team["lineup"] if p["player_id"] in named and p["player_nickname"]}
    found = {"match_id": match["match_id"], "competition": competition, "season": season, "date": match["match_date"],
             "stage": match["competition_stage"]["name"], "home": next(v for k, v in match["home_team"].items() if k.endswith("name")),
             "away": next(v for k, v in match["away_team"].items() if k.endswith("name")),
             "score": [match["home_score"], match["away_score"]], "sha256": hashlib.sha256(raw).hexdigest(),
             "nicknames": names, "penalties": kicks}
    temporary = part.with_suffix(".tmp")
    temporary.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    temporary.replace(part)
    return found


def main():
    (FOLDER / "matches").mkdir(parents=True, exist_ok=True)
    wanted = []
    for c in json.loads(get("competitions.json")):
        league = LEAGUES.get(c["competition_id"]) if c["competition_gender"] == "male" and c["season_name"][:4] >= "2000" else None
        name = league or TOURNAMENTS.get(c["competition_id"])
        if name:
            wanted += [(name, c["season_name"], m) for m in json.loads(get(f"matches/{c['competition_id']}/{c['season_id']}.json"))]
    print(len(wanted), "partidos", flush=True)
    with ThreadPoolExecutor(8) as pool:
        found = [m for m in pool.map(lambda job: penalties(*job), wanted) if m["penalties"]]
    found.sort(key=lambda m: m["match_id"])
    data = json.dumps(found, ensure_ascii=False, sort_keys=True).encode()
    (FOLDER / "penalties.json").write_bytes(data)
    print(len(found), "partidos con", sum(len(m["penalties"]) for m in found), "lanzamientos; SHA-256", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
