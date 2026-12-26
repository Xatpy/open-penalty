"""Unified tournament shootout builder & IFAB validator (E4).

Sources: Wyscout CC BY 4.0 (Euro 2016, WC 2018), curated Euro 2020 / WC 2022 / Euro 2024 and the
curated historical lists (men's and women's World Cup, Euro, Copa America 1976-2026).
"""
import csv
import json
from pathlib import Path

from .metrics import export_filtered_csv
from .shootouts import ShootoutExecution, ShootoutTurn, evaluate_shootout
from .wc2018_shootouts import WYSCOUT_TOURNAMENTS, extract_wyscout_shootouts
from .zones import SHOOTOUT_ZONES, ZONE_FIELDS

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW = ROOT / "data/raw"
DEFAULT_CURATED = ROOT / "config/shootouts/tournaments_2020_2024.json"
DEFAULT_HISTORY = ROOT / "config/shootouts/historical_lists.json"
DEFAULT_ZONES = ROOT / SHOOTOUT_ZONES
ZONE_COLUMNS = {"side": "provider_side", "evidence_url": "zone_url"}  # names there -> names in the published kick

ALL_SHOOTOUT_CSV_COLS = [
    "shootout_id", "competition", "season", "stage", "local_date", "match_label",
    "global_turn", "series_round", "sudden_death", "team_ordinal", "team",
    "defending_team", "taker", "keeper", "keeper_method",
    "outcome", "score_before", "score_after", "decided_here",
    "foot", "provider_side", "height", "target", "event_key", "reference_url", "zone_url", "note",
]


def build_curated_shootouts(curated_path: Path = DEFAULT_CURATED) -> dict:
    """Validate and expand curated tournament shootouts (Euro 2020, WC 2022, Euro 2024) through IFAB state machine."""
    raw_cfg = json.loads(curated_path.read_text(encoding="utf-8"))
    if raw_cfg.get("budget_eur") != 0:
        raise ValueError("Presupuesto inválido en tandas")
    keeper_method = raw_cfg.get("keeper_method", "documented_lineup")
    shootouts_out = []
    flat_kicks = []

    for spec in raw_cfg["shootouts"]:
        home, away = spec["home"], spec["away"]
        first_team = spec["first_team"]
        second_team = away if first_team == home else home
        kicks_first = spec["kicks_by_team"][first_team]
        kicks_second = spec["kicks_by_team"][second_team]
        keepers = spec["keepers"]

        # Interleave alternating IFAB turns starting strictly from first_team
        turns: list[ShootoutTurn] = []
        turn_meta: list[dict] = []
        global_turn = 0
        max_rounds = max(len(kicks_first), len(kicks_second))
        for rnd_idx in range(max_rounds):
            for team_name, team_kicks in ((first_team, kicks_first), (second_team, kicks_second)):
                if rnd_idx >= len(team_kicks):
                    continue
                global_turn += 1
                k = team_kicks[rnd_idx]
                def_team = away if team_name == home else home
                keeper_name = keepers[def_team]
                turns.append(
                    ShootoutTurn(
                        team=team_name,
                        team_ordinal=rnd_idx + 1,
                        global_turn=global_turn,
                        executions=[
                            ShootoutExecution(
                                ordinal=1,
                                taker=k["taker"],
                                keeper=keeper_name,
                                outcome=k["outcome"],
                                is_valid=True,
                            )
                        ],
                    )
                )
                turn_meta.append({
                    "team": team_name,
                    "defending_team": def_team,
                    "taker": k["taker"],
                    "keeper": keeper_name,
                    "outcome": k["outcome"],
                    "note": k.get("note", ""),
                })

        ev = evaluate_shootout(home, away, turns, initial_series=5, order_known=True)
        if ev["status"] != "completed":
            raise ValueError(f"Shootout {spec['shootout_id']} did not finish cleanly: {ev['status']}")

        enriched_kicks = []
        for tl, meta in zip(ev["timeline"], turn_meta):
            ek = f"so:{spec['shootout_id']}:{tl['global_turn']}"
            row = {
                "shootout_id": spec["shootout_id"],
                "competition": spec["competition"],
                "season": spec["season"],
                "stage": spec["stage"],
                "local_date": spec["local_date"],
                "match_label": spec["match_label"],
                "global_turn": tl["global_turn"],
                "series_round": tl["series_round"],
                "sudden_death": tl["sudden_death"],
                "team_ordinal": tl["team_ordinal"],
                "team": meta["team"],
                "defending_team": meta["defending_team"],
                "taker": meta["taker"],
                "keeper": meta["keeper"],
                "keeper_method": keeper_method,
                "outcome": meta["outcome"],
                "score_before": f"{tl['score_before'][home]}-{tl['score_before'][away]}",
                "score_after": f"{tl['score_after'][home]}-{tl['score_after'][away]}",
                "decided_here": tl["decided_here"],
                "foot": None,
                "provider_side": None,
                "height": None,
                "target": None,
                "event_key": ek,
                "reference_url": spec["reference_url"],
                "zone_url": None,
                "note": meta["note"],
            }
            enriched_kicks.append(row)
            flat_kicks.append(row)

        shootouts_out.append({
            "shootout_id": spec["shootout_id"],
            "competition": spec["competition"],
            "season": spec["season"],
            "stage": spec["stage"],
            "local_date": spec["local_date"],
            "match_label": spec["match_label"],
            "home": home,
            "away": away,
            "first_team": first_team,
            "winner": ev["winner"],
            "final_shootout_score": ev["scores"],
            "decided_at_turn": ev["decided_at_turn"],
            "kicks_count": len(enriched_kicks),
            "goals_count": sum(1 for k in enriched_kicks if k["outcome"] == "goal"),
            "reference_url": spec["reference_url"],
            "kicks": enriched_kicks,
        })

    return {
        "shootouts_count": len(shootouts_out),
        "total_kicks": len(flat_kicks),
        "total_goals": sum(1 for k in flat_kicks if k["outcome"] == "goal"),
        "shootouts": shootouts_out,
        "kicks": flat_kicks,
    }


