"""Additive canonical v2 migration, fixture/person reconciliation, and field-level provenance (E2: OP-02.01 to OP-02.08, OP-02.12)."""
import argparse
import csv
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .history import inspect_score, read_goals, tokens
from .reconcile import clock
from .keepers import MatchClock

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data/open-penalty.sqlite"
SCHEMA_V2 = Path(__file__).with_name("schema_v2.sql")

COMPETITION_META = {
    "LaLiga": ("es-primera-m", "España", "male", "club_league", "Europe/Madrid"),
    "Premier League": ("en-premier-m", "Inglaterra", "male", "club_league", "Europe/London"),
    "Bundesliga": ("de-bundesliga-m", "Alemania", "male", "club_league", "Europe/Berlin"),
    "Serie A": ("it-serie-a-m", "Italia", "male", "club_league", "Europe/Rome"),
    "Ligue 1": ("fr-ligue-1-m", "Francia", "male", "club_league", "Europe/Paris"),
}


# 13,606 fixtures before the Schoch-only leagues + 27,383 league games in config/history/leagues.json.
EXPECTED_FIXTURES = 13606 + 27383
EXPECTED_SCHOCH_LEAGUES = 7067
LEAGUE_PREFIXES = ("en", "de", "it", "fr")


def _csv_minute(value: str) -> int | None:
    try:
        return sum(int(part) for part in value.split("+"))
    except ValueError:
        return None


def _goal_match(goals, game, names, inc):
    """Unique goals_time CSV row: same date, fixture label, scoring team, minute (±1) and a shared name token."""
    label = f"{names[game['home']]} vs. {names[game['away']]} {game['GH']}:{game['GA']}"
    candidates = goals.get((game["date"], label, names[game[inc["team"]]]), [])
    minute = clock(inc["minute"])
    hits = [i for i, g in candidates
            if (m := _csv_minute(g["time"])) is not None and abs(m - minute) <= 1
            and tokens(g["scoring_player"]) & tokens(inc["player_name"])]
    return hits[0] if len(hits) == 1 else None


def _score_complete(incidents, final) -> bool:
    """Tolerant version of history.inspect_score: an inconsistent sequence counts as incomplete."""
    try:
        return inspect_score(incidents, final)
    except Exception:
        return False


def _stable_id(prefix: str, *parts) -> str:
    payload = "|".join(str(p) for p in parts).encode("utf-8")
    return f"{prefix}:{hashlib.sha256(payload).hexdigest()[:16]}"


def drop_canonical_v2(db: sqlite3.Connection) -> None:
    """Cleanly remove v2 objects for rollback or idempotent rebuild without touching v1 tables/views (OP-02.12)."""
    for view in ("v2_attempts_view", "v2_review_summary"):
        db.execute(f"DROP VIEW IF EXISTS {view}")
    for table in (
        "v2_review_items",
        "v2_field_observations",
        "v2_legacy_keys",
        "v2_executions",
        "v2_awards",
        "v2_person_external_ids",
        "v2_person_roles",
        "v2_people",
        "v2_fixture_sources",
        "v2_fixtures",
        "v2_team_aliases",
        "v2_teams",
        "v2_editions",
        "v2_competitions",
    ):
        db.execute(f"DROP TABLE IF EXISTS {table}")


