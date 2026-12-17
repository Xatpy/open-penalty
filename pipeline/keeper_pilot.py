"""E1 pilot utilities: deterministic 20-match sample (OP-01.08), Girona-Real Madrid resolution (OP-01.10), and evaluation metrics (OP-01.11)."""
import csv
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from .preflight import keeper_documents
from .keepers import (
    DisciplineEvent,
    MatchClock,
    Participation,
    SubstitutionEvent,
    blind_reprocess_wyscout_edition,
    resolve_keeper,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data/open-penalty.sqlite"
DEFAULT_RAW = ROOT / "data/raw"


def select_stratified_sample(
    season: str = "2018/19",
    schoch_filename: str = "spanien_la-liga-2018-2019.json",
    db_path: Path = DEFAULT_DB,
    raw_dir: Path = DEFAULT_RAW,
    target_size: int = 20,
    required_game_idxs: tuple[int, ...] = (362,),
) -> dict:
    """Select a deterministic, non-overlapping stratified sample of matches with penalties (OP-01.08 / K08).

    Strata (5 each, filled in order without replacement, deterministic order by (local_date, game_idx)):
    1. multi_penalty: matches with >1 penalty record (pinning required_game_idxs such as Girona-Real Madrid 362)
    2. non_goal: matches with at least one non-goal penalty outcome
    3. temporal_or_discipline: matches with stoppage-time penalty, red card, or substitution in penalty minute
    4. ordinary: remaining penalty matches
    """
    games = json.loads((raw_dir / schoch_filename).read_text(encoding="utf-8"))
    with closing(sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)) as db:
        rows = db.execute(
            """
            SELECT event_key, game_idx, incident_idx, local_date, home, away, team, clock, minute, raw_name, taker, outcome, method
            FROM laliga WHERE season=? ORDER BY local_date, game_idx, incident_idx
            """,
            (season,),
        ).fetchall()

    by_match: dict[int, list[tuple]] = {}
    for r in rows:
        by_match.setdefault(r[1], []).append(r)

    records = []
    for gidx, pens in sorted(by_match.items(), key=lambda kv: (kv[1][0][3], kv[0])):
        g = games[gidx]
        incs = g["incident"]["incidents"]
        pen_clocks = {p[7] for p in pens}
        has_red = any(x.get("incident_type") == "Red Card" for x in incs)
        has_added = any("+" in p[7] for p in pens)
        has_same_min_sub = any(
            x.get("incident_type") in ("Substitution", "Substitution - Out", "Substitution - In")
            and x.get("minute") in pen_clocks
            for x in incs
        )
        has_non_goal = any(p[11] not in ("goal", "goal_inferred") for p in pens)
        records.append({
            "season": season,
            "game_idx": gidx,
            "local_date": pens[0][3],
            "home": pens[0][4],
            "away": pens[0][5],
            "score": f"{g['GH']}-{g['GA']}",
            "penalty_count": len(pens),
            "event_keys": [p[0] for p in pens],
            "penalties": [
                {
                    "event_key": p[0],
                    "incident_idx": p[2],
                    "team": p[6],
                    "clock": p[7],
                    "minute": p[8],
                    "raw_name": p[9],
                    "taker": p[10],
                    "outcome": p[11],
                    "method": p[12],
                }
                for p in pens
            ],
            "flags": {
                "multi_penalty": len(pens) > 1,
                "non_goal": has_non_goal,
                "red_card": has_red,
                "added_time_penalty": has_added,
                "same_minute_sub": has_same_min_sub,
            },
        })

    selected: list[dict] = []
    selected_ids: set[int] = set()
    by_id = {r["game_idx"]: r for r in records}

    def _pick(pool: list[dict], stratum: str, quota: int, pinned: tuple[int, ...] = ()):
        picked = 0
        for pid in pinned:
            if pid in by_id and pid not in selected_ids and picked < quota:
                item = dict(by_id[pid], stratum=stratum)
                selected.append(item)
                selected_ids.add(pid)
                picked += 1
        for rec in pool:
            if picked >= quota:
                break
            if rec["game_idx"] not in selected_ids:
                item = dict(rec, stratum=stratum)
                selected.append(item)
                selected_ids.add(rec["game_idx"])
                picked += 1
        return picked

    strata_counts = {}
    strata_counts["multi_penalty"] = _pick(
        [r for r in records if r["flags"]["multi_penalty"]],
        "multi_penalty",
        5,
        pinned=required_game_idxs,
    )
    strata_counts["non_goal"] = _pick(
        [r for r in records if r["flags"]["non_goal"]],
        "non_goal",
        5,
    )
    strata_counts["temporal_or_discipline"] = _pick(
        [
            r for r in records
            if r["flags"]["red_card"] or r["flags"]["added_time_penalty"] or r["flags"]["same_minute_sub"]
        ],
        "temporal_or_discipline",
        5,
    )
    remaining_quota = max(0, target_size - len(selected))
    strata_counts["ordinary"] = _pick(records, "ordinary", remaining_quota)

    selected.sort(key=lambda r: (r["local_date"], r["game_idx"]))
    return {
        "season": season,
        "total_season_penalties": len(rows),
        "total_season_penalty_matches": len(by_match),
        "sample_matches_count": len(selected),
        "sample_penalties_count": sum(r["penalty_count"] for r in selected),
        "strata_counts": strata_counts,
        "matches": selected,
    }


