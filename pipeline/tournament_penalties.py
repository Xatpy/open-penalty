"""In-match penalties of international tournaments, apart from the leagues.

Euro 2016 and World Cup 2018 come from Wyscout (CC BY 4.0), read here; the later ones from StatsBomb, already in
config/history/tournament_penalties_statsbomb.csv (scripts/build_tournament_penalties.py). For Wyscout:

Shootout kicks (period 'P') belong to the shootout collection and are excluded here. Every match is
reconciled twice inside the archive: goals counted from events must equal the final score in
matches.zip, and each penalty goal must be one of those goals. Keeper identity reuses the league
rule: active lineup goalkeeper, confirmed by the defending keeper event that follows the kick.
"""
import csv
import json
from collections import Counter
from pathlib import Path

from .metrics import export_filtered_csv
from .reconcile import clean, keeper_for, outcome, require, shots
from .sources import archive_rows
from .wc2018_shootouts import DEFAULT_RAW, WYSCOUT_TOURNAMENTS, _load_zones

ROOT = Path(__file__).resolve().parents[1]
DOI = "https://doi.org/10.6084/m9.figshare.7770599.v1"
PERIOD_OFFSET = {"1H": 1, "2H": 46, "E1": 91, "E2": 106}
PERIOD_END = {"1H": 45, "2H": 90, "E1": 105, "E2": 120}
# Publicly documented totals used as acceptance constants (awarded, scored).
EXPECTED = {"euro2016": (12, 8), "wc2018": (29, 22)}
# The same, from StatsBomb. UEFA counts 17 at Euro 2020 and 12 at Euro 2024.
STATSBOMB_CSV = "config/history/tournament_penalties_statsbomb.csv"
STATSBOMB_LICENSE = "StatsBomb Open Data"
STATSBOMB_TOTALS = {"Mundial femenino 2019": (26, 18), "UEFA Euro 2020": (17, 9), "Mundial 2022": (23, 17),
                    "Mundial femenino 2023": (27, 20), "UEFA Euro 2024": (12, 9), "Copa América 2024": (10, 6)}
CSV_COLS = [
    "event_key", "competition", "season", "stage", "local_date", "match_id", "match_label",
    "home", "away", "team", "defending_team", "period", "minute", "clock",
    "taker_id", "taker", "keeper_id", "keeper", "keeper_method", "foot",
    "provider_side", "height", "target", "outcome", "source_license", "reference_url",
]