def build_canonical_v2(db: sqlite3.Connection, root: Path = ROOT, league_people: bool = True,
                       person_merges: bool = True) -> dict:
    """Populate additive v2_* canonical tables from v1 tables + versioned keeper configs (idempotent).

    league_people=False skips config/history/league_takers.csv (used by the script that generates it).
    person_merges=False skips config/history/person_merges.csv (used by scripts/build_person_merges.py).
    """
    from .preflight import prepare_all, keeper_documents, verify_snapshot_inputs
    prepare_all(root)
    verify_snapshot_inputs(db, root)
    drop_canonical_v2(db)
    db.executescript(SCHEMA_V2.read_text(encoding="utf-8"))

    # 1. Competitions & Editions
    spain_cfg = json.loads((root / "config/history/spain.json").read_text(encoding="utf-8"))
    laliga_pilot_cfg = json.loads((root / "config/laliga-2017-18.json").read_text(encoding="utf-8"))

    for comp_name, (cid, country, gender, kind, tz) in COMPETITION_META.items():
        db.execute(
            "INSERT INTO v2_competitions VALUES (?,?,?,?,?)",
            (cid, comp_name, country, gender, kind),
        )

    editions_map: dict[tuple[str, str], str] = {}

    def _ensure_edition(comp_name: str, season: str, expected_matches: int | None = None) -> str:
        key = (comp_name, season)
        if key in editions_map:
            return editions_map[key]
        cid, _, _, _, tz = COMPETITION_META[comp_name]
        eid = f"{cid}:{season.replace('/', '-')}"
        db.execute(
            "INSERT INTO v2_editions VALUES (?,?,?,?,?)",
            (eid, cid, season, tz, expected_matches),
        )
        editions_map[key] = eid
        return eid

    for (season,) in db.execute("SELECT season FROM es_seasons ORDER BY season"):
        _ensure_edition("LaLiga", season, 380)

    for comp, season, expected_m in db.execute("""
        SELECT d.competition, d.season, count(m.id)
        FROM editions d JOIN matches m ON m.edition_id=d.id
        GROUP BY d.id ORDER BY d.competition, d.season
    """):
        _ensure_edition(comp, season, expected_m)

    # 2. Teams & Aliases (unifying Spanish Schoch canonical names with Wyscout teamIds)
    teams_by_name: dict[tuple[str, str], str] = {}
    wy_team_to_v2: dict[int, str] = {}

    def _ensure_team(country: str, name: str) -> str:
        key = (country, name)
        if key in teams_by_name:
            return teams_by_name[key]
        tid = _stable_id("team", country, name)
        db.execute("INSERT INTO v2_teams VALUES (?,?,?,?)", (tid, name, country, "club"))
        teams_by_name[key] = tid
        return tid

    # Load all 42 Spanish clubs from config/history/spain.json
    slug_to_es_team_id: dict[str, str] = {}
    for slug, es_name in sorted(spain_cfg["teams"].items()):
        tid = _ensure_team("España", es_name)
        slug_to_es_team_id[slug] = tid
        db.execute(
            "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
            ("schoch_es", slug, tid, "2000/01", "2024/25"),
        )
        db.execute(
            "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
            ("laliga_name", es_name, tid, "2000/01", "2024/25"),
        )

    # Map LaLiga 2017/18 Wyscout teamIds to the exact Spanish canonical teams (shared slugs!)
    for slug, wy_tid in sorted(laliga_pilot_cfg["teams"].items()):
        tid = slug_to_es_team_id[slug]
        wy_team_to_v2[int(wy_tid)] = tid
        db.execute(
            "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
            ("wyscout", str(wy_tid), tid, "2017/18", "2017/18"),
        )

    # Remaining teams from the other 4 pilot leagues
    for wy_tid, name, comp in db.execute("""
        SELECT DISTINCT t.id, t.name, d.competition
        FROM teams t
        JOIN matches m ON m.home_id=t.id OR m.away_id=t.id
        JOIN editions d ON d.id=m.edition_id
        ORDER BY t.id
    """):
        if wy_tid in wy_team_to_v2:
            continue
        country = COMPETITION_META[comp][1]
        tid = _ensure_team(country, name)
        wy_team_to_v2[wy_tid] = tid
        db.execute(
            "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
            ("wyscout", str(wy_tid), tid, "2017/18", "2017/18"),
        )

    # 3. Fixtures: reconcile 9,500 Spanish fixtures + 1,826 5-league fixtures -> 10,946 unique fixtures (OP-02.02)
    es_fixture_map: dict[tuple[str, int], str] = {}
    wy_match_to_fixture: dict[int, str] = {}

    for season, gidx, ldate, home, away, hg, ag, has_ev, sc_comp, corr_url in db.execute("""
        SELECT season, game_idx, local_date, home, away, home_goals, away_goals, has_events, score_complete, correction_url
        FROM es_fixtures ORDER BY season, game_idx
    """):
        ed_id = editions_map[("LaLiga", season)]
        htid = teams_by_name[("España", home)]
        atid = teams_by_name[("España", away)]
        fid = _stable_id("fix", ed_id, ldate, htid, atid)
        db.execute(
            "INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (fid, ed_id, ldate, htid, atid, hg, ag, "played", has_ev, sc_comp, corr_url),
        )
        db.execute(
            "INSERT INTO v2_fixture_sources VALUES (?,?,?)",
            (fid, "schoch_es", f"{season}:{gidx}"),
        )
        es_fixture_map[(season, gidx)] = fid

    for mid, comp, season, ldate, hid, aid, hg, ag, sidx in db.execute("""
        SELECT m.id, d.competition, d.season, m.local_date, m.home_id, m.away_id, m.home_goals, m.away_goals, m.schoch_index
        FROM matches m JOIN editions d ON d.id=m.edition_id
        ORDER BY m.id
    """):
        ed_id = editions_map[(comp, season)]
        htid = wy_team_to_v2[hid]
        atid = wy_team_to_v2[aid]
        if comp == "LaLiga" and (season, sidx) in es_fixture_map:
            fid = es_fixture_map[(season, sidx)]
        else:
            fid = _stable_id("fix", ed_id, ldate, htid, atid)
            db.execute(
                "INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (fid, ed_id, ldate, htid, atid, hg, ag, "played", 1, 1, None),
            )
        db.execute(
            "INSERT INTO v2_fixture_sources VALUES (?,?,?)",
            (fid, "wyscout", str(mid)),
        )
        wy_match_to_fixture[mid] = fid

    # 4. People shared across taker and keeper roles (preserving OP00001..OP00515 + adding keepers.csv OP00516..OP00533, OP-02.03)
    wy_person_to_v2: dict[int, str] = {}
    people_roles: dict[str, set[str]] = {}

    def _add_person(pid: str, name: str, wy_id: int | None, role_tag: str):
        existing = db.execute("SELECT person_id, primary_role, wyscout_id FROM v2_people WHERE person_id=?", (pid,)).fetchone()
        if existing is None:
            db.execute("INSERT INTO v2_people VALUES (?,?,?,?)", (pid, name, wy_id, role_tag))
            people_roles[pid] = set()
        elif wy_id is not None and existing[2] is None:
            db.execute("UPDATE v2_people SET wyscout_id=? WHERE person_id=?", (wy_id, pid))
        if wy_id is not None:
            wy_person_to_v2[wy_id] = pid
            db.execute("INSERT OR IGNORE INTO v2_person_external_ids VALUES (?,?,?)", ("wyscout", str(wy_id), pid))

    def _grant_role(pid: str, role: str):
        db.execute("INSERT OR IGNORE INTO v2_person_roles VALUES (?,?)", (pid, role))
        people_roles.setdefault(pid, set()).add(role)
        roles = people_roles[pid]
        if "taker" in roles and ("keeper" in roles or "emergency_keeper" in roles):
            db.execute("UPDATE v2_people SET primary_role='both' WHERE person_id=?", (pid,))
        elif "keeper" in roles or "emergency_keeper" in roles:
            db.execute("UPDATE v2_people SET primary_role='GK' WHERE person_id=?", (pid,))

    # Preserve all 515 existing OP Spanish takers
    for pid, name, wy_id in db.execute("SELECT person_id, display_name, wyscout_id FROM es_people ORDER BY person_id"):
        _add_person(pid, name, wy_id, "taker")
        _grant_role(pid, "taker")

    # Add persistent Spanish keepers from config/history/keepers.csv (OP00516+)
    keepers_csv = root / "config/history/keepers.csv"
    if keepers_csv.exists():
        with keepers_csv.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                wy_id = int(row["wyscout_id"]) if row["wyscout_id"] else None
                # If this wyscout_id already exists as a taker, share the same OP ID (D03)
                pid = wy_person_to_v2.get(wy_id, row["person_id"]) if wy_id else row["person_id"]
                _add_person(pid, row["display_name"], wy_id, "GK")
                _grant_role(pid, "keeper")

    # One record per player: an OP record and the Wyscout 2017/18 record of the same player
    # (config/history/person_merges.csv, scripts/build_person_merges.py). The OP id stays; the
    # Wyscout id becomes its external id and wy:player:N is kept as a former id.
    merges_path = root / "config/history/person_merges.csv"
    if person_merges and merges_path.exists():
        with merges_path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                wy_id = int(row["wyscout_id"])
                if wy_id in wy_person_to_v2:
                    raise ValueError(f"person_merges: Wyscout {wy_id} ya tiene ficha {wy_person_to_v2[wy_id]}")
                if row["former_id"] != f"wy:player:{wy_id}":
                    raise ValueError(f"person_merges: former_id incoherente en {row['person_id']}")
                _add_person(row["person_id"], row["display_name"], wy_id, row["primary_role"])
                db.execute("INSERT INTO v2_person_external_ids VALUES (?,?,?)",
                           ("open_penalty_former_id", row["former_id"], row["person_id"]))

    # Add remaining Wyscout players (other 4 leagues takers & keepers) without duplicating anyone
    for wy_id, name in db.execute("SELECT id, name FROM players ORDER BY id"):
        if wy_id in wy_person_to_v2:
            continue
        pid = f"wy:player:{wy_id}"
        _add_person(pid, name, wy_id, "unknown")

    # Load all verified historical keeper season CSVs (full season files take precedence over *_sample.csv)
    verified_keepers_by_key: dict[str, tuple[dict, str]] = {}
    history_dir = root / "config/history"
    for spec in spain_cfg["seasons"]:
        year = spec["year"]
        if year < 2018:
            continue
        season = f"{year}/{(year+1)%100:02d}"
        csv_path = history_dir / f"keepers_{season.replace('/', '_')}.csv"
        games = json.loads((root / "data/raw" / spec["schoch"]).read_text())
        for row in keeper_documents(games, csv_path, "es", season):
            verified_keepers_by_key[row["event_key"]] = (row, csv_path.relative_to(root).as_posix())

    # Load verified field-level outcome decisions (save_confirmed / woodwork / off_target / annulled_retake)
    outcome_decisions_by_key: dict[str, dict] = {}
    outcome_dec_path = root / "config/history/outcome_decisions.csv"
    if outcome_dec_path.exists():
        with outcome_dec_path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row.get("field_name") == "outcome" and row.get("status") == "documented":
                    outcome_decisions_by_key[row["event_key"]] = row

    # 5. Awards, Executions, Legacy Keys, Field Observations & Review Queue (OP-02.04 to OP-02.08)
    obs_counter = 0

    def _add_obs(exec_id: str, field: str, source_id: str, raw_val, norm_val,
                 method: str, perspective: str | None = None, url: str | None = None, status: str = "active"):
        nonlocal obs_counter
        obs_counter += 1
        oid = f"obs:{obs_counter:06d}"
        db.execute(
            "INSERT INTO v2_field_observations VALUES (?,?,?,?,?,?,?,?,?,?)",
            (oid, exec_id, field, source_id,
             None if raw_val is None else str(raw_val),
             None if norm_val is None else str(norm_val),
             perspective, method, url, status),
        )

    def _add_review(exec_id: str, severity: str, category: str, reason: str):
        db.execute(
            "INSERT OR IGNORE INTO v2_review_items (execution_id, severity, category, reason) VALUES (?,?,?,?)",
            (exec_id, severity, category, reason),
        )

    # 5a. Load all 2,392 Spanish records (including the 113 paired with 2017/18 Wyscout)
    wy_linked_attempts = set()
    es_rows = db.execute("""
        SELECT l.event_key, l.season, l.game_idx, l.incident_idx, l.local_date, l.home, l.away, l.team,
               l.clock, l.minute, l.raw_name, l.taker, l.taker_id, l.keeper, l.keeper_id, l.foot,
               l.provider_side, l.height, l.target, l.keeper_direction, l.outcome, l.method,
               l.attempt_id, l.source, l.reference_url, l.person_id, l.identity_basis, l.identity_url, l.rationale,
               p.period, p.keeper_method, e.minute_delta, e.next_keeper_event
        FROM laliga l
        LEFT JOIN penalties p ON p.id = l.attempt_id
        LEFT JOIN evidence e ON e.attempt_id = l.attempt_id
        ORDER BY l.season, l.game_idx, l.incident_idx
    """).fetchall()

    for r in es_rows:
        (
            event_key, season, gidx, inc_idx, ldate, home, away, team,
            raw_clock, minute, raw_name, taker_name, wy_taker_id, keeper_name, wy_keeper_id, foot,
            provider_side, height, target, keeper_dir, outcome, method,
            attempt_id, source_file, ref_url, person_id, id_basis, id_url, rationale,
            wy_period, wy_kmethod, minute_delta, next_keeper_ev,
        ) = r

        fid = es_fixture_map[(season, gidx)]
        att_tid = teams_by_name[("España", team)]
        def_team = away if team == home else home
        def_tid = teams_by_name[("España", def_team)]

        clk = MatchClock.from_label(raw_clock, period=wy_period)
        award_id = _stable_id("awd", fid, att_tid, clk.period, clk.raw_label, inc_idx)
        exec_id = _stable_id("exe", award_id, 1)

        is_pass = outcome == "pass"
        exec_type = "indirect_pass" if is_pass else "direct_shot"
        is_valid = 0 if is_pass else 1
        excl_reason = "indirect_pass_executed" if is_pass else None

        # Apply documented field-level outcome refinement (never altering v1 tables)
        od_es = outcome_decisions_by_key.get(event_key)
        if od_es is not None and not attempt_id:
            dec_val = od_es["decided_value"]
            if dec_val == "annulled_retake":
                outcome = "annulled_retake"
                is_valid = 0
                excl_reason = "annulled_retake"
                method = "documented_outcome"
            else:
                outcome = "goal" if dec_val == "goal_confirmed" else dec_val
                method = "documented_outcome"

        # Keeper resolution: 2017/18 Wyscout OR verified 2018/19 keepers
        keeper_pid = None
        keeper_role = "unknown"
        keeper_method = "unknown"
        keeper_status = "insufficient_source"
        if wy_keeper_id is not None:
            wy_linked_attempts.add(attempt_id)
            keeper_pid = wy_person_to_v2[wy_keeper_id]
            keeper_role = "emergency_gk" if wy_kmethod == "emergency+event" else "gk"
            keeper_method = wy_kmethod
            keeper_status = "corroborated_event" if wy_kmethod == "lineup+event" else "inferred_intervals"
            _grant_role(keeper_pid, "emergency_keeper" if keeper_role == "emergency_gk" else "keeper")
        elif event_key in verified_keepers_by_key:
            sk, _ = verified_keepers_by_key[event_key]
            keeper_pid = sk["keeper_person_id"]
            keeper_role = "gk"
            keeper_method = (
                "documented_sub+schoch_subs"
                if sk.get("evidence_type") == "bdfutbol_match_report+sub_gk"
                else "documented_starter+schoch_subs"
            )
            keeper_status = "inferred_intervals"
            _grant_role(keeper_pid, "keeper")

        if person_id:
            _grant_role(person_id, "taker")

        db.execute(
            "INSERT INTO v2_awards VALUES (?,?,?,?,?,?,?,?,?,?)",
            (award_id, fid, att_tid, def_tid, "open_play", clk.period, clk.raw_label,
             clk.base_minute, clk.added_minute, "executed"),
        )
        db.execute(
            "INSERT INTO v2_executions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                exec_id, award_id, 1, event_key, person_id, raw_name, id_basis,
                keeper_pid, keeper_role, keeper_method, keeper_status,
                foot, provider_side, None, height, target, keeper_dir,
                exec_type, is_valid, excl_reason, outcome, method,
            ),
        )
        # Preserve legacy keys (wy:* AND es:*)
        db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (event_key, exec_id, "primary_v1"))
        if attempt_id is not None:
            es_alt = f"es:{season}:{gidx}:{inc_idx}"
            db.execute("INSERT OR IGNORE INTO v2_legacy_keys VALUES (?,?,?)", (es_alt, exec_id, "schoch_es"))

        # Field observations
        _add_obs(exec_id, "outcome", "e.zip" if attempt_id else source_file, outcome, outcome, method, url=ref_url)
        if od_es is not None and not attempt_id:
            _add_obs(exec_id, "outcome", "config/history/outcome_decisions.csv",
                     od_es["decided_value"], outcome, "documented_outcome", url=od_es["evidence_url"])
        if attempt_id:
            _add_obs(exec_id, "taker", "e.zip", wy_taker_id, person_id, "wyscout")
        else:
            _add_obs(exec_id, "taker", source_file, raw_name, person_id, id_basis or "unknown", url=id_url)
        if wy_keeper_id is not None:
            _add_obs(exec_id, "keeper", "matches.zip", wy_keeper_id, keeper_pid, keeper_method)
            if provider_side:
                _add_obs(exec_id, "ball_zone", "e.zip", provider_side, provider_side, "provider_tag", perspective="provider_unvalidated")
        elif event_key in verified_keepers_by_key:
            sk, k_source_id = verified_keepers_by_key[event_key]
            _add_obs(exec_id, "keeper", k_source_id,
                     sk["keeper_name"], keeper_pid, keeper_method, url=sk["starter_evidence_url"])

        # Review items (multiple reasons per event, never duplicating tickets, D06)
        if id_basis == "disputed":
            _add_review(exec_id, "high", "identity", "disputed_event_or_taker")
        elif id_basis == "club_season":
            _add_review(exec_id, "low", "identity", "context_only_attribution")
        if outcome == "unknown":
            _add_review(exec_id, "high", "outcome", "outcome_unknown")
        if is_pass:
            _add_review(exec_id, "low", "special", "indirect_pass_excluded_from_direct")
        if minute_delta and minute_delta != 0:
            _add_review(exec_id, "medium", "clock", "clock_delta")
        if wy_kmethod == "lineup":
            _add_review(exec_id, "medium", "keeper", "keeper_lineup_only")

    # 5b. Load the 428 non-Spanish 2017/18 pilot records (541 - 113 = 428)
    other_rows = db.execute("""
        SELECT p.id, p.competition, p.season, p.local_date, p.home, p.away, p.team,
               p.period, p.minute, p.schoch_clock, p.minute_delta, p.taker, p.keeper,
               p.keeper_method, p.keeper_direction, p.foot, p.provider_side, p.height,
               p.target, p.outcome, p.match_id, p.taker_id, p.keeper_id,
               a.team_id, e.schoch_name
        FROM penalties p
        JOIN attempts a ON a.id = p.id
        JOIN evidence e ON e.attempt_id = p.id
        WHERE p.id NOT IN (SELECT attempt_id FROM es_observations WHERE attempt_id IS NOT NULL)
        ORDER BY p.id
    """).fetchall()

    for r in other_rows:
        (
            aid, comp, season, ldate, home, away, team,
            period, minute, schoch_clock, minute_delta, taker_name, keeper_name,
            kmethod, kdir, foot, pside, height, target, outcome,
            mid, wy_tid_player, wy_kid, att_wy_team, schoch_name,
        ) = r
        fid = wy_match_to_fixture[mid]
        att_tid = wy_team_to_v2[att_wy_team]
        home_tid, away_tid = db.execute(
            "SELECT home_team_id, away_team_id FROM v2_fixtures WHERE fixture_id=?", (fid,)
        ).fetchone()
        def_tid = away_tid if att_tid == home_tid else home_tid

        raw_clock = schoch_clock or f"{minute}'"
        clk = MatchClock.from_label(raw_clock, period=period)
        event_key = f"wy:{aid}"
        award_id = _stable_id("awd", fid, att_tid, clk.period, clk.raw_label, aid)
        exec_id = _stable_id("exe", award_id, 1)

        taker_pid = wy_person_to_v2[wy_tid_player]
        keeper_pid = wy_person_to_v2[wy_kid] if wy_kid is not None else None
        _grant_role(taker_pid, "taker")
        krole = "unknown"
        if keeper_pid:
            krole = "emergency_gk" if kmethod == "emergency+event" else "gk"
            _grant_role(keeper_pid, "emergency_keeper" if krole == "emergency_gk" else "keeper")

        kstatus = (
            "emergency_event" if kmethod == "emergency+event"
            else "corroborated_event" if kmethod == "lineup+event"
            else "inferred_intervals" if kmethod == "lineup"
            else "insufficient_source"
        )

        db.execute(
            "INSERT INTO v2_awards VALUES (?,?,?,?,?,?,?,?,?,?)",
            (award_id, fid, att_tid, def_tid, "open_play", clk.period, clk.raw_label,
             clk.base_minute, clk.added_minute, "executed"),
        )
        db.execute(
            "INSERT INTO v2_executions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                exec_id, award_id, 1, event_key, taker_pid, schoch_name or taker_name, "wyscout",
                keeper_pid, krole, kmethod, kstatus,
                foot, pside, None, height, target, kdir,
                "direct_shot", 1, None, outcome, "paired",
            ),
        )
        db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (event_key, exec_id, "wyscout"))
        _add_obs(exec_id, "outcome", "e.zip", outcome, outcome, "paired")
        _add_obs(exec_id, "taker", "e.zip", wy_tid_player, taker_pid, "wyscout")
        if keeper_pid:
            _add_obs(exec_id, "keeper", "matches.zip", wy_kid, keeper_pid, kmethod)
        if pside:
            _add_obs(exec_id, "ball_zone", "e.zip", pside, pside, "provider_tag", perspective="provider_unvalidated")

        if minute_delta and minute_delta != 0:
            _add_review(exec_id, "medium", "clock", "clock_delta")
        if kmethod == "lineup":
            _add_review(exec_id, "medium", "keeper", "keeper_lineup_only")

    # 5c. Additive Premier League 2018/19-2024/25 historical expansion (when local Schoch raw cache & configs exist)
    eng_cfg_path = root / "config/history/england.json"
    raw_dir = root / "data/raw"
    if eng_cfg_path.exists():
        eng_cfg = json.loads(eng_cfg_path.read_text(encoding="utf-8"))
        eng_teams = eng_cfg["teams"]
        for slug, en_name in sorted(eng_teams.items()):
            tid = _ensure_team("Inglaterra", en_name)
            db.execute(
                "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                ("schoch_en", slug, tid, "2018/19", "2024/25"),
            )
            db.execute(
                "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                ("premier_name", en_name, tid, "2018/19", "2024/25"),
            )

        eng_people_path = root / "config/history/england_people.csv"
        if eng_people_path.exists():
            with eng_people_path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    wy_id = int(row["wyscout_id"]) if row["wyscout_id"] else None
                    pid = wy_person_to_v2.get(wy_id, row["person_id"]) if wy_id else row["person_id"]
                    _add_person(pid, row["display_name"], wy_id, row["primary_role"])
                    if row["primary_role"] in ("taker", "both"):
                        _grant_role(pid, "taker")
                    if row["primary_role"] in ("GK", "keeper", "both"):
                        _grant_role(pid, "keeper")

        for spec in eng_cfg["seasons"]:
            schoch_fn = spec["schoch"]
            schoch_path = raw_dir / schoch_fn
            kcsv_rel = spec["keepers_csv"]
            kcsv_path = root / kcsv_rel
            year = spec["year"]
            season = f"{year}/{(year + 1) % 100:02d}"
            ed_id = _ensure_edition("Premier League", season, 380)

            games = json.loads(schoch_path.read_text(encoding="utf-8"))
            rows = keeper_documents(games, kcsv_path, "en", season)
            if len(games) != 380 or len(rows) != spec["events"]:
                raise ValueError(f"Cobertura Premier League incompleta: {season}")
            k_by_key = {row["event_key"]: row for row in rows}
            for gidx, game in enumerate(games):
                home_name = eng_teams[game["home"]]
                away_name = eng_teams[game["away"]]
                htid = teams_by_name[("Inglaterra", home_name)]
                atid = teams_by_name[("Inglaterra", away_name)]
                ldate = game["date"]
                hg, ag = int(game["GH"]), int(game["GA"])
                incs = game["incident"]["incidents"]
                complete = inspect_score(incs, (hg, ag))

                fid = _stable_id("fix", ed_id, ldate, htid, atid)
                db.execute(
                    "INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (fid, ed_id, ldate, htid, atid, hg, ag, "played", int(bool(incs)), int(complete), None),
                )
                db.execute(
                    "INSERT INTO v2_fixture_sources VALUES (?,?,?)",
                    (fid, "schoch_en", f"{season}:{gidx}"),
                )

                for inc_idx, inc in enumerate(incs):
                    if inc.get("incident_type") != "Penalty Awarded":
                        continue
                    event_key = f"en:{season}:{gidx}:{inc_idx}"
                    krow = k_by_key[event_key]
                    att_side = inc["team"]
                    att_tid = htid if att_side == "home" else atid
                    def_tid = atid if att_side == "home" else htid
                    raw_clock = inc["minute"]
                    clk = MatchClock.from_label(raw_clock)
                    award_id = _stable_id("awd", fid, att_tid, clk.period, clk.raw_label, inc_idx)
                    exec_id = _stable_id("exe", award_id, 1)

                    if "home_score" in inc:
                        outcome, out_method = "goal_inferred", "score_event"
                    elif complete:
                        outcome, out_method = "not_scored_inferred", "score_balance"
                    else:
                        outcome, out_method = "unknown", "unknown"

                    en_is_valid = 1
                    en_excl_reason = None
                    od_en = outcome_decisions_by_key.get(event_key)
                    if od_en is not None:
                        dec_val = od_en["decided_value"]
                        if dec_val == "annulled_retake":
                            outcome = "annulled_retake"
                            en_is_valid = 0
                            en_excl_reason = "annulled_retake"
                            out_method = "documented_outcome"
                        else:
                            outcome = "goal" if dec_val == "goal_confirmed" else dec_val
                            out_method = "documented_outcome"

                    taker_pid = krow["taker_person_id"]
                    keeper_pid = krow["keeper_person_id"]
                    _grant_role(taker_pid, "taker")
                    _grant_role(keeper_pid, "keeper")
                    kmethod_en = (
                        "documented_sub+schoch_subs"
                        if krow.get("evidence_type") == "bdfutbol_match_report+sub_gk"
                        else "documented_starter+schoch_subs"
                    )

                    db.execute(
                        "INSERT INTO v2_awards VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (award_id, fid, att_tid, def_tid, "open_play", clk.period, clk.raw_label,
                         clk.base_minute, clk.added_minute, "executed"),
                    )
                    db.execute(
                        "INSERT INTO v2_executions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            exec_id, award_id, 1, event_key, taker_pid, inc["player_name"], "bdfutbol_squad",
                            keeper_pid, "gk", kmethod_en, "inferred_intervals",
                            None, None, None, None, None, None,
                            "direct_shot", en_is_valid, en_excl_reason, outcome, out_method,
                        ),
                    )
                    db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (event_key, exec_id, "schoch_en"))
                    _add_obs(exec_id, "outcome", schoch_fn, outcome, outcome, out_method)
                    if od_en is not None:
                        _add_obs(exec_id, "outcome", "config/history/outcome_decisions.csv",
                                 od_en["decided_value"], outcome, "documented_outcome", url=od_en["evidence_url"])
                    _add_obs(exec_id, "taker", kcsv_rel, inc["player_name"], taker_pid, "bdfutbol_squad", url=krow["starter_evidence_url"])
                    _add_obs(exec_id, "keeper", kcsv_rel, krow["keeper_name"], keeper_pid, kmethod_en, url=krow["starter_evidence_url"])

    # 5d. Schoch-only league history (Premier League 2002/03-2016/17, Bundesliga, Serie A, Ligue 1).
    # No keeper. Takers get a person from config/history/league_takers.csv (scripts/build_league_people.py);
    # homonyms that cannot be told apart keep the source name only. See config/history/leagues.json.
    leagues_path = root / "config/history/leagues.json"
    takers_path = root / "config/history/league_takers.csv"
    league_takers = {}
    if league_people and takers_path.exists():
        with takers_path.open(encoding="utf-8", newline="") as f:
            league_takers = {row["event_key"]: row for row in csv.DictReader(f)}
    if leagues_path.exists():
        leagues_cfg = json.loads(leagues_path.read_text(encoding="utf-8"))
        for league in leagues_cfg["leagues"]:
            comp, key = league["competition"], league["key"]
            country = COMPETITION_META[comp][1]
            alias_source = f"schoch_{key}"
            for slug, name in sorted(league["teams"].items()):
                tid = _ensure_team(country, name)
                db.execute("INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                           (alias_source, slug, tid, None, None))
            goals_fn = league["goals"]["schoch"]
            goals = read_goals(raw_dir / goals_fn)
            csv_names = league["goals_csv_names"]
            for spec in league["seasons"]:
                schoch_fn, year = spec["schoch"], spec["year"]
                season = f"{year}/{(year + 1) % 100:02d}"
                ed_id = _ensure_edition(comp, season, spec["league_games"])
                games = json.loads((raw_dir / schoch_fn).read_text(encoding="utf-8"))
                skip = {g["game_idx"] for g in spec.get("excluded_games", [])}
                if len(games) != spec["games"] or len(games) - len(skip) != spec["league_games"]:
                    raise ValueError(f"Cobertura {comp} incompleta: {season}")
                events = 0
                for gidx, game in enumerate(games):
                    if gidx in skip:
                        continue
                    htid = teams_by_name[(country, league["teams"][game["home"]])]
                    atid = teams_by_name[(country, league["teams"][game["away"]])]
                    ldate = game["date"]
                    hg, ag = int(game["GH"]), int(game["GA"])
                    incs = game["incident"]["incidents"]
                    complete = _score_complete(incs, (hg, ag))
                    fid = _stable_id("fix", ed_id, ldate, htid, atid)
                    db.execute(
                        "INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (fid, ed_id, ldate, htid, atid, hg, ag, "played", int(bool(incs)), int(complete), None),
                    )
                    db.execute("INSERT INTO v2_fixture_sources VALUES (?,?,?)", (fid, alias_source, f"{season}:{gidx}"))
                    for inc_idx, inc in enumerate(incs):
                        if inc.get("incident_type") != "Penalty Awarded":
                            continue
                        events += 1
                        event_key = f"{key}:{season}:{gidx}:{inc_idx}"
                        att_tid = htid if inc["team"] == "home" else atid
                        def_tid = atid if inc["team"] == "home" else htid
                        clk = MatchClock.from_label(inc["minute"])
                        award_id = _stable_id("awd", fid, att_tid, clk.period, clk.raw_label, inc_idx)
                        exec_id = _stable_id("exe", award_id, 1)
                        goal_row = None
                        if "home_score" in inc:
                            outcome, out_method = "goal_inferred", "score_event"
                        elif complete:
                            outcome, out_method = "not_scored_inferred", "score_balance"
                        else:
                            if game["home"] in csv_names and game["away"] in csv_names:
                                goal_row = _goal_match(goals, game, csv_names, inc)
                            outcome, out_method = ("goal_inferred", "goals_csv") if goal_row is not None else ("unknown", "unknown")
                        name = inc["player_name"].strip()
                        if not name:
                            raise ValueError(f"Lanzador vacío: {event_key}")
                        lt = league_takers.get(event_key)
                        if league_takers and lt is None:
                            raise ValueError(f"Lanzador sin resolver en league_takers.csv: {event_key}")
                        taker_pid = (lt or {}).get("person_id") or None
                        id_basis = lt["basis"] if lt else "schoch_name"
                        if taker_pid:
                            if db.execute("SELECT 1 FROM v2_people WHERE person_id=?", (taker_pid,)).fetchone() is None:
                                if not taker_pid.startswith("sc:"):
                                    raise ValueError(f"Persona existente desconocida: {taker_pid}")
                                _add_person(taker_pid, lt["display_name"], None, "taker")
                            _grant_role(taker_pid, "taker")
                        db.execute(
                            "INSERT INTO v2_awards VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (award_id, fid, att_tid, def_tid, "open_play", clk.period, clk.raw_label,
                             clk.base_minute, clk.added_minute, "executed"),
                        )
                        db.execute(
                            "INSERT INTO v2_executions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (
                                exec_id, award_id, 1, event_key, taker_pid, name, id_basis,
                                None, "unknown", "unknown", "insufficient_source",
                                None, None, None, None, None, None,
                                "direct_shot", 1, None, outcome, out_method,
                            ),
                        )
                        db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (event_key, exec_id, alias_source))
                        _add_obs(exec_id, "outcome", schoch_fn, outcome, outcome, out_method)
                        if goal_row is not None:
                            _add_obs(exec_id, "outcome", goals_fn, f"row {goal_row}", outcome, "goals_csv")
                        _add_obs(exec_id, "taker", schoch_fn, name, taker_pid,
                                 "schoch_name" if id_basis == "goals_csv_fullname" else id_basis)
                        if lt and lt["goals_row"]:
                            _add_obs(exec_id, "taker", goals_fn, lt["full_name"], taker_pid, "goals_csv_fullname")
                        if outcome == "unknown":
                            _add_review(exec_id, "high", "outcome", "outcome_unknown")
                        _add_review(exec_id, "low", "identity",
                                    "identity_by_name" if taker_pid else "source_name_only")
                        _add_review(exec_id, "low", "keeper", "keeper_not_sourced")
                if events != spec["events"]:
                    raise ValueError(f"Penaltis {comp} {season}: {events} != {spec['events']}")

    parity = verify_v1_v2_parity(db)
    if (not parity["parity_ok"] or parity["v2_fixtures"] != EXPECTED_FIXTURES
            or parity["v2_additive_premier"] != 713 or parity["v2_additive_schoch_leagues"] != EXPECTED_SCHOCH_LEAGUES):
        raise ValueError(f"Modelo incompleto: {parity}")
    db.commit()
    return parity