def extract_schoch_timeline(game: dict, side: str) -> tuple[list[SubstitutionEvent], list[DisciplineEvent]]:
    """Extract substitutions and red cards for one side ('home' or 'away') from a Schoch game object."""
    subs: list[SubstitutionEvent] = []
    reds: list[DisciplineEvent] = []
    for idx, row in enumerate(game["incident"]["incidents"]):
        if row.get("team") != side:
            continue
        itype = row.get("incident_type")
        if itype == "Substitution":
            clk = MatchClock.from_label(row["minute"], source_order=None)
            subs.append(SubstitutionEvent(
                player_out=row["player_out"],
                player_in=row["player_in"],
                clock=clk,
            ))
        elif itype == "Red Card":
            clk = MatchClock.from_label(row["minute"], source_order=None)
            reds.append(DisciplineEvent(
                player_id=row["player_name"],
                card="red",
                clock=clk,
                on_pitch=True,
            ))
    return subs, reds


def resolve_schoch_match_penalties(
    season: str,
    game_idx: int,
    game: dict,
    defending_starters: dict[str, list[Participation]],
    substitutions_complete: bool = True,
    source_urls: list[str] | None = None,
) -> list[dict]:
    """Resolve all Penalty Awarded incidents in a Schoch match using structured clock + continuity (OP-01.10 / K09)."""
    cards = []
    for inc_idx, row in enumerate(game["incident"]["incidents"]):
        if row.get("incident_type") != "Penalty Awarded":
            continue
        att_side = row["team"]
        def_side = "away" if att_side == "home" else "home"
        event_key = f"es:{season}:{game_idx}:{inc_idx}"
        shot_clock = MatchClock.from_label(row["minute"], source_order=None)
        subs, reds = extract_schoch_timeline(game, def_side) if substitutions_complete else ([], [])
        parts = defending_starters.get(def_side, [])

        res = resolve_keeper(
            participations=parts,
            subs=subs,
            reds=reds,
            shot_clock=shot_clock,
            substitutions_complete=substitutions_complete,
        )
        cards.append({
            "event_key": event_key,
            "season": season,
            "game_idx": game_idx,
            "incident_idx": inc_idx,
            "local_date": game["date"],
            "home_slug": game["home"],
            "away_slug": game["away"],
            "attacking_side": att_side,
            "defending_side": def_side,
            "taker_raw": row["player_name"],
            "clock": shot_clock.raw_label,
            "period": shot_clock.period,
            "keeper_id": res.keeper_id,
            "effective_role": res.effective_role,
            "status": res.status,
            "method": res.method,
            "candidates": res.candidates,
            "anomalies": res.anomalies,
            "rationale": res.rationale,
            "substitutions_checked": len(subs),
            "red_cards_checked": len(reds),
            "substitutions_complete": substitutions_complete,
            "evidence_urls": list(source_urls or []),
        })
    return cards