def build_all_shootouts(
    raw_dir: Path = DEFAULT_RAW,
    curated_path: Path = DEFAULT_CURATED,
    include_wc2018: bool = True,
    history_path: Path | None = DEFAULT_HISTORY,
    zones_path: Path | None = DEFAULT_ZONES,
) -> dict:
    """Combine Wyscout shootouts (Euro 2016, WC 2018), curated 2020-2024 and curated historical lists."""
    all_shootouts = []
    all_kicks = []

    for prefix in (WYSCOUT_TOURNAMENTS if include_wc2018 else ()):
        label, season = WYSCOUT_TOURNAMENTS[prefix][4], WYSCOUT_TOURNAMENTS[prefix][2]
        for s in extract_wyscout_shootouts(prefix, raw_dir)["shootouts"]:
            kicks_norm = []
            for k in s["kicks"]:
                kn = {
                    **k,
                    "competition": label,
                    "season": season,
                    "stage": "Fase eliminatoria",
                    "reference_url": "https://doi.org/10.6084/m9.figshare.7770599.v1",
                    "zone_url": "https://doi.org/10.6084/m9.figshare.7770599.v1",
                    "note": "",
                }
                kicks_norm.append(kn)
                all_kicks.append(kn)
            all_shootouts.append({
                "shootout_id": s["shootout_id"],
                "competition": label,
                "season": season,
                "stage": "Fase eliminatoria",
                "local_date": s["local_date"],
                "match_label": s["match_label"],
                "home": s["home"],
                "away": s["away"],
                "first_team": s["first_team"],
                "winner": s["winner"],
                "final_shootout_score": s["final_shootout_score"],
                "decided_at_turn": s["decided_at_turn"],
                "kicks_count": s["kicks_count"],
                "goals_count": s["goals_count"],
                "reference_url": "https://doi.org/10.6084/m9.figshare.7770599.v1",
                "kicks": kicks_norm,
            })

    if curated_path is not None:
        cur = build_curated_shootouts(curated_path)
        all_shootouts.extend(cur["shootouts"])
        all_kicks.extend(cur["kicks"])

    if history_path is not None:
        hist = build_curated_shootouts(history_path)

        def fingerprints(groups):
            return {(g["competition"], g["local_date"], tuple(k["outcome"] == "goal" for k in g["kicks"]))
                    for g in groups}
        if fingerprints(hist["shootouts"]) & fingerprints(all_shootouts):
            raise ValueError("Misma tanda importada desde dos fuentes")
        all_shootouts.extend(hist["shootouts"])
        all_kicks.extend(hist["kicks"])
    if zones_path is not None:
        with zones_path.open(encoding="utf-8", newline="") as f:
            zones = {r["event_key"]: r for r in csv.DictReader(f)}
        for kick in all_kicks:  # the same objects as in each shoot-out
            if (z := zones.get(kick["event_key"])) and not kick["provider_side"]:
                kick.update({ZONE_COLUMNS.get(f, f): z[f] or None for f in (*ZONE_FIELDS, "evidence_url")})
    if (len({s["shootout_id"] for s in all_shootouts}) != len(all_shootouts)
            or len({k["event_key"] for k in all_kicks}) != len(all_kicks)):
        raise ValueError("Tandas o turnos duplicados")
    for group in all_shootouts:
        for i, kick in enumerate(group["kicks"], 1):
            if not group["shootout_id"] or kick["shootout_id"] != group["shootout_id"] or kick["global_turn"] != i:
                raise ValueError("Turno huérfano o desordenado")
    all_shootouts.sort(key=lambda s: (s["local_date"], s["shootout_id"]))
    competitions = sorted({s["competition"] for s in all_shootouts})
    first_wins = sum(1 for s in all_shootouts if s["winner"] == s["first_team"])

    return {
        "collection": "international_tournaments_1976_2026",
        "competitions": competitions,
        "shootouts_count": len(all_shootouts),
        "total_kicks": len(all_kicks),
        "total_goals": sum(1 for k in all_kicks if k["outcome"] == "goal"),
        "first_kicker_wins": first_wins,
        "shootouts": all_shootouts,
        "kicks": all_kicks,
    }


def export_all_shootouts(
    out_dir: Path,
    raw_dir: Path = DEFAULT_RAW,
    curated_path: Path = DEFAULT_CURATED,
    include_wc2018: bool = True,
    history_path: Path | None = DEFAULT_HISTORY,
    zones_path: Path | None = DEFAULT_ZONES,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    data = build_all_shootouts(raw_dir=raw_dir, curated_path=curated_path, include_wc2018=include_wc2018,
                               history_path=history_path, zones_path=zones_path)
    (out_dir / "shootouts_all.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "shootouts_all.csv").write_text(
        export_filtered_csv(data["kicks"], ALL_SHOOTOUT_CSV_COLS, spreadsheet_safe=True),
        encoding="utf-8",
    )
    return {
        "competitions": data["competitions"],
        "shootouts_count": data["shootouts_count"],
        "total_kicks": data["total_kicks"],
        "total_goals": data["total_goals"],
        "first_kicker_wins": data["first_kicker_wins"],
    }


if __name__ == "__main__":
    print(json.dumps(export_all_shootouts(ROOT / "data/reports/e4"), indent=2, ensure_ascii=False))