def _clock(period: str, seconds: float) -> tuple[int, str]:
    minute = int(seconds // 60) + PERIOD_OFFSET[period]
    end = PERIOD_END[period]
    return minute, (f"{end}+{minute - end}'" if minute > end else f"{minute}'")


def _event_goals(events_by_match: dict[int, list[dict]], match: dict) -> Counter:
    """Goals per team from events: shots/free kicks tagged 101 plus opponents' own goals (102)."""
    team_ids = [int(t) for t in match["teamsData"]]
    goals = Counter({t: 0 for t in team_ids})
    for ev in events_by_match.get(match["wyId"], []):
        if ev["matchPeriod"] == "P":
            continue
        tags = {t["id"] for t in ev["tags"]}
        if 101 in tags and ev["eventId"] in (3, 10):
            goals[ev["teamId"]] += 1
        if 102 in tags:
            goals[next(t for t in team_ids if t != ev["teamId"])] += 1
    return goals


def extract_tournament_penalties(prefix: str, raw_dir: Path = DEFAULT_RAW) -> dict:
    archive, _, season, _, label = WYSCOUT_TOURNAMENTS[prefix]
    players = {p["wyId"]: p for p in json.loads((raw_dir / "players.json").read_text(encoding="utf-8"))}
    zones = _load_zones(raw_dir)
    matches = {m["wyId"]: m for m in archive_rows(raw_dir / "matches.zip", f"matches_{archive}.json")}
    events_by_match: dict[int, list[dict]] = {}
    kicks = []

    def rows():
        for row in archive_rows(raw_dir / "e.zip", f"events_{archive}.json"):
            events_by_match.setdefault(row["matchId"], []).append(row)
            yield row

    for shot, following, sent_off in shots(rows()):
        period = shot["matchPeriod"]
        if period == "P":
            continue
        require(period in PERIOD_OFFSET, (shot["id"], period))
        mid, team, pid = shot["matchId"], shot["teamId"], shot["playerId"]
        m = matches[mid]
        teams = {td["teamId"]: td for td in m["teamsData"].values()}
        sides = {td["side"]: td["teamId"] for td in m["teamsData"].values()}
        home, away = clean(m["label"]).rsplit(", ", 1)[0].split(" - ")
        names = {sides["home"]: home, sides["away"]: away}
        defending = next(t for t in teams if t != team)
        minute, clock = _clock(period, float(shot["eventSec"]))
        tags = {t["id"] for t in shot["tags"]}
        goal = 101 in tags
        zone, = tags.intersection(range(1201, 1224))
        foot_tag = tags.intersection({401, 402})
        foot = ("left" if 401 in foot_tag else "right") if foot_tag else None
        keeper, method, related = keeper_for(teams[defending]["formation"], players, minute, period,
                                             sent_off, shot, following)
        require(keeper is not None, (shot["id"], "portero no resuelto"))
        target, height, side = zones[zone]
        kicks.append({
            "event_key": f"wy:{shot['id']}",
            "collection": f"{prefix}_in_match_penalties",
            "competition": label,
            "season": season,
            "stage": f"Fase de grupos · Jornada {m['gameweek']}" if m["gameweek"] else "Fase eliminatoria",
            "local_date": m["dateutc"][:10],
            "match_id": mid,
            "match_label": clean(m["label"]),
            "home": home,
            "away": away,
            "team": names[team],
            "defending_team": names[defending],
            "period": period,
            "minute": minute,
            "clock": clock,
            "event_sec": round(float(shot["eventSec"]), 2),
            "taker_id": pid,
            "taker": clean(players[pid]["shortName"]),
            "keeper_id": keeper,
            "keeper": clean(players[keeper]["shortName"]),
            "keeper_method": method,
            "foot": foot,
            "provider_side": side,
            "height": height,
            "target": target,
            "outcome": outcome(goal, zone, related),
            "source_license": "CC-BY-4.0",
            "reference_url": DOI,
        })

    # Second check: each penalty goal fits inside the event goal count, which equals the official score.
    penalty_goals = Counter((k["match_id"], k["team"]) for k in kicks if k["outcome"] == "goal")
    for mid in {k["match_id"] for k in kicks}:
        m = matches[mid]
        counted = _event_goals(events_by_match, m)
        teams_part, score_part = clean(m["label"]).rsplit(", ", 1)
        home, away = teams_part.split(" - ")
        label_score = dict(zip(("home", "away"), map(int, score_part.split(" (")[0].split(" - "))))
        for td in m["teamsData"].values():
            # scoreET is cumulative in some matches and extra-time-only in others; the label is final.
            official = label_score[td["side"]]
            require(official == max(td["score"], td["scoreET"]), (mid, td["side"], official))
            require(counted[td["teamId"]] == official, (mid, td["teamId"], counted, official))
            name = home if td["side"] == "home" else away
            require(penalty_goals[(mid, name)] <= official, (mid, name))

    kicks.sort(key=lambda k: (k["local_date"], k["match_id"], list(PERIOD_OFFSET).index(k["period"]), k["event_sec"]))
    total, goals = len(kicks), sum(k["outcome"] == "goal" for k in kicks)
    require((total, goals) == EXPECTED[prefix], (prefix, total, goals))
    return {"competition": label, "season": season, "kicks": kicks, "total_kicks": total, "total_goals": goals}


def read_statsbomb(path: Path) -> list[dict]:
    """[{competition, kicks...}], in the shape of extract_tournament_penalties."""
    with path.open(encoding="utf-8", newline="") as f:
        rows = [{**{k: v or None for k, v in r.items()}, "match_id": int(r["match_id"]), "minute": int(r["minute"]),
                 "collection": "statsbomb_in_match_penalties"} for r in csv.DictReader(f)]
    parts = []
    for name, expected in STATSBOMB_TOTALS.items():
        kicks = [r for r in rows if r["competition"] == name]
        total, goals = len(kicks), sum(k["outcome"] == "goal" for k in kicks)
        require((total, goals) == expected, (name, total, goals))
        parts.append({"competition": name, "season": kicks[0]["season"], "kicks": kicks, "total_kicks": total, "total_goals": goals})
    require(sum(p["total_kicks"] for p in parts) == len(rows), "torneos sin total esperado")
    return parts


def build_tournament_penalties(raw_dir: Path = DEFAULT_RAW, statsbomb: Path | None = ROOT / STATSBOMB_CSV) -> dict:
    """`statsbomb` is None when that source may not be published."""
    parts = [extract_tournament_penalties(prefix, raw_dir) for prefix in EXPECTED]
    parts += read_statsbomb(statsbomb) if statsbomb else []
    kicks = sorted((k for p in parts for k in p["kicks"]), key=lambda k: (k["local_date"], k["event_key"]))
    require(len({k["event_key"] for k in kicks}) == len(kicks), "claves duplicadas")
    return {
        "collection": "international_tournaments_in_match",
        "license": " / ".join(sorted({k["source_license"] for k in kicks})),
        "source": "Pappalardo & Massucco (2019) Wyscout Open Data · CC BY 4.0" + (" / StatsBomb Open Data" if statsbomb else ""),
        "competitions": [p["competition"] for p in parts],
        "total_kicks": len(kicks),
        "total_goals": sum(k["outcome"] == "goal" for k in kicks),
        "by_competition": {p["competition"]: {"kicks": p["total_kicks"], "goals": p["total_goals"]} for p in parts},
        "kicks": kicks,
    }


def export_tournament_penalties(out_dir: Path, raw_dir: Path = DEFAULT_RAW, statsbomb: Path | None = ROOT / STATSBOMB_CSV) -> dict:
    data = build_tournament_penalties(raw_dir, statsbomb)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "tournament_penalties.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "tournament_penalties.csv").write_text(
        export_filtered_csv(data["kicks"], CSV_COLS, spreadsheet_safe=True), encoding="utf-8")
    return {k: data[k] for k in ("competitions", "total_kicks", "total_goals", "by_competition")}


if __name__ == "__main__":
    print(json.dumps(export_tournament_penalties(ROOT / "data/reports/e4"), indent=2, ensure_ascii=False))