def evaluate_keeper_batch(records: list[dict]) -> dict:
    """Evaluate a batch separating coverage, evaluable accuracy, abstentions, and error breakdown (OP-01.11 / K10).

    Each record expects:
      - predicted_keeper: str | int | None
      - status: str (e.g., 'corroborated_event', 'inferred_intervals', 'ambiguous', 'conflict', 'insufficient_source')
      - reference_keeper: str | int | None (None means not evaluable / no external ground truth)
      - error_type: optional str (e.g., 'substitution', 'red_card', 'wrong_starter', 'other')
      - source: optional str
    """
    total = len(records)
    assigned = 0
    abstained = 0
    evaluable = 0
    not_evaluable = 0
    correct = 0
    incorrect = 0
    evaluable_assigned = 0
    by_status = Counter()
    errors_by_type = Counter()
    errors_by_source = Counter()

    for r in records:
        pred = r.get("predicted_keeper")
        ref = r.get("reference_keeper")
        status = r.get("status", "unknown")
        by_status[status] += 1

        if pred is not None:
            assigned += 1
        else:
            abstained += 1

        if ref is None:
            not_evaluable += 1
            continue

        evaluable += 1
        if pred is not None:
            evaluable_assigned += 1
            if pred == ref:
                correct += 1
            else:
                incorrect += 1
                errors_by_type[r.get("error_type") or "unclassified"] += 1
                errors_by_source[r.get("source") or "unknown"] += 1

    return {
        "total_eligible": total,
        "assigned": assigned,
        "abstained": abstained,
        "coverage_pct": round(100.0 * assigned / total, 2) if total else None,
        "evaluable_total": evaluable,
        "not_evaluable_total": not_evaluable,
        "evaluable_assigned": evaluable_assigned,
        "correct": correct,
        "incorrect": incorrect,
        "accuracy_on_evaluable_assigned_pct": (
            round(100.0 * correct / evaluable_assigned, 2) if evaluable_assigned else None
        ),
        "by_status": dict(by_status),
        "errors_by_type": dict(errors_by_type),
        "errors_by_source": dict(errors_by_source),
    }


def evaluate_holdout(predictions, references):
    """Join frozen predictions to separate references only after inference."""
    refs = {r["event_key"]: r for r in references}
    keys = {p["event_key"] for p in predictions}
    if len(refs) != len(references) or len(keys) != len(predictions) or not refs.keys() <= keys:
        raise ValueError("Eventos duplicados o ajenos al control")
    batch = []
    for pred in predictions:
        ref = refs.get(pred["event_key"])
        inputs = set(pred["input_sources"])
        if not inputs or not all(inputs) or (ref and (not ref["source"] or ref["source"] in inputs)):
            raise ValueError("Falta independencia entre predicción y referencia")
        batch.append({"predicted_keeper": pred["keeper_id"], "status": pred["status"],
                      "reference_keeper": ref["keeper_id"] if ref else None,
                      "source": ref["source"] if ref else None})
    return evaluate_keeper_batch(batch)


