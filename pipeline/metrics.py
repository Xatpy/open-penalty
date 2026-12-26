"""Statistical contract, Wilson intervals, perspective geometry, and unified filter engine (E3: OP-03.01 to OP-03.03 / M01-M07)."""
from collections import Counter
import csv
import io
import math
import unicodedata
from typing import Any

# Canonical horizontal flip table: never recompute by numeric rounding (M03)
FLIP_SIDE = {
    "left": "right",
    "right": "left",
    "center": "center",
    None: None,
    "": "",
    "unknown": "unknown",
}

DIRECT_VALID_TYPES = {"direct_shot", "direct", None, ""}
KNOWN_OUTCOMES = {
    "goal",
    "goal_inferred",
    "save_confirmed",
    "save_inferred",
    "woodwork",
    "off_target",
    "not_scored",
    "not_scored_inferred",
}
GOAL_OUTCOMES = {"goal", "goal_inferred"}
SAVE_OUTCOMES = {"save_confirmed", "save_inferred"}
LATERAL_SIDES = {"left", "right"}
VALID_SIDES = {"left", "center", "right"}
VALID_HEIGHTS = {"low", "center", "high"}

# Spreadsheet formula prefixes to neutralize in safe CSV exports (P03)
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def normalize_search_text(text: str) -> str:
    """Accent-insensitive, case-folded normalization for search (U01)."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped.replace("-", " ").split())


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> dict | None:
    """Compute 95% Wilson score confidence interval (percentages 0-100). Returns None when total == 0."""
    if total <= 0:
        return None
    if successes < 0 or successes > total:
        raise ValueError(f"Conteo inválido para Wilson: {successes}/{total}")
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)) / denom
    return {
        "n": total,
        "k": successes,
        "pct": round(100.0 * p, 1),
        "low_pct": round(100.0 * max(0.0, center - margin), 1),
        "high_pct": round(100.0 * min(1.0, center + margin), 1),
    }


def flip_perspective_label(label: str | None) -> str | None:
    """Reflect horizontal side label between taker and keeper perspective (M03)."""
    if label not in FLIP_SIDE:
        raise ValueError(f"Etiqueta lateral desconocida: {label}")
    return FLIP_SIDE[label]


def transform_attempt_perspective(attempt: dict, target_perspective: str = "taker",
                                  validated_provider_perspective: bool = False) -> dict:
    """Transform ball_side and keeper_direction to target_perspective ('taker' or 'keeper') (M03).

    - If provider_side has not been validated into canonical perspective, preserve it strictly as provider_side
      and never fabricate a canonical taker/keeper side.
    - When canonical sides exist, reflecting to 'keeper' inverts BOTH horizontal variables while preserving
      center, height, woodwork, off_target, and unknowns.
    """
    if target_perspective not in ("taker", "keeper"):
        raise ValueError(f"Perspectiva inválida: {target_perspective}")
    out = dict(attempt)
    out["view_perspective"] = target_perspective

    has_canonical = bool(attempt.get("canonical_ball_side")) or validated_provider_perspective
    ball_side = attempt.get("canonical_ball_side")
    if ball_side is None and validated_provider_perspective:
        ball_side = attempt.get("provider_side")
    keeper_dir = attempt.get("keeper_direction")

    if target_perspective == "keeper":
        if has_canonical and ball_side in FLIP_SIDE:
            ball_side = flip_perspective_label(ball_side)
        if keeper_dir in FLIP_SIDE:
            keeper_dir = flip_perspective_label(keeper_dir)

    out["display_ball_side"] = ball_side if has_canonical else None
    out["display_keeper_direction"] = keeper_dir
    out["perspective_validated"] = has_canonical
    return out


def is_direct_valid_execution(row: dict) -> bool:
    """True iff row represents a valid direct physical shot (excludes passes, revoked awards, annulled repeats) (M01)."""
    if str(row.get("is_valid")) in ("0", "False"):  # also as read from attempts.csv
        return False
    if row.get("outcome") in ("pass", "annulled", "annulled_retake", "revoked"):
        return False
    if row.get("execution_type") not in DIRECT_VALID_TYPES:
        return False
    return True


def compute_metrics(rows: list[dict], include_inferred: bool = True,
                    perspective: str = "taker", use_provider_side_as_ball_side: bool = False) -> dict:
    """Compute unambiguous Open Penalty metrics following Section 8 of PLAN_MAESTRO.md (M01, M04-M07).

    Always preserves integer counts, explicit denominators, coverage fractions, and never produces NaN.
    """
    physical_total = len(rows)
    valid_direct = [r for r in rows if is_direct_valid_execution(r)]
    excluded_rows = [r for r in rows if not is_direct_valid_execution(r)]
    n_valid = len(valid_direct)

    if include_inferred:
        goals_rows = [r for r in valid_direct if r.get("outcome") in GOAL_OUTCOMES]
        saves_rows = [r for r in valid_direct if r.get("outcome") in SAVE_OUTCOMES]
        known_outcome_rows = [r for r in valid_direct if r.get("outcome") in KNOWN_OUTCOMES]
    else:
        goals_rows = [r for r in valid_direct if r.get("outcome") == "goal"]
        saves_rows = [r for r in valid_direct if r.get("outcome") == "save_confirmed"]
        known_outcome_rows = [
            r for r in valid_direct
            if r.get("outcome") in ("goal", "save_confirmed", "woodwork", "off_target")
        ]

    n_goals = len(goals_rows)
    n_saves = len(saves_rows)
    n_saves_confirmed = sum(1 for r in valid_direct if r.get("outcome") == "save_confirmed")
    n_saves_inferred = sum(1 for r in valid_direct if r.get("outcome") == "save_inferred")
    n_woodwork = sum(1 for r in valid_direct if r.get("outcome") == "woodwork")
    n_off_target = sum(1 for r in valid_direct if r.get("outcome") == "off_target")
    n_unknown_outcome = sum(1 for r in valid_direct if r.get("outcome") in (None, "", "unknown"))
    n_known_outcome = len(known_outcome_rows)

    # Keeper-faced denominator: direct valid attempts with known keeper and classifiable outcome
    keeper_classifiable = [
        r for r in known_outcome_rows
        if r.get("keeper_id") is not None or r.get("keeper_person_id") is not None
    ]
    n_keeper_faced = len(keeper_classifiable)
    n_keeper_saves = sum(
        1 for r in keeper_classifiable
        if (r.get("outcome") in SAVE_OUTCOMES if include_inferred else r.get("outcome") == "save_confirmed")
    )
    n_keeper_goals = sum(
        1 for r in keeper_classifiable
        if (r.get("outcome") in GOAL_OUTCOMES if include_inferred else r.get("outcome") == "goal")
    )
    goals_plus_saves = n_goals + n_saves
    keeper_goals_plus_saves = n_keeper_goals + n_keeper_saves

    # Spatial distribution: never distribute side-only observations into 3x3 cells (M04)
    ball_side_counts = Counter()
    cell_3x3_counts = Counter()
    target_counts = Counter()
    keeper_dir_counts = Counter()
    joint_3x3 = Counter()
    lateral_pairs = 0
    lateral_matches = 0
    ball_side_known = 0
    ball_height_known = 0
    keeper_dir_known = 0

    for r in valid_direct:
        raw_side = r.get("canonical_ball_side")
        if raw_side is None and use_provider_side_as_ball_side:
            raw_side = r.get("provider_side")
        if perspective == "keeper" and raw_side in FLIP_SIDE:
            raw_side = flip_perspective_label(raw_side)

        height = r.get("height")
        target = r.get("target")
        if target:
            target_counts[target] += 1

        if raw_side in VALID_SIDES:
            ball_side_known += 1
            ball_side_counts[raw_side] += 1
        if height in VALID_HEIGHTS:
            ball_height_known += 1
        if raw_side in VALID_SIDES and height in VALID_HEIGHTS and target not in ("post", "out", "woodwork", "off_target"):
            cell_3x3_counts[f"{height}_{raw_side}"] += 1

        kdir = r.get("keeper_direction")
        if perspective == "keeper" and kdir in FLIP_SIDE:
            kdir = flip_perspective_label(kdir)
        if kdir in VALID_SIDES:
            keeper_dir_known += 1
            keeper_dir_counts[kdir] += 1

        # Pairwise coincidence ONLY on same-execution eligible pairs (M07)
        if raw_side in VALID_SIDES and kdir in VALID_SIDES:
            joint_3x3[f"{raw_side}_vs_{kdir}"] += 1
            if raw_side in LATERAL_SIDES and kdir in LATERAL_SIDES:
                lateral_pairs += 1
                if raw_side == kdir:
                    lateral_matches += 1

    keeper_methods = Counter(r.get("keeper_method") or "unknown" for r in valid_direct)
    small_sample_warning = n_known_outcome < 10

    return {
        "counts": {
            "physical_records": physical_total,
            "direct_valid": n_valid,
            "excluded": len(excluded_rows),
            "passes": sum(1 for r in rows if r.get("outcome") == "pass"),
            "known_outcome": n_known_outcome,
            "unknown_outcome": n_unknown_outcome,
            "goals": n_goals,
            "saves": n_saves,
            "saves_confirmed": n_saves_confirmed,
            "saves_inferred": n_saves_inferred,
            "woodwork": n_woodwork,
            "off_target": n_off_target,
            "keeper_faced_classifiable": n_keeper_faced,
        },
        "rates": {
            "conversion": wilson_interval(n_goals, n_known_outcome),
            "save_per_attempt": wilson_interval(n_saves, n_known_outcome),
            "save_among_goals_and_saves": wilson_interval(n_saves, goals_plus_saves),
            "keeper_save_per_faced": wilson_interval(n_keeper_saves, n_keeper_faced),
            "keeper_save_among_goals_and_saves": wilson_interval(n_keeper_saves, keeper_goals_plus_saves),
            "lateral_coincidence": wilson_interval(lateral_matches, lateral_pairs),
        },
        "coverage": {
            "ball_side": {"known": ball_side_known, "eligible": n_valid},
            "ball_height": {"known": ball_height_known, "eligible": n_valid},
            "keeper_identified": {"known": sum(1 for r in valid_direct if r.get("keeper_id") or r.get("keeper_person_id")), "eligible": n_valid},
            "keeper_direction": {"known": keeper_dir_known, "eligible": n_valid},
            "lateral_pairs": {"known": lateral_pairs, "eligible": n_valid},
        },
        "distributions": {
            "perspective": perspective,
            "ball_side": {s: ball_side_counts.get(s, 0) for s in ("left", "center", "right")},
            "ball_side_pct": {
                s: (round(100.0 * ball_side_counts.get(s, 0) / ball_side_known, 1) if ball_side_known else None)
                for s in ("left", "center", "right")
            },
            "cells_3x3": dict(cell_3x3_counts),
            "targets": dict(target_counts),
            "keeper_direction": {s: keeper_dir_counts.get(s, 0) for s in ("left", "center", "right")},
            "joint_3x3": dict(joint_3x3),
            "keeper_methods": dict(keeper_methods),
        },
        "warnings": {
            "small_sample": small_sample_warning,
            "no_keeper_movement_data": keeper_dir_known == 0 and n_valid > 0,
            "includes_inferred": include_inferred,
        },
    }


def head_to_head(rows: list[dict], taker_person_id: str, keeper_person_id: str,
                 perspective: str = "taker", use_provider_side_as_ball_side: bool = False) -> dict:
    """Compare taker and keeper: actual direct encounters strictly separated from marginal profiles (M07)."""
    taker_rows = [r for r in rows if r.get("taker_person_id") == taker_person_id]
    keeper_rows = [r for r in rows if r.get("keeper_person_id") == keeper_person_id]
    direct_rows = [
        r for r in rows
        if r.get("taker_person_id") == taker_person_id and r.get("keeper_person_id") == keeper_person_id
    ]
    return {
        "taker_person_id": taker_person_id,
        "keeper_person_id": keeper_person_id,
        "direct_encounters_count": len(direct_rows),
        "has_direct_encounters": len(direct_rows) > 0,
        "message": (
            f"{len(direct_rows)} enfrentamiento(s) registrado(s) en la muestra."
            if direct_rows
            else "Sin enfrentamientos registrados en la muestra disponible."
        ),
        "direct_metrics": compute_metrics(direct_rows, perspective=perspective, use_provider_side_as_ball_side=use_provider_side_as_ball_side),
        "taker_marginal": compute_metrics(taker_rows, perspective=perspective, use_provider_side_as_ball_side=use_provider_side_as_ball_side),
        "keeper_marginal": compute_metrics(keeper_rows, perspective=perspective, use_provider_side_as_ball_side=use_provider_side_as_ball_side),
    }


def filter_records(rows: list[dict], filters: dict[str, Any]) -> list[dict]:
    """Reference filter implementation (OP-03.02 / M02).

    - Union within multivalue filters (list/set/tuple), intersection across distinct filters.
    - Supports '__unknown__' to explicitly query missing/null values.
    - Stable deterministic ordering by (local_date, fixture_id/match_id, period, base_minute, added_minute, ordinal, event_key).
    """
    def _matches_multi(val: Any, allowed: Any) -> bool:
        if allowed is None or allowed == [] or allowed == "":
            return True
        if isinstance(allowed, (str, int, float, bool)):
            allowed_list = [allowed]
        else:
            allowed_list = list(allowed)
        if not allowed_list:
            return True
        is_missing = val is None or val == ""
        for item in allowed_list:
            if item == "__unknown__" and is_missing:
                return True
            if not is_missing and str(val) == str(item):
                return True
        return False

    date_from = filters.get("date_from")
    date_to = filters.get("date_to")
    q = normalize_search_text(filters.get("q", ""))
    team_filter = filters.get("club")
    team_role = filters.get("club_role", "any")  # 'any', 'attacking', 'defending', 'home', 'away'

    out = []
    for r in rows:
        if not _matches_multi(r.get("competition"), filters.get("competition")):
            continue
        if not _matches_multi(r.get("season"), filters.get("season")):
            continue
        if not _matches_multi(r.get("outcome"), filters.get("outcome")):
            continue
        if not _matches_multi(r.get("taker_person_id") or r.get("person_id"), filters.get("taker")):
            continue
        if not _matches_multi(r.get("keeper_person_id") or r.get("keeper_id"), filters.get("keeper")):
            continue
        if not _matches_multi(r.get("foot"), filters.get("foot")):
            continue
        if not _matches_multi(r.get("provider_side"), filters.get("provider_side")):
            continue
        if not _matches_multi(r.get("height"), filters.get("height")):
            continue
        if not _matches_multi(r.get("context", "open_play"), filters.get("context")):
            continue
        if not _matches_multi(r.get("keeper_method"), filters.get("keeper_method")):
            continue
        if filters.get("only_valid") and not is_direct_valid_execution(r):
            continue
        if filters.get("only_with_zone") and not r.get("provider_side"):
            continue
        if date_from and (r.get("local_date") or "") < date_from:
            continue
        if date_to and (r.get("local_date") or "") > date_to:
            continue

        if team_filter:
            allowed_clubs = [team_filter] if isinstance(team_filter, str) else list(team_filter)
            if team_role == "attacking":
                ok_club = r.get("team") in allowed_clubs
            elif team_role == "defending":
                defending = r.get("away") if r.get("team") == r.get("home") else r.get("home")
                ok_club = defending in allowed_clubs
            elif team_role == "home":
                ok_club = r.get("home") in allowed_clubs
            elif team_role == "away":
                ok_club = r.get("away") in allowed_clubs
            else:
                ok_club = r.get("home") in allowed_clubs or r.get("away") in allowed_clubs
            if not ok_club:
                continue

        if q:
            haystack = normalize_search_text(
                " ".join(
                    str(r.get(k) or "")
                    for k in ("taker", "raw_name", "keeper", "home", "away", "team", "event_key", "season")
                )
            )
            if not all(tok in haystack for tok in q.split()):
                continue

        out.append(r)

    period_rank = {"1H": 1, "HT": 2, "2H": 3, "ET1": 4, "ET_HT": 5, "ET2": 6, "P": 7}
    out.sort(key=lambda r: (
        r.get("local_date") or "",
        str(r.get("fixture_id") or r.get("match_id") or r.get("game_idx") or ""),
        period_rank.get(r.get("period") or "1H", 99),
        int(r.get("base_minute") if r.get("base_minute") is not None else (r.get("minute") or 0)),
        int(r.get("added_minute") or 0),
        int(r.get("ordinal") or 1),
        str(r.get("event_key") or r.get("id") or ""),
    ))
    return out


def sanitize_csv_cell(value: Any, spreadsheet_safe: bool = True) -> str:
    """Convert cell to string and optionally neutralize spreadsheet formula injection (P03)."""
    if value is None:
        return ""
    s = str(value)
    if spreadsheet_safe and s and s[0] in FORMULA_PREFIXES:
        return "'" + s
    return s


def export_filtered_csv(rows: list[dict], columns: list[str], spreadsheet_safe: bool = True) -> str:
    """Serialize rows to UTF-8 CSV preserving exact order and optionally escaping formulas (P03)."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(columns)
    for r in rows:
        writer.writerow([sanitize_csv_cell(r.get(c), spreadsheet_safe=spreadsheet_safe) for c in columns])
    return buf.getvalue()