def withdraw_source(db: sqlite3.Connection, source_id: str) -> dict:
    """Withdraw a source's active observations and degrade dependent fields in v2_executions (OP-02.04 / D04)."""
    affected_keepers = db.execute(
        "SELECT DISTINCT execution_id FROM v2_field_observations WHERE source_id=? AND field_name='keeper' AND status='active'",
        (source_id,),
    ).fetchall()
    cur = db.execute(
        "UPDATE v2_field_observations SET status='withdrawn' WHERE source_id=? AND status='active'",
        (source_id,),
    )
    degraded = 0
    for (exec_id,) in affected_keepers:
        remaining = db.execute(
            "SELECT normalized_value, method FROM v2_field_observations WHERE execution_id=? AND field_name='keeper' AND status='active' LIMIT 1",
            (exec_id,),
        ).fetchone()
        if remaining is None:
            db.execute(
                "UPDATE v2_executions SET keeper_person_id=NULL, keeper_role='unknown', keeper_method='unknown', keeper_status='insufficient_source' WHERE execution_id=?",
                (exec_id,),
            )
            degraded += 1
    db.commit()
    return {"source_id": source_id, "observations_withdrawn": cur.rowcount, "keepers_degraded": degraded}


def verify_v1_v2_parity(db: sqlite3.Connection) -> dict:
    """Verify exact 1-to-1 parity between v1 views and v2 canonical tables (OP-02.06)."""
    v1_all = db.execute("SELECT count(*), count(DISTINCT event_key) FROM all_records").fetchone()
    v2_all = db.execute("SELECT count(*), count(DISTINCT event_key) FROM v2_attempts_view").fetchone()
    v1_es = db.execute("SELECT count(*) FROM laliga").fetchone()[0]
    v2_es = db.execute("SELECT count(*) FROM v2_attempts_view WHERE competition='LaLiga'").fetchone()[0]
    v2_es_keepers = db.execute(
        "SELECT count(keeper_person_id) FROM v2_attempts_view WHERE competition='LaLiga'"
    ).fetchone()[0]
    v2_premier = db.execute(
        "SELECT count(*) FROM v2_attempts_view WHERE competition='Premier League'"
    ).fetchone()[0]
    v2_premier_keepers = db.execute(
        "SELECT count(keeper_person_id) FROM v2_attempts_view WHERE competition='Premier League'"
    ).fetchone()[0]
    v2_fixtures = db.execute("SELECT count(*) FROM v2_fixtures").fetchone()[0]
    v2_people = db.execute("SELECT count(*) FROM v2_people").fetchone()[0]
    v2_reviews_total = db.execute("SELECT count(*) FROM v2_review_items").fetchone()[0]
    v2_reviews_events = db.execute("SELECT count(DISTINCT execution_id) FROM v2_review_items").fetchone()[0]

    # Exact v1 preservation: all 2,820 v1 all_records exist 1-to-1 in v2; extra rows are strictly additive v2 expansions (en:*)
    missing_in_v2 = db.execute(
        "SELECT count(*) FROM all_records WHERE event_key NOT IN (SELECT event_key FROM v2_attempts_view)"
    ).fetchone()[0]
    extra_in_v2 = db.execute(
        "SELECT count(*) FROM v2_attempts_view WHERE event_key NOT IN (SELECT event_key FROM all_records)"
    ).fetchone()[0]
    additive_en = db.execute(
        "SELECT count(*) FROM v2_attempts_view WHERE event_key LIKE 'en:%' AND season >= '2018/19'"
    ).fetchone()[0]
    additive_leagues = db.execute(
        "SELECT count(*) FROM v2_attempts_view WHERE substr(event_key,1,3) IN ('en:','de:','it:','fr:') "
        "AND NOT (event_key LIKE 'en:%' AND season >= '2018/19')"
    ).fetchone()[0]

    integrity = db.execute("PRAGMA integrity_check").fetchall()
    fk = db.execute("PRAGMA foreign_key_check").fetchall()

    return {
        "parity_ok": (
            v2_all[0] == v2_all[1]
            and v1_all[0] + additive_en + additive_leagues == v2_all[0]
            and v1_es == v2_es
            and missing_in_v2 == 0
            and extra_in_v2 == additive_en + additive_leagues
            and integrity == [("ok",)]
            and len(fk) == 0
        ),
        "v1_all_records": v1_all,
        "v2_attempts_view": v2_all,
        "v1_laliga": v1_es,
        "v2_laliga": v2_es,
        "v2_laliga_with_keeper": v2_es_keepers,
        "v2_premier_total": v2_premier,
        "v2_premier_with_keeper": v2_premier_keepers,
        "v2_additive_premier": additive_en,
        "v2_additive_schoch_leagues": additive_leagues,
        "v2_fixtures": v2_fixtures,
        "v2_people": v2_people,
        "v2_review_items": v2_reviews_total,
        "v2_review_distinct_events": v2_reviews_events,
        "missing_in_v2": missing_in_v2,
        "extra_in_v2": extra_in_v2,
        "integrity_ok": integrity == [("ok",)],
        "foreign_key_errors": len(fk),
    }


def main():
    parser = argparse.ArgumentParser(description="Construir y validar el modelo canónico v2 (aditivo)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db)) as db:
        result = verify_v1_v2_parity(db) if args.verify_only else build_canonical_v2(db, ROOT)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