def export_e1_artifacts(out_dir: Path, db_path: Path = DEFAULT_DB, raw_dir: Path = DEFAULT_RAW) -> dict:
    """Generate reproducible E1 reports: 2017/18 blind comparison, 2018/19 20-match sample, and Girona-Real Madrid cards."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Blind 2017/18 Spain control report (OP-01.07 / K07)
    spain_blind = blind_reprocess_wyscout_edition(raw_dir, "Spain")
    with closing(sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)) as db:
        ref_2017 = {
            r[0]: {"keeper_id": r[1], "keeper": r[2], "keeper_method": r[3], "outcome": r[4]}
            for r in db.execute(
                "SELECT id, keeper_id, keeper, keeper_method, outcome FROM penalties WHERE competition='LaLiga'"
            )
        }
    control_rows = []
    discrepancies = 0
    for r in spain_blind:
        old = ref_2017[r["attempt_id"]]
        match_id_ok = r["keeper_id"] == old["keeper_id"]
        match_method_ok = r["method"] == old["keeper_method"]
        if not (match_id_ok and match_method_ok):
            discrepancies += 1
        control_rows.append({
            **r,
            "pilot_keeper_id": old["keeper_id"],
            "pilot_keeper": old["keeper"],
            "pilot_method": old["keeper_method"],
            "matches_pilot": match_id_ok and match_method_ok,
        })
    (out_dir / "control_2017_18_blind.json").write_text(
        json.dumps(
            {
                "note": "Control de regresión sobre Wyscout 2017/18 (misma fuente primaria; no constituye validación externa independiente).",
                "total": len(control_rows),
                "discrepancies": discrepancies,
                "status_counts": dict(Counter(r["status"] for r in control_rows)),
                "method_counts": dict(Counter(r["method"] for r in control_rows)),
                "rows": control_rows,
            },
            indent=2,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    # 2. Frozen 20-match stratified sample for 2018/19 (OP-01.08 / K08)
    sample_2018 = select_stratified_sample("2018/19", "spanien_la-liga-2018-2019.json", db_path, raw_dir)
    (out_dir / "sample_2018_19_20matches.json").write_text(
        json.dumps(sample_2018, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    with (out_dir / "sample_2018_19_20matches.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["stratum", "local_date", "game_idx", "home", "away", "score", "penalty_count", "event_keys",
                    "multi_penalty", "non_goal", "red_card", "added_time_penalty", "same_minute_sub"])
        for m in sample_2018["matches"]:
            fl = m["flags"]
            w.writerow([
                m["stratum"], m["local_date"], m["game_idx"], m["home"], m["away"], m["score"],
                m["penalty_count"], ";".join(m["event_keys"]),
                int(fl["multi_penalty"]), int(fl["non_goal"]), int(fl["red_card"]),
                int(fl["added_time_penalty"]), int(fl["same_minute_sub"]),
            ])

    # 3. Girona-Real Madrid 2018-08-26 two penalty cards (OP-01.10 / K09)
    games_2018 = json.loads((raw_dir / "spanien_la-liga-2018-2019.json").read_text(encoding="utf-8"))
    girona_game = games_2018[362]
    girona_starters = {
        "home": [
            Participation(player_id="wy:120631", role="GK", starter=True, name="Yassine Bounou (Bono)"),
            Participation(player_id="Porro P.", role="DF", starter=True, name="Pedro Porro"),
            Participation(player_id="Bernardo", role="DF", starter=True, name="Bernardo Espinosa"),
            Participation(player_id="Juanpe", role="DF", starter=True, name="Juanpe"),
            Participation(player_id="Muniesa M.", role="DF", starter=True, name="Marc Muniesa"),
            Participation(player_id="Timor D.", role="MF", starter=True, name="David Timor"),
            Participation(player_id="Granell A.", role="MF", starter=True, name="Álex Granell"),
            Participation(player_id="Pons P.", role="MF", starter=True, name="Pere Pons"),
            Participation(player_id="Garcia B.", role="MF", starter=True, name="Borja García"),
            Participation(player_id="Portu", role="FW", starter=True, name="Portu"),
            Participation(player_id="Lozano C.", role="FW", starter=True, name="Choco Lozano"),
        ]
    }
    girona_urls = [
        "https://www.rtve.es/deportes/20180827/liga-jornada-2-girona-vs-real-madrid/1785121.shtml",
        "https://elpais.com/deportes/2018/08/26/actualidad/1535307144_131766.html",
        "local://data/raw/spanien_la-liga-2018-2019.json#game_idx=362",
    ]
    girona_cards = resolve_schoch_match_penalties(
        "2018/19", 362, girona_game, girona_starters, substitutions_complete=True, source_urls=girona_urls
    )
    girona_degraded = resolve_schoch_match_penalties(
        "2018/19", 362, girona_game, girona_starters, substitutions_complete=False, source_urls=girona_urls[:1]
    )
    (out_dir / "girona_real_madrid_2018_08_26.json").write_text(
        json.dumps(
            {
                "fixture": "Girona 1-4 Real Madrid (2018-08-26, game_idx=362)",
                "with_schoch_continuity": girona_cards,
                "without_substitutions_source_k09": girona_degraded,
            },
            indent=2,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    # Documents are assignments, never predictions. Independent accuracy stays null.
    def documented(rows):
        evaluation = evaluate_keeper_batch([
            {"predicted_keeper": r["keeper_person_id"], "status": "documented_assignment"}
            for r in rows
        ])
        evaluation["kind"] = "documentary_coverage_only"
        return evaluation

    def write_report(name, payload):
        payload["note"] = "Cobertura documental. Sin evaluación independiente de precisión."
        (out_dir / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    history = ROOT / "config/history"
    sample = keeper_documents(games_2018, history / "keepers_2018_19_sample.csv", "es", "2018/19", sample=True)
    if {int(r["game_idx"]) for r in sample} != {m["game_idx"] for m in sample_2018["matches"]}:
        raise ValueError("Muestra documental desalineada")
    sample_eval = documented(sample)
    write_report("sample_2018_19_resolutions.json", {"evaluation": sample_eval, "resolutions": sample})
    seasons_summary, premier_summary = {}, {}
    for country, code, summary, filename in (
        ("spain", "es", seasons_summary, "seasons_2018_2025_summary.json"),
        ("england", "en", premier_summary, "premier_2018_2025_summary.json"),
    ):
        cfg = json.loads((history / f"{country}.json").read_text())
        for spec in cfg["seasons"]:
            year = spec["year"]
            if year < 2018:
                continue
            label = f"{year}/{(year+1)%100:02d}"
            games = json.loads((raw_dir / spec["schoch"]).read_text())
            path = ROOT / spec["keepers_csv"] if code == "en" else history / f"keepers_{label.replace('/', '_')}.csv"
            rows = keeper_documents(games, path, code, label)
            info = {
                "matches": len({r["game_idx"] for r in rows}),
                "penalties": len(rows),
                "distinct_keepers": len({r["keeper_person_id"] for r in rows}),
                "sub_gk_cases": sum(r["evidence_type"].endswith("+sub_gk") for r in rows),
                "evaluation": documented(rows),
            }
            summary[label] = info
            if code == "es" and year == 2018:
                full_2018_summary = info
                write_report("season_2018_19_full_resolutions.json", {**info, "resolutions": rows})
        totals = {"total_" + k: sum(x[k] for x in summary.values())
                  for k in ("matches", "penalties", "sub_gk_cases")}
        write_report(filename, {**totals, "total_seasons": len(summary), "seasons": summary})

    return {
        "control_2017_18": {"total": len(control_rows), "discrepancies": discrepancies},
        "sample_2018_19": {
            "matches": sample_2018["sample_matches_count"],
            "penalties": sample_2018["sample_penalties_count"],
            "strata": sample_2018["strata_counts"],
            "evaluation": sample_eval,
        },
        "season_2018_19_full": full_2018_summary,
        "seasons_2018_2025": seasons_summary,
        "premier_2018_2025": premier_summary,
        "girona_real_madrid": [
            {"event_key": c["event_key"], "clock": c["clock"], "keeper_id": c["keeper_id"], "status": c["status"]}
            for c in girona_cards
        ],
    }


if __name__ == "__main__":
    summary = export_e1_artifacts(ROOT / "data/reports/e1")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
