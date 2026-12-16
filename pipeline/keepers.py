"""Structured match clock, role intervals, and goalkeeper reconstruction engine (E1: OP-01.02 to OP-01.07)."""
from dataclasses import dataclass, field
import re
from typing import Any

PERIOD_ORDER = {
    "1H": 1,
    "HT": 2,
    "2H": 3,
    "ET1": 4,
    "ET_HT": 5,
    "ET2": 6,
    "P": 7,
}


@dataclass(frozen=True)
class MatchClock:
    """Structured football match clock preserving period, stoppage time, and precision (K02)."""
    period: str
    base_minute: int
    added_minute: int = 0
    second: float | None = None
    source_order: int | None = None
    precision: str = "minute"  # 'second', 'minute', 'period_only'
    raw_label: str = ""
    period_inferred: bool = False

    def __post_init__(self):
        if self.period not in PERIOD_ORDER:
            raise ValueError(f"Periodo no reconocido: {self.period}")
        if self.precision not in ("second", "minute", "period_only"):
            raise ValueError(f"Precisión no reconocida: {self.precision}")
        if self.base_minute < 0 or self.added_minute < 0:
            raise ValueError(f"Minuto negativo: {self.base_minute}+{self.added_minute}")
        if self.second is not None and self.second < 0:
            raise ValueError(f"Segundo negativo: {self.second}")

    def sort_key(self) -> tuple:
        """Deterministic display/ordering key (never collapses 45+3 into 48 of 2H)."""
        return (
            PERIOD_ORDER[self.period],
            self.base_minute,
            self.added_minute,
            -1.0 if self.second is None else self.second,
            -1 if self.source_order is None else self.source_order,
        )

    @classmethod
    def from_wyscout_event(cls, period: str, event_sec: float, source_order: int | None = None) -> "MatchClock":
        """Build a second-precision clock from Wyscout period + seconds elapsed within period."""
        if period == "1H":
            elapsed_min = int(event_sec // 60) + 1
            if elapsed_min <= 45:
                base, added = elapsed_min, 0
            else:
                base, added = 45, elapsed_min - 45
        elif period == "2H":
            elapsed_min = int(event_sec // 60) + 46
            if elapsed_min <= 90:
                base, added = elapsed_min, 0
            else:
                base, added = 90, elapsed_min - 90
        elif period in ("E1", "ET1"):
            period = "ET1"
            elapsed_min = int(event_sec // 60) + 91
            if elapsed_min <= 105:
                base, added = elapsed_min, 0
            else:
                base, added = 105, elapsed_min - 105
        elif period in ("E2", "ET2"):
            period = "ET2"
            elapsed_min = int(event_sec // 60) + 106
            if elapsed_min <= 120:
                base, added = elapsed_min, 0
            else:
                base, added = 120, elapsed_min - 120
        elif period == "P":
            base, added = 120, 0
        else:
            raise ValueError(f"Periodo Wyscout desconocido: {period}")
        raw = f"{base}+{added}'" if added else f"{base}'"
        return cls(
            period=period,
            base_minute=base,
            added_minute=added,
            second=float(event_sec),
            source_order=source_order,
            precision="second",
            raw_label=raw,
            period_inferred=False,
        )

    @classmethod
    def from_wyscout_sub_minute(cls, minute: int, source_order: int | None = None) -> "MatchClock":
        """Parse Wyscout formation substitution minute (integer minute only, no period/seconds)."""
        if minute <= 45:
            return cls("1H", minute, 0, None, source_order, "minute", f"{minute}'", period_inferred=True)
        if minute == 46:
            # Half-time or start of 2H (minute 46 in Wyscout matches.json is typically HT / start of 2H)
            return cls("2H", 46, 0, None, source_order, "minute", "46'", period_inferred=True)
        if minute <= 90:
            return cls("2H", minute, 0, None, source_order, "minute", f"{minute}'", period_inferred=True)
        return cls("2H", 90, minute - 90, None, source_order, "minute", f"90+{minute - 90}'", period_inferred=True)

    @classmethod
    def from_label(cls, label: str, period: str | None = None, source_order: int | None = None) -> "MatchClock":
        """Parse labels like 45+3', 46', 90+4', HT, 105+1' preserving raw_label."""
        raw = label.strip()
        upper = raw.upper()
        if upper in ("HT", "DESCANSO"):
            return cls("HT", 45, 0, None, source_order, "period_only", raw)
        if upper in ("ET_HT", "DESCANSO_PRORROGA"):
            return cls("ET_HT", 105, 0, None, source_order, "period_only", raw)
        m = re.fullmatch(r"([0-9]+)(?:\+([0-9]+))?'?", raw)
        if not m:
            raise ValueError(f"Formato de reloj no válido: {label}")
        base = int(m.group(1))
        added = int(m.group(2)) if m.group(2) else 0
        inferred = False
        if period is None:
            inferred = True
            if base <= 45:
                period = "1H"
            elif base <= 90:
                period = "2H"
            elif base <= 105:
                period = "ET1"
            else:
                period = "ET2"
        return cls(
            period=period,
            base_minute=base,
            added_minute=added,
            second=None,
            source_order=source_order,
            precision="minute",
            raw_label=raw,
            period_inferred=inferred,
        )


def compare_clocks(event_clock: MatchClock, ref_clock: MatchClock) -> str:
    """Compare event_clock against ref_clock returning 'before', 'after', or 'ambiguous'.

    Rules (K02, K04):
    - Period ordering is strictly respected: 45+3 (1H) < HT < 46 (2H) < 90+4 (2H) < ET1 < ET2 < P.
    - Within the same period:
      - If base_minute/added_minute differ, decide strictly.
      - If same minute and both have exact seconds, compare seconds.
      - If same minute and seconds are missing on either side, use source_order only if BOTH have reliable source_order.
      - Otherwise return 'ambiguous' (never invent order from CSV row order).
    """
    p1, p2 = PERIOD_ORDER[event_clock.period], PERIOD_ORDER[ref_clock.period]
    if p1 < p2:
        return "before"
    if p1 > p2:
        return "after"

    m1 = (event_clock.base_minute, event_clock.added_minute)
    m2 = (ref_clock.base_minute, ref_clock.added_minute)
    if m1 < m2:
        return "before"
    if m1 > m2:
        return "after"

    # Same period and same (base_minute, added_minute)
    if event_clock.second is not None and ref_clock.second is not None:
        if event_clock.second < ref_clock.second:
            return "before"
        if event_clock.second > ref_clock.second:
            return "after"
        return "ambiguous"

    if event_clock.source_order is not None and ref_clock.source_order is not None:
        if event_clock.source_order < ref_clock.source_order:
            return "before"
        if event_clock.source_order > ref_clock.source_order:
            return "after"
        return "ambiguous"

    return "ambiguous"


@dataclass(frozen=True)
class Participation:
    player_id: Any
    role: str  # 'GK' or outfield code
    starter: bool = True
    name: str = ""


@dataclass(frozen=True)
class SubstitutionEvent:
    player_out: Any
    player_in: Any
    clock: MatchClock
    group_id: str | None = None


@dataclass(frozen=True)
class DisciplineEvent:
    player_id: Any
    card: str  # 'red', 'second_yellow'
    clock: MatchClock
    on_pitch: bool = True  # False for bench/staff cards (K03)


@dataclass(frozen=True)
class DefensiveEvent:
    event_id: Any
    match_id: Any
    team_id: Any
    player_id: Any
    period: str
    event_sec: float
    event_type: int = 9  # Wyscout Save attempt


@dataclass
class KeeperResolution:
    keeper_id: Any | None
    effective_role: str  # 'gk', 'emergency_gk', 'unknown'
    status: str  # 'corroborated_event', 'inferred_intervals', 'emergency_event', 'ambiguous', 'conflict', 'insufficient_source'
    method: str  # compatible tag: 'lineup+event', 'lineup', 'emergency+event', 'ambiguous', 'conflict', 'unknown'
    candidates: list[Any] = field(default_factory=list)
    defensive_event_id: Any | None = None
    defensive_delta_sec: float | None = None
    anomalies: list[str] = field(default_factory=list)
    rationale: str = ""


def _apply_timeline_events(
    starters: set[Any],
    subs: list[SubstitutionEvent],
    reds: list[DisciplineEvent],
    shot_clock: MatchClock,
    include_ambiguous: bool,
) -> tuple[set[Any], list[str]]:
    """Compute active players at shot_clock either strictly before or including ambiguous-minute events."""
    active = set(starters)
    applied_notes = []

    # Sort deterministically by clock sort_key to replay sequence cleanly
    timeline: list[tuple[tuple, int, str, Any]] = []
    for idx, s in enumerate(subs):
        timeline.append((s.clock.sort_key(), idx, "sub", s))
    for idx, r in enumerate(reds):
        timeline.append((r.clock.sort_key(), idx, "red", r))
    timeline.sort(key=lambda item: (item[0], item[1]))

    for _, _, kind, ev in timeline:
        rel = compare_clocks(ev.clock, shot_clock)
        should_apply = (rel == "before") or (include_ambiguous and rel == "ambiguous")
        if not should_apply:
            continue
        if kind == "sub":
            active.discard(ev.player_out)
            active.add(ev.player_in)
            applied_notes.append(f"sub:{ev.player_out}->{ev.player_in}@{ev.clock.raw_label or ev.clock.base_minute}({rel})")
        elif kind == "red":
            if ev.card in ("red", "second_yellow") and ev.on_pitch and ev.player_id in active:
                active.discard(ev.player_id)
                applied_notes.append(f"red:{ev.player_id}@{ev.clock.raw_label or ev.clock.base_minute}({rel})")
    return active, applied_notes


def evaluate_defensive_event(
    shot_match_id: Any,
    shot_team_id: Any,
    shot_period: str,
    shot_sec: float | None,
    following: DefensiveEvent | None,
    max_delta_sec: float = 5.0,
) -> tuple[DefensiveEvent | None, float | None, str]:
    """Validate whether a following defensive event is temporally and structurally compatible (K06)."""
    if following is None or shot_sec is None:
        return None, None, "no_following_event"
    if following.event_type != 9:
        return None, None, f"wrong_event_type:{following.event_type}"
    if following.match_id != shot_match_id:
        return None, None, "wrong_match"
    if following.team_id == shot_team_id:
        return None, None, "same_team"
    if following.period != shot_period:
        return None, None, f"wrong_period:{following.period}"
    delta = following.event_sec - shot_sec
    if not (0.0 <= delta <= max_delta_sec):
        return None, delta, f"delta_out_of_window:{delta:.2f}s"
    if not following.player_id:
        return None, delta, "missing_player_id"
    return following, delta, "compatible"


def resolve_keeper(
    participations: list[Participation],
    subs: list[SubstitutionEvent],
    reds: list[DisciplineEvent],
    shot_clock: MatchClock,
    shot_match_id: Any = None,
    shot_team_id: Any = None,
    following: DefensiveEvent | None = None,
    emergency_evidence: Any | None = None,
    substitutions_complete: bool = True,
) -> KeeperResolution:
    """Resolve the active goalkeeper at shot_clock with explicit uncertainty and evidence (K03-K06)."""
    anomalies: list[str] = []
    if not participations:
        return KeeperResolution(
            keeper_id=None,
            effective_role="unknown",
            status="insufficient_source",
            method="unknown",
            anomalies=["missing_lineup"],
            rationale="Sin alineación disponible para el equipo defensor.",
        )

    roles = {p.player_id: p.role for p in participations}
    starters = {p.player_id for p in participations if p.starter}
    starter_gks = sorted([pid for pid in starters if roles.get(pid) == "GK"], key=str)

    if len(starter_gks) == 0:
        anomalies.append("no_starter_gk")
    elif len(starter_gks) > 1:
        anomalies.append(f"multiple_starter_gks:{starter_gks}")

    if not substitutions_complete:
        anomalies.append("substitutions_incomplete")
        return KeeperResolution(
            keeper_id=None,
            effective_role="unknown",
            status="insufficient_source",
            method="unknown",
            candidates=starter_gks,
            anomalies=anomalies,
            rationale="Titular conocido, pero falta prueba de sustituciones/continuidad al instante del tiro.",
        )

    active_before, notes_before = _apply_timeline_events(starters, subs, reds, shot_clock, include_ambiguous=False)
    active_after, notes_after = _apply_timeline_events(starters, subs, reds, shot_clock, include_ambiguous=True)

    gks_before = sorted([pid for pid in active_before if roles.get(pid) == "GK"], key=str)
    gks_after = sorted([pid for pid in active_after if roles.get(pid) == "GK"], key=str)
    union_active = active_before | active_after

    ev, delta, ev_note = evaluate_defensive_event(
        shot_match_id, shot_team_id, shot_clock.period, shot_clock.second, following
    )

    # Case 1: Both before and after ambiguous-minute events converge on the exact same single GK
    if len(gks_before) == 1 and gks_before == gks_after:
        gk = gks_before[0]
        if ev is not None:
            if ev.player_id == gk:
                return KeeperResolution(
                    keeper_id=gk,
                    effective_role="gk",
                    status="corroborated_event",
                    method="lineup+event",
                    candidates=[gk],
                    defensive_event_id=ev.event_id,
                    defensive_delta_sec=delta,
                    anomalies=anomalies,
                    rationale=f"Intervalos de alineación y evento defensivo (+{delta:.2f}s) coinciden.",
                )
            anomalies.append(f"defensive_event_mismatch:lineup={gk},event={ev.player_id}")
            return KeeperResolution(
                keeper_id=None,
                effective_role="unknown",
                status="conflict",
                method="conflict",
                candidates=sorted({gk, ev.player_id}, key=str),
                defensive_event_id=ev.event_id,
                defensive_delta_sec=delta,
                anomalies=anomalies,
                rationale=f"Conflicto entre alineación ({gk}) y evento defensivo ({ev.player_id}).",
            )
        return KeeperResolution(
            keeper_id=gk,
            effective_role="gk",
            status="inferred_intervals",
            method="lineup",
            candidates=[gk],
            anomalies=anomalies,
            rationale=f"Inferido por intervalos completos de alineación ({ev_note}).",
        )

    # Case 2: Ambiguous timing in the exact minute where GK changes (gks_before != gks_after)
    if gks_before != gks_after:
        cands = sorted(set(gks_before) | set(gks_after), key=str)
        if ev is not None and ev.player_id in cands:
            return KeeperResolution(
                keeper_id=ev.player_id,
                effective_role="gk",
                status="corroborated_event",
                method="lineup+event",
                candidates=cands,
                defensive_event_id=ev.event_id,
                defensive_delta_sec=delta,
                anomalies=anomalies + ["same_minute_gk_change_resolved_by_event"],
                rationale=f"Cambio de portero en mismo minuto desambiguado por evento defensivo (+{delta:.2f}s).",
            )
        anomalies.append("same_minute_gk_change_ambiguous")
        return KeeperResolution(
            keeper_id=None,
            effective_role="unknown",
            status="ambiguous",
            method="ambiguous",
            candidates=cands,
            defensive_event_id=ev.event_id if ev else None,
            defensive_delta_sec=delta if ev else None,
            anomalies=anomalies,
            rationale=f"Cambio de portero en el mismo minuto del tiro sin orden fiable; candidatos={cands}.",
        )

    # Case 3: No nominal GK active on pitch (e.g., GK sent off with no subs left -> emergency GK, K05)
    if not gks_before and not gks_after:
        if emergency_evidence is not None:
            if emergency_evidence in union_active:
                if ev is not None and ev.player_id == emergency_evidence:
                    return KeeperResolution(
                        keeper_id=emergency_evidence,
                        effective_role="emergency_gk",
                        status="emergency_event",
                        method="emergency+event",
                        candidates=[emergency_evidence],
                        defensive_event_id=ev.event_id,
                        defensive_delta_sec=delta,
                        anomalies=anomalies + ["emergency_goalkeeper"],
                        rationale=f"Portero de emergencia ({emergency_evidence}) acreditado por evidencia y evento defensivo (+{delta:.2f}s).",
                    )
                return KeeperResolution(
                    keeper_id=emergency_evidence,
                    effective_role="emergency_gk",
                    status="corroborated_documented",
                    method="emergency+documented",
                    candidates=[emergency_evidence],
                    anomalies=anomalies + ["emergency_goalkeeper"],
                    rationale=f"Portero de emergencia ({emergency_evidence}) acreditado documentalmente.",
                )
            anomalies.append(f"emergency_player_not_active:{emergency_evidence}")
            return KeeperResolution(
                keeper_id=None,
                effective_role="unknown",
                status="conflict",
                method="conflict",
                candidates=[],
                anomalies=anomalies,
                rationale="Evidencia de portero de emergencia apunta a un jugador no activo en campo.",
            )

        # No documented emergency keeper -> never reassign the sent-off GK; flag for review
        cands = [ev.player_id] if (ev is not None and ev.player_id in union_active) else []
        anomalies.append("no_active_nominal_gk_needs_review")
        return KeeperResolution(
            keeper_id=None,
            effective_role="unknown",
            status="insufficient_source" if not cands else "ambiguous",
            method="unknown" if not cands else "ambiguous",
            candidates=cands,
            defensive_event_id=ev.event_id if ev else None,
            defensive_delta_sec=delta if ev else None,
            anomalies=anomalies,
            rationale="Sin portero nominal activo en el campo (posible expulsión/emergencia); requiere revisión.",
        )

    # Case 4: Multiple nominal GKs active simultaneously
    anomalies.append(f"multiple_active_gks:{gks_before}")
    if ev is not None and ev.player_id in gks_before:
        return KeeperResolution(
            keeper_id=ev.player_id,
            effective_role="gk",
            status="corroborated_event",
            method="lineup+event",
            candidates=gks_before,
            defensive_event_id=ev.event_id,
            defensive_delta_sec=delta,
            anomalies=anomalies,
            rationale="Múltiples porteros nominales activos; resuelto por evento defensivo.",
        )
    return KeeperResolution(
        keeper_id=None,
        effective_role="unknown",
        status="ambiguous",
        method="ambiguous",
        candidates=gks_before,
        anomalies=anomalies,
        rationale=f"Múltiples porteros nominales activos sin desambiguación: {gks_before}.",
    )


def blind_reprocess_wyscout_edition(raw_dir, archive_name: str, emergency_decisions: dict[int, int] | None = None) -> list[dict]:
    """Reprocess a Wyscout 2017/18 edition strictly from raw files without reading existing SQLite (K07)."""
    import json
    from pathlib import Path
    from .sources import archive_rows

    raw = Path(raw_dir)
    players = {p["wyId"]: p for p in json.loads((raw / "players.json").read_text(encoding="utf-8"))}
    matches = {
        m["wyId"]: m
        for m in archive_rows(raw / "matches.zip", f"matches_{archive_name}.json")
    }
    emergencies = emergency_decisions or {}

    results = []
    # Collect red cards per match with their exact Wyscout clock, and track shots + following event
    red_cards_by_match: dict[int, list[DisciplineEvent]] = {}
    pending = None
    event_order = 0

    def _process_shot(shot: dict, following_raw: dict | None, order_idx: int):
        mid = shot["matchId"]
        match = matches[mid]
        shot_team = shot["teamId"]
        opp_data = [v for v in match["teamsData"].values() if v["teamId"] != shot_team][0]
        form = opp_data["formation"]

        participations = []
        seen_pids = set()
        for r in form.get("lineup") or []:
            pid = r["playerId"]
            seen_pids.add(pid)
            p = players.get(pid)
            role = p["role"]["code2"] if p else "UNKNOWN"
            name = p["shortName"] if p else f"unknown:{pid}"
            participations.append(Participation(pid, role, starter=True, name=name))
        for r in form.get("bench") or []:
            pid = r["playerId"]
            if pid not in seen_pids:
                seen_pids.add(pid)
                p = players.get(pid)
                role = p["role"]["code2"] if p else "UNKNOWN"
                name = p["shortName"] if p else f"unknown:{pid}"
                participations.append(Participation(pid, role, starter=False, name=name))

        subs_raw = form.get("substitutions")
        subs = []
        if subs_raw not in (None, "null"):
            for s in subs_raw:
                subs.append(SubstitutionEvent(
                    player_out=s["playerOut"],
                    player_in=s["playerIn"],
                    clock=MatchClock.from_wyscout_sub_minute(int(s["minute"])),
                ))

        shot_clock = MatchClock.from_wyscout_event(shot["matchPeriod"], float(shot["eventSec"]), source_order=order_idx)
        following_ev = None
        if following_raw is not None:
            following_ev = DefensiveEvent(
                event_id=following_raw["id"],
                match_id=following_raw["matchId"],
                team_id=following_raw["teamId"],
                player_id=following_raw["playerId"],
                period=following_raw["matchPeriod"],
                event_sec=float(following_raw["eventSec"]),
                event_type=int(following_raw["eventId"]),
            )

        res = resolve_keeper(
            participations=participations,
            subs=subs,
            reds=list(red_cards_by_match.get(mid, [])),
            shot_clock=shot_clock,
            shot_match_id=mid,
            shot_team_id=shot_team,
            following=following_ev,
            emergency_evidence=emergencies.get(shot["id"]),
            substitutions_complete=True,
        )
        results.append({
            "attempt_id": shot["id"],
            "match_id": mid,
            "period": shot_clock.period,
            "clock": shot_clock.raw_label,
            "event_sec": shot_clock.second,
            "keeper_id": res.keeper_id,
            "effective_role": res.effective_role,
            "status": res.status,
            "method": res.method,
            "candidates": res.candidates,
            "defensive_event_id": res.defensive_event_id,
            "defensive_delta_sec": res.defensive_delta_sec,
            "anomalies": res.anomalies,
            "rationale": res.rationale,
        })

    for row in archive_rows(raw / "e.zip", f"events_{archive_name}.json"):
        event_order += 1
        if pending is not None:
            _process_shot(pending[0], row, pending[1])
            pending = None
        if row["subEventId"] == 35:
            pending = (row, event_order)
        if any(t["id"] in (1701, 1703) for t in row.get("tags", [])):
            card = "red" if any(t["id"] == 1701 for t in row["tags"]) else "second_yellow"
            clk = MatchClock.from_wyscout_event(row["matchPeriod"], float(row["eventSec"]), source_order=event_order)
            red_cards_by_match.setdefault(row["matchId"], []).append(
                DisciplineEvent(player_id=row["playerId"], card=card, clock=clk, on_pitch=True)
            )
    if pending is not None:
        _process_shot(pending[0], None, pending[1])

    return results
