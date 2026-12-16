"""Penalty shootout state machine supporting IFAB rules, sudden death, retakes, and unknown global order (E4: OP-04.01 / T01, T03)."""
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ShootoutExecution:
    ordinal: int
    taker: str
    keeper: str | None
    outcome: str  # 'goal', 'saved', 'missed', 'woodwork', 'annulled_retake'
    is_valid: bool = True


@dataclass
class ShootoutTurn:
    team: str
    team_ordinal: int  # 1-based ordinal for this team
    global_turn: int | None  # None if global order is unknown (T01: never infer from CSV row order!)
    administrative_forfeit: bool = False  # Lost turn without physical kick (T03)
    executions: list[ShootoutExecution] = field(default_factory=list)

    def final_outcome(self) -> str:
        if self.administrative_forfeit:
            if self.executions:
                raise ValueError("Un turno perdido administrativamente no puede tener ejecuciones físicas")
            return "forfeit_miss"
        valid = [e for e in self.executions if e.is_valid]
        if len(valid) > 1:
            raise ValueError(f"Más de una ejecución válida en un turno: {valid}")
        if not valid:
            return "pending"
        return "goal" if valid[0].outcome == "goal" else "miss"


def evaluate_shootout(
    team_a: str,
    team_b: str,
    turns: list[ShootoutTurn],
    first_team: str | None = None,
    initial_series: int = 5,
    order_known: bool = True,
) -> dict:
    """Evaluate a shootout step by step with IFAB early-finish and sudden-death rules (T01, T03).

    - If order_known is False (e.g., source grouped by team like Fjelstul CSV), do NOT invent global_turn
      or decide step-by-step clinch moments; preserve 'order_unknown' and return per-team totals only.
    - If order_known is True, step through turns in global_turn order, checking after each valid kick
      whether the trailing team can mathematically catch up (in initial_series) or whether a complete
      sudden-death pair has produced a leader.
    """
    if team_a == team_b:
        raise ValueError("Los dos equipos de una tanda deben ser distintos")

    if not order_known or any(t.global_turn is None for t in turns):
        # T01: preserve unknown order without inventing global turns
        scores = {team_a: 0, team_b: 0}
        physical_kicks = 0
        valid_kicks = 0
        for t in turns:
            if t.team not in scores:
                raise ValueError(f"Equipo ajeno a la tanda: {t.team}")
            physical_kicks += len(t.executions)
            valid_kicks += sum(1 for e in t.executions if e.is_valid)
            if t.final_outcome() == "goal":
                scores[t.team] += 1
        return {
            "order_known": False,
            "first_team": first_team,
            "scores": scores,
            "winner": None,
            "status": "order_unknown",
            "physical_kicks": physical_kicks,
            "valid_kicks": valid_kicks,
            "timeline": [],
        }

    ordered = sorted(turns, key=lambda t: t.global_turn)
    seen_turns = [t.global_turn for t in ordered]
    if seen_turns != list(range(1, len(ordered) + 1)):
        raise ValueError(f"Turnos globales no consecutivos desde 1: {seen_turns}")

    scores = {team_a: 0, team_b: 0}
    taken = {team_a: 0, team_b: 0}
    timeline = []
    winner = None
    decided_at_turn = None
    physical_kicks = 0
    valid_kicks = 0

    for t in ordered:
        if winner is not None:
            raise ValueError(f"Turno {t.global_turn} registrado después de que la tanda ya estuviera decidida en turno {decided_at_turn}")
        if t.team not in scores:
            raise ValueError(f"Equipo ajeno a la tanda: {t.team}")

        score_before = dict(scores)
        taken_before = dict(taken)
        series_round = taken[t.team] + 1
        is_sudden_death = series_round > initial_series
        outcome = t.final_outcome()
        physical_kicks += len(t.executions)
        valid_kicks += sum(1 for e in t.executions if e.is_valid)

        taken[t.team] += 1
        if outcome == "goal":
            scores[t.team] += 1

        # Determine if shootout is mathematically decided under IFAB Law 10
        other = team_b if t.team == team_a else team_a
        if not is_sudden_death:
            rem_a = initial_series - taken[team_a]
            rem_b = initial_series - taken[team_b]
            if scores[team_a] > scores[team_b] + rem_b:
                winner = team_a
                decided_at_turn = t.global_turn
            elif scores[team_b] > scores[team_a] + rem_a:
                winner = team_b
                decided_at_turn = t.global_turn
        else:
            # In sudden death, never close on an incomplete pair when opponent still has response turn (T03)
            if taken[team_a] == taken[team_b] and scores[team_a] != scores[team_b]:
                winner = team_a if scores[team_a] > scores[team_b] else team_b
                decided_at_turn = t.global_turn

        timeline.append({
            "global_turn": t.global_turn,
            "team": t.team,
            "team_ordinal": t.team_ordinal,
            "series_round": series_round,
            "sudden_death": is_sudden_death,
            "score_before": score_before,
            "score_after": dict(scores),
            "taken_before": taken_before,
            "administrative_forfeit": t.administrative_forfeit,
            "physical_executions": len(t.executions),
            "outcome": outcome,
            "decided_here": decided_at_turn == t.global_turn,
        })

    return {
        "order_known": True,
        "first_team": first_team or (ordered[0].team if ordered else None),
        "scores": scores,
        "taken": taken,
        "winner": winner,
        "decided_at_turn": decided_at_turn,
        "status": "completed" if winner else "in_progress",
        "physical_kicks": physical_kicks,
        "valid_kicks": valid_kicks,
        "timeline": timeline,
    }
