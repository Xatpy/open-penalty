"""Wyscout Open Data shootouts (World Cup 2018, Euro 2016): extraction, IFAB state verification, export (E4: OP-04.02, OP-04.03 / T02)."""
import csv
import json
from pathlib import Path

from .keepers import MatchClock, Participation, SubstitutionEvent, resolve_keeper
from .metrics import export_filtered_csv
from .reconcile import clean, outcome as classify_outcome
from .shootouts import ShootoutExecution, ShootoutTurn, evaluate_shootout
from .sources import archive_rows

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW = ROOT / "data/raw"

# prefix -> (archive member suffix, provider competition, season, collection, public label)
WYSCOUT_TOURNAMENTS = {
    "wc2018": ("World_Cup", "World Cup", "2018", "world_cup_2018_shootouts", "Mundial 2018"),
    "euro2016": ("European_Championship", "European Championship", "2016", "euro_2016_shootouts", "UEFA Euro 2016"),
}


def _load_zones(raw_dir: Path) -> dict[int, tuple[str, str, str]]:
    zones = {}
    with (raw_dir / "tags2name.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tag = int(row["Tag"])
            if 1201 <= tag <= 1223:
                if tag == 1203:
                    zones[tag] = ("goal", "center", "center")
                else:
                    target, height, side = row["Description"].lower().split()[1:]
                    zones[tag] = (target, height, side)
    return zones


def extract_wc2018_shootouts(raw_dir: Path = DEFAULT_RAW) -> dict:
    """Extract and verify the 4 World Cup 2018 penalty shootouts strictly from CC BY 4.0 Wyscout files (T02)."""
    return extract_wyscout_shootouts("wc2018", raw_dir)


def extract_wyscout_shootouts(prefix: str, raw_dir: Path = DEFAULT_RAW) -> dict:
    """Extract and verify every shootout of one Wyscout tournament archive (CC BY 4.0)."""
    archive, competition, season, collection, _ = WYSCOUT_TOURNAMENTS[prefix]
    players = {p["wyId"]: p for p in json.loads((raw_dir / "players.json").read_text(encoding="utf-8"))}
    wc_matches = {m["wyId"]: m for m in archive_rows(raw_dir / "matches.zip", f"matches_{archive}.json")}
    zones = _load_zones(raw_dir)

    # Collect shootout shots (matchPeriod == 'P', subEventId == 35) with immediately following event
    by_match: dict[int, list[tuple[dict, dict | None]]] = {}
    pending = None
    for row in archive_rows(raw_dir / "e.zip", f"events_{archive}.json"):
        if pending is not None:
            by_match.setdefault(pending["matchId"], []).append((pending, row))
            pending = None
        if row["subEventId"] == 35 and row["matchPeriod"] == "P":
            pending = row
    if pending is not None:
        by_match.setdefault(pending["matchId"], []).append((pending, None))

    shootouts = []
    flat_kicks = []

    for mid, pairs in sorted(by_match.items()):
        m = wc_matches[mid]
        label_clean = clean(m["label"])
        teams_part = label_clean.rsplit(", ", 1)[0]
        home_name, away_name = teams_part.split(" - ")
        sides = {td["side"]: td for td in m["teamsData"].values()}
        team_names = {
            sides["home"]["teamId"]: home_name,
            sides["away"]["teamId"]: away_name,
        }
        team_data_by_id = {td["teamId"]: td for td in m["teamsData"].values()}

        # Build defending active keeper per team at start of shootout (period='P', after all 120' subs)
        def _active_gk_for_shootout(def_tid: int) -> tuple[int | None, str]:
            form = team_data_by_id[def_tid]["formation"]
            parts = []
            seen = set()
            for r in form.get("lineup") or []:
                pid = r["playerId"]
                seen.add(pid)
                p = players.get(pid)
                parts.append(Participation(pid, p["role"]["code2"] if p else "UNKNOWN", starter=True))
            for r in form.get("bench") or []:
                pid = r["playerId"]
                if pid not in seen:
                    seen.add(pid)
                    p = players.get(pid)
                    parts.append(Participation(pid, p["role"]["code2"] if p else "UNKNOWN", starter=False))
            subs = []
            sraw = form.get("substitutions")
            if sraw not in (None, "null"):
                for s in sraw:
                    # Any sub during 1H/2H/ET occurred before period 'P'
                    subs.append(SubstitutionEvent(s["playerOut"], s["playerIn"], MatchClock("2H", int(s["minute"]), 0)))
            res = resolve_keeper(parts, subs, [], MatchClock("P", 120, 0, precision="period_only", raw_label="P"))
            return res.keeper_id, res.method

        # Order kicks strictly by Wyscout eventSec within period 'P'
        pairs_sorted = sorted(pairs, key=lambda pair: (float(pair[0]["eventSec"]), int(pair[0]["id"])))

        team_ordinals: dict[str, int] = {home_name: 0, away_name: 0}
        turns_for_engine: list[ShootoutTurn] = []
        kicks_detail: list[dict] = []

        for gturn, (shot, nxt) in enumerate(pairs_sorted, 1):
            att_tid = shot["teamId"]
            def_tid = sides["away"]["teamId"] if att_tid == sides["home"]["teamId"] else sides["home"]["teamId"]
            att_name = team_names[att_tid]
            def_name = team_names[def_tid]
            team_ordinals[att_name] += 1

            tags = {t["id"] for t in shot["tags"]}
            is_goal = 101 in tags
            zone_tag = next(t for t in tags if 1201 <= t <= 1223)
            target, height, side = zones[zone_tag]
            foot = "left" if 401 in tags else ("right" if 402 in tags else None)

            taker_id = shot["playerId"]
            taker_name = clean(players[taker_id]["shortName"])

            # Defensive event validation (same match, rival, period 'P', 0-5s)
            related_ev = None
            keeper_id = None
            keeper_method = "unknown"
            lineup_gk, _ = _active_gk_for_shootout(def_tid)
            if (
                nxt is not None
                and nxt["eventId"] == 9
                and nxt["matchId"] == mid
                and nxt["teamId"] == def_tid
                and nxt["matchPeriod"] == "P"
                and 0.0 <= float(nxt["eventSec"]) - float(shot["eventSec"]) <= 5.0
            ):
                related_ev = nxt["id"]
                keeper_id = nxt["playerId"]
                keeper_method = "lineup+event" if keeper_id == lineup_gk else "event_conflict"
            elif lineup_gk is not None:
                keeper_id = lineup_gk
                keeper_method = "lineup"

            keeper_name = clean(players[keeper_id]["shortName"]) if keeper_id in players else None
            out = classify_outcome(is_goal, zone_tag, related_ev)
            engine_out = "goal" if out == "goal" else ("saved" if "save" in out else ("woodwork" if out == "woodwork" else "missed"))

            turns_for_engine.append(
                ShootoutTurn(
                    team=att_name,
                    team_ordinal=team_ordinals[att_name],
                    global_turn=gturn,
                    executions=[ShootoutExecution(1, taker_name, keeper_name, engine_out, is_valid=True)],
                )
            )
            kicks_detail.append({
                "shootout_id": f"{prefix}:{mid}",
                "event_key": f"wy:{shot['id']}",
                "wyscout_event_id": shot["id"],
                "match_id": mid,
                "local_date": m["dateutc"][:10],
                "match_label": label_clean,
                "home": home_name,
                "away": away_name,
                "global_turn": gturn,
                "team": att_name,
                "defending_team": def_name,
                "team_ordinal": team_ordinals[att_name],
                "event_sec": round(float(shot["eventSec"]), 2),
                "taker_id": taker_id,
                "taker": taker_name,
                "keeper_id": keeper_id,
                "keeper": keeper_name,
                "keeper_method": keeper_method,
                "keeper_direction": None,
                "foot": foot,
                "provider_side": side,
                "height": height,
                "target": target,
                "outcome": out,
                "source_license": "CC-BY-4.0",
            })

        eval_state = evaluate_shootout(home_name, away_name, turns_for_engine, initial_series=5, order_known=True)
        if eval_state["status"] != "completed":
            raise ValueError(f"Tanda {mid} no terminó con ganador matemático: {eval_state}")

        for kick, step in zip(kicks_detail, eval_state["timeline"]):
            kick["series_round"] = step["series_round"]
            kick["sudden_death"] = step["sudden_death"]
            kick["score_before"] = f"{step['score_before'][home_name]}-{step['score_before'][away_name]}"
            kick["score_after"] = f"{step['score_after'][home_name]}-{step['score_after'][away_name]}"
            kick["decided_here"] = step["decided_here"]
            flat_kicks.append(kick)

        shootouts.append({
            "shootout_id": f"{prefix}:{mid}",
            "match_id": mid,
            "local_date": m["dateutc"][:10],
            "competition": competition,
            "season": season,
            "match_label": label_clean,
            "home": home_name,
            "away": away_name,
            "first_team": eval_state["first_team"],
            "winner": eval_state["winner"],
            "final_shootout_score": eval_state["scores"],
            "kicks_count": len(kicks_detail),
            "goals_count": sum(1 for k in kicks_detail if k["outcome"] == "goal"),
            "decided_at_turn": eval_state["decided_at_turn"],
            "source": "Pappalardo & Massucco (2019) Wyscout Open Data · CC BY 4.0",
            "kicks": kicks_detail,
        })

    return {
        "collection": collection,
        "license": "CC-BY-4.0",
        "shootouts_count": len(shootouts),
        "total_kicks": len(flat_kicks),
        "total_goals": sum(1 for k in flat_kicks if k["outcome"] == "goal"),
        "shootouts": shootouts,
        "kicks": flat_kicks,
    }


def export_wc2018_shootouts(out_dirs: list[Path], raw_dir: Path = DEFAULT_RAW) -> dict:
    data = extract_wc2018_shootouts(raw_dir)
    csv_cols = [
        "shootout_id", "event_key", "match_id", "local_date", "home", "away", "global_turn", "series_round",
        "sudden_death", "team", "defending_team", "team_ordinal", "score_before", "score_after",
        "decided_here", "taker_id", "taker", "keeper_id", "keeper", "keeper_method", "foot",
        "provider_side", "height", "target", "outcome", "source_license",
    ]
    csv_text = export_filtered_csv(data["kicks"], csv_cols, spreadsheet_safe=True)
    for d in out_dirs:
        d.mkdir(parents=True, exist_ok=True)
        (d / "shootouts_wc2018.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (d / "shootouts_wc2018.csv").write_text(csv_text, encoding="utf-8")
    return {
        "shootouts_count": data["shootouts_count"],
        "total_kicks": data["total_kicks"],
        "total_goals": data["total_goals"],
        "summary": [
            {
                "match": s["match_label"],
                "first_team": s["first_team"],
                "winner": s["winner"],
                "score": s["final_shootout_score"],
                "kicks": s["kicks_count"],
                "goals": s["goals_count"],
            }
            for s in data["shootouts"]
        ],
    }


if __name__ == "__main__":
    res = export_wc2018_shootouts([ROOT / "data/reports/e4", ROOT / "web/data/demo", ROOT / "dist/public-v1"])
    print(json.dumps(res, indent=2, ensure_ascii=False))
