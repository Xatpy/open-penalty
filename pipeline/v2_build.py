"""Steps that fill the v2_* tables, in the order canonical.build_canonical_v2 runs them.

Each step reads the v1 tables and the versioned files in config/, and leaves in the builder what the next ones need."""
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

from .history import inspect_score, read_goals, tokens
from .keepers import MatchClock
from .match_keepers import DECISIONS, KEEPER_SOURCES, METHODS, PEOPLE, keeper_of, load_match_keepers
from .reconcile import clock
from .public import COMMENTARY_PENALTIES, FOOTY_PENALTIES
from .recent import MATCHES, PENALTIES, INITIAL, load_recent
from .zones import DIVE, ZONE_SOURCES, dive, load_zones, miss_ending, resolve

COMPETITION_META = {
    "LaLiga": ("es-primera-m", "España", "male", "club_league", "Europe/Madrid"),
    "Premier League": ("en-premier-m", "Inglaterra", "male", "club_league", "Europe/London"),
    "Bundesliga": ("de-bundesliga-m", "Alemania", "male", "club_league", "Europe/Berlin"),
    "Serie A": ("it-serie-a-m", "Italia", "male", "club_league", "Europe/Rome"),
    "Ligue 1": ("fr-ligue-1-m", "Francia", "male", "club_league", "Europe/Paris"),
}


# 13,606 fixtures before the Schoch-only leagues + 27,383 league games in config/history/leagues.json + 1,752 of 2025/26.
EXPECTED_FIXTURES = 13606 + 27383 + 1752
EXPECTED_SCHOCH_LEAGUES = 7067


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


def _missing_from_goals(goals, game, names, inc) -> bool:
    """True when the goals_time CSV lists every goal of the penalty's team in that match and none
    of them is within a minute of the penalty: the penalty was not one of the goals."""
    label = f"{names[game['home']]} vs. {names[game['away']]} {game['GH']}:{game['GA']}"
    listed = goals.get((game["date"], label, names[game[inc["team"]]]), [])
    if len(listed) != int(game["GH" if inc["team"] == "home" else "GA"]):
        return False
    minutes = [_csv_minute(g["time"]) for _, g in listed]
    return all(m is not None and abs(m - clock(inc["minute"])) > 1 for m in minutes)


def _settled_by_the_goals(goals, game, names, incidents, inc_idx, takers):
    """(outcome, method, row of the list of goals) of a penalty that the match file leaves without a result.

    The old match files name the scorers but carry no running score. The penalty was scored when the
    other goals of its team and its penalties add up to the final score and the list of goals has one of
    the same player within five minutes, apart from the ones that the match file has as ordinary goals.
    It was not when the other goals already add up and the list has no other goal of that player.
    """
    inc = incidents[inc_idx]
    final = int(game["GH" if inc["team"] == "home" else "GA"])
    label = f"{names[game['home']]} vs. {names[game['away']]} {game['GH']}:{game['GA']}"
    listed = goals.get((game["date"], label, names[game[inc["team"]]]), [])
    if len(listed) != final:
        return None
    own = [x for x in incidents if x["team"] == inc["team"]]
    others = [x for x in own if x["incident_type"] in ("Goal", "Own goal")]
    penalties = sum(x["incident_type"] == "Penalty Awarded" for x in own)
    called = set().union(*(tokens(t) for t in takers if t))
    left = {i: _csv_minute(g["time"]) for i, g in listed if tokens(g["scoring_player"]) & called}
    if None in left.values():
        return None
    scorers = {i: tokens(g["scoring_player"]) for i, g in listed}
    for x in others:
        surname = tokens(x["player_name"].split()[-1])
        if x["incident_type"] == "Goal" and (
                same := [i for i in left if surname & scorers[i] or scorers[i] <= tokens(x["player_name"])]):
            del left[min(same, key=lambda i: abs(left[i] - clock(x["minute"])))]
    near = [i for i, m in left.items() if abs(m - clock(inc["minute"])) <= 5]
    if len(others) + penalties == final and len(near) == 1:
        return "goal_inferred", "goals_csv", near[0]
    if len(others) == final and not left:
        return "not_scored_inferred", "score_balance", None
    return None


def _score_complete(incidents, final) -> bool:
    """Tolerant version of history.inspect_score: an inconsistent sequence counts as incomplete."""
    try:
        return inspect_score(incidents, final)
    except Exception:
        return False


LEAGUE_OF_KEY = {"es": "LaLiga", "en": "Premier League", "de": "Bundesliga", "it": "Serie A", "fr": "Ligue 1"}


def _stable_id(prefix: str, *parts) -> str:
    payload = "|".join(str(p) for p in parts).encode("utf-8")
    return f"{prefix}:{hashlib.sha256(payload).hexdigest()[:16]}"


def _decided(decision, is_valid, excl_reason):
    """(outcome, method, is_valid, exclusion_reason) after a documented decision of outcome_decisions.csv."""
    value = decision["decided_value"]
    if value == "annulled_retake":
        return value, "documented_outcome", 0, value
    return "goal" if value == "goal_confirmed" else value, "documented_outcome", is_valid, excl_reason


class ModelBuilder:
    STEPS = ("editions", "teams", "fixtures", "people", "documents", "laliga", "pilot", "premier", "leagues", "recent", "commentary", "zones", "merged_records", "keepers")

    def __init__(self, db: sqlite3.Connection, root: Path, league_people: bool, person_merges: bool, match_keepers: bool = True):
        self.db, self.root, self.raw_dir = db, root, root / "data/raw"
        self.league_people, self.person_merges, self.match_keepers = league_people, person_merges, match_keepers
        self.spain_cfg = json.loads((root / "config/history/spain.json").read_text(encoding="utf-8"))
        self.laliga_pilot_cfg = json.loads((root / "config/laliga-2017-18.json").read_text(encoding="utf-8"))
        self.editions_map: dict[tuple[str, str], str] = {}
        self.teams_by_name: dict[tuple[str, str], str] = {}
        self.wy_team_to_v2: dict[int, str] = {}
        self.es_fixture_map: dict[tuple[str, int], str] = {}
        self.wy_match_to_fixture: dict[int, str] = {}
        self.wy_person_to_v2: dict[int, str] = {}
        self.people_roles: dict[str, set[str]] = {}
        self.verified_keepers_by_key: dict[str, tuple[dict, str]] = {}
        self.outcome_decisions_by_key: dict[str, dict] = {}
        self.taker_decisions_by_key: dict[str, dict] = {}
        self.league_takers: dict[str, dict] = {}
        self.obs_counter = 0

    def run(self) -> None:
        for step in self.STEPS:
            getattr(self, step)()

    # ---- shared by the steps ----

    def _ensure_edition(self, comp_name: str, season: str, expected_matches: int | None = None) -> str:
        key = (comp_name, season)
        if key in self.editions_map:
            return self.editions_map[key]
        cid, _, _, _, tz = COMPETITION_META[comp_name]
        eid = f"{cid}:{season.replace('/', '-')}"
        self.db.execute(
            "INSERT INTO v2_editions VALUES (?,?,?,?,?)",
            (eid, cid, season, tz, expected_matches),
        )
        self.editions_map[key] = eid
        return eid

    def _ensure_team(self, country: str, name: str) -> str:
        key = (country, name)
        if key in self.teams_by_name:
            return self.teams_by_name[key]
        tid = _stable_id("team", country, name)
        self.db.execute("INSERT INTO v2_teams VALUES (?,?,?,?)", (tid, name, country, "club"))
        self.teams_by_name[key] = tid
        return tid

    def _add_person(self, pid: str, name: str, wy_id: int | None, role_tag: str):
        existing = self.db.execute("SELECT person_id, primary_role, wyscout_id FROM v2_people WHERE person_id=?", (pid,)).fetchone()
        if existing is None:
            self.db.execute("INSERT INTO v2_people VALUES (?,?,?,?)", (pid, name, wy_id, role_tag))
            self.people_roles[pid] = set()
        elif wy_id is not None and existing[2] is None:
            self.db.execute("UPDATE v2_people SET wyscout_id=? WHERE person_id=?", (wy_id, pid))
        if wy_id is not None:
            self.wy_person_to_v2[wy_id] = pid
            self.db.execute("INSERT OR IGNORE INTO v2_person_external_ids VALUES (?,?,?)", ("wyscout", str(wy_id), pid))

    def _grant_role(self, pid: str, role: str):
        self.db.execute("INSERT OR IGNORE INTO v2_person_roles VALUES (?,?)", (pid, role))
        self.people_roles.setdefault(pid, set()).add(role)
        roles = self.people_roles[pid]
        if "taker" in roles and ("keeper" in roles or "emergency_keeper" in roles):
            self.db.execute("UPDATE v2_people SET primary_role='both' WHERE person_id=?", (pid,))
        elif "keeper" in roles or "emergency_keeper" in roles:
            self.db.execute("UPDATE v2_people SET primary_role='GK' WHERE person_id=?", (pid,))

    def _add_obs(self, exec_id: str, field: str, source_id: str, raw_val, norm_val,
                 method: str, perspective: str | None = None, url: str | None = None, status: str = "active"):
        self.obs_counter += 1
        oid = f"obs:{self.obs_counter:06d}"
        self.db.execute(
            "INSERT INTO v2_field_observations VALUES (?,?,?,?,?,?,?,?,?,?)",
            (oid, exec_id, field, source_id,
             None if raw_val is None else str(raw_val),
             None if norm_val is None else str(norm_val),
             perspective, method, url, status),
        )

    def _add_review(self, exec_id: str, severity: str, category: str, reason: str):
        self.db.execute(
            "INSERT OR IGNORE INTO v2_review_items (execution_id, severity, category, reason) VALUES (?,?,?,?)",
            (exec_id, severity, category, reason),
        )

    def _add_shot(self, fid: str, att_tid: str, def_tid: str, clk: MatchClock, part, event_key: str, *fields) -> str:
        """One penalty awarded and its only execution. fields: the columns of v2_executions after event_key."""
        award_id = _stable_id("awd", fid, att_tid, clk.period, clk.raw_label, part)
        exec_id = _stable_id("exe", award_id, 1)
        self.db.execute(
            "INSERT INTO v2_awards VALUES (?,?,?,?,?,?,?,?,?,?)",
            (award_id, fid, att_tid, def_tid, "open_play", clk.period, clk.raw_label,
             clk.base_minute, clk.added_minute, "executed"),
        )
        self.db.execute(
            "INSERT INTO v2_executions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (exec_id, award_id, 1, event_key, *fields),
        )
        return exec_id

    def editions(self) -> None:
        """Competitions and seasons."""
        # 1. Competitions & Editions
        for comp_name, (cid, country, gender, kind, tz) in COMPETITION_META.items():
            self.db.execute(
                "INSERT INTO v2_competitions VALUES (?,?,?,?,?)",
                (cid, comp_name, country, gender, kind),
            )

        for (season,) in self.db.execute("SELECT season FROM es_seasons ORDER BY season"):
            self._ensure_edition("LaLiga", season, 380)

        for comp, season, expected_m in self.db.execute("""
            SELECT d.competition, d.season, count(m.id)
            FROM editions d JOIN matches m ON m.edition_id=d.id
            GROUP BY d.id ORDER BY d.competition, d.season
        """):
            self._ensure_edition(comp, season, expected_m)

    def teams(self) -> None:
        """Clubs and the names each source gives them."""
        # 2. Teams & Aliases (unifying Spanish Schoch canonical names with Wyscout teamIds)
        # Load all 42 Spanish clubs from config/history/spain.json
        slug_to_es_team_id: dict[str, str] = {}
        for slug, es_name in sorted(self.spain_cfg["teams"].items()):
            tid = self._ensure_team("España", es_name)
            slug_to_es_team_id[slug] = tid
            self.db.execute(
                "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                ("schoch_es", slug, tid, "2000/01", "2024/25"),
            )
            self.db.execute(
                "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                ("laliga_name", es_name, tid, "2000/01", "2024/25"),
            )

        # Map LaLiga 2017/18 Wyscout teamIds to the exact Spanish canonical teams (shared slugs!)
        for slug, wy_tid in sorted(self.laliga_pilot_cfg["teams"].items()):
            tid = slug_to_es_team_id[slug]
            self.wy_team_to_v2[int(wy_tid)] = tid
            self.db.execute(
                "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                ("wyscout", str(wy_tid), tid, "2017/18", "2017/18"),
            )

        # Remaining teams from the other 4 pilot leagues
        for wy_tid, name, comp in self.db.execute("""
            SELECT DISTINCT t.id, t.name, d.competition
            FROM teams t
            JOIN matches m ON m.home_id=t.id OR m.away_id=t.id
            JOIN editions d ON d.id=m.edition_id
            ORDER BY t.id
        """):
            if wy_tid in self.wy_team_to_v2:
                continue
            country = COMPETITION_META[comp][1]
            tid = self._ensure_team(country, name)
            self.wy_team_to_v2[wy_tid] = tid
            self.db.execute(
                "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                ("wyscout", str(wy_tid), tid, "2017/18", "2017/18"),
            )

    def fixtures(self) -> None:
        """Matches, one per real match."""
        # 3. Fixtures: reconcile 9,500 Spanish fixtures + 1,826 5-league fixtures -> 10,946 unique fixtures (OP-02.02)
        for season, gidx, ldate, home, away, hg, ag, has_ev, sc_comp, corr_url in self.db.execute("""
            SELECT season, game_idx, local_date, home, away, home_goals, away_goals, has_events, score_complete, correction_url
            FROM es_fixtures ORDER BY season, game_idx
        """):
            ed_id = self.editions_map[("LaLiga", season)]
            htid = self.teams_by_name[("España", home)]
            atid = self.teams_by_name[("España", away)]
            fid = _stable_id("fix", ed_id, ldate, htid, atid)
            self.db.execute(
                "INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (fid, ed_id, ldate, htid, atid, hg, ag, "played", has_ev, sc_comp, corr_url),
            )
            self.db.execute(
                "INSERT INTO v2_fixture_sources VALUES (?,?,?)",
                (fid, "schoch_es", f"{season}:{gidx}"),
            )
            self.es_fixture_map[(season, gidx)] = fid

        for mid, comp, season, ldate, hid, aid, hg, ag, sidx in self.db.execute("""
            SELECT m.id, d.competition, d.season, m.local_date, m.home_id, m.away_id, m.home_goals, m.away_goals, m.schoch_index
            FROM matches m JOIN editions d ON d.id=m.edition_id
            ORDER BY m.id
        """):
            ed_id = self.editions_map[(comp, season)]
            htid = self.wy_team_to_v2[hid]
            atid = self.wy_team_to_v2[aid]
            if comp == "LaLiga" and (season, sidx) in self.es_fixture_map:
                fid = self.es_fixture_map[(season, sidx)]
            else:
                fid = _stable_id("fix", ed_id, ldate, htid, atid)
                self.db.execute(
                    "INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (fid, ed_id, ldate, htid, atid, hg, ag, "played", 1, 1, None),
                )
            self.db.execute(
                "INSERT INTO v2_fixture_sources VALUES (?,?,?)",
                (fid, "wyscout", str(mid)),
            )
            self.wy_match_to_fixture[mid] = fid

    def people(self) -> None:
        """Takers and keepers, one record per player."""
        # 4. People shared across taker and keeper roles (preserving OP00001..OP00515 + adding keepers.csv OP00516..OP00533, OP-02.03)
        # Preserve all 515 existing OP Spanish takers
        for pid, name, wy_id in self.db.execute("SELECT person_id, display_name, wyscout_id FROM es_people ORDER BY person_id"):
            self._add_person(pid, name, wy_id, "taker")
            self._grant_role(pid, "taker")

        # Add persistent Spanish keepers from config/history/keepers.csv (OP00516+)
        keepers_csv = self.root / "config/history/keepers.csv"
        if keepers_csv.exists():
            with keepers_csv.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    wy_id = int(row["wyscout_id"]) if row["wyscout_id"] else None
                    # If this wyscout_id already exists as a taker, share the same OP ID (D03)
                    pid = self.wy_person_to_v2.get(wy_id, row["person_id"]) if wy_id else row["person_id"]
                    self._add_person(pid, row["display_name"], wy_id, "GK")
                    self._grant_role(pid, "keeper")

        # One record per player: an OP record and the Wyscout 2017/18 record of the same player
        # (config/history/person_merges.csv, scripts/build_person_merges.py). The OP id stays; the
        # Wyscout id becomes its external id and wy:player:N is kept as a former id.
        merges_path = self.root / "config/history/person_merges.csv"
        if self.person_merges and merges_path.exists():
            with merges_path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    wy_id = int(row["wyscout_id"])
                    if wy_id in self.wy_person_to_v2:
                        raise ValueError(f"person_merges: Wyscout {wy_id} ya tiene ficha {self.wy_person_to_v2[wy_id]}")
                    if row["former_id"] != f"wy:player:{wy_id}":
                        raise ValueError(f"person_merges: former_id incoherente en {row['person_id']}")
                    self._add_person(row["person_id"], row["display_name"], wy_id, row["primary_role"])
                    self.db.execute("INSERT INTO v2_person_external_ids VALUES (?,?,?)",
                                    ("open_penalty_former_id", row["former_id"], row["person_id"]))

        # Add remaining Wyscout players (other 4 leagues takers & keepers) without duplicating anyone
        for wy_id, name in self.db.execute("SELECT id, name FROM players ORDER BY id"):
            if wy_id in self.wy_person_to_v2:
                continue
            pid = f"wy:player:{wy_id}"
            self._add_person(pid, name, wy_id, "unknown")

    def documents(self) -> None:
        """Checked keeper lists and outcome decisions, by event key."""
        from .preflight import keeper_documents
        # Load all verified historical keeper season CSVs (full season files take precedence over *_sample.csv)
        history_dir = self.root / "config/history"
        for spec in self.spain_cfg["seasons"]:
            year = spec["year"]
            if year < 2018:
                continue
            season = f"{year}/{(year+1)%100:02d}"
            csv_path = history_dir / f"keepers_{season.replace('/', '_')}.csv"
            games = json.loads((self.root / "data/raw" / spec["schoch"]).read_text())
            for row in keeper_documents(games, csv_path, "es", season):
                self.verified_keepers_by_key[row["event_key"]] = (row, csv_path.relative_to(self.root).as_posix())

        # Load verified field-level outcome decisions (save_confirmed / woodwork / off_target / annulled_retake)
        outcome_dec_path = self.root / "config/history/outcome_decisions.csv"
        if outcome_dec_path.exists():
            with outcome_dec_path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    if row.get("field_name") == "outcome" and row.get("status") == "documented":
                        self.outcome_decisions_by_key[row["event_key"]] = row
                    elif row.get("field_name") == "taker":
                        self.taker_decisions_by_key[row["event_key"]] = row

    def laliga(self) -> None:
        """LaLiga 2000-2025."""
        # 5a. Load all 2,392 Spanish records (including the 113 paired with 2017/18 Wyscout)
        es_rows = self.db.execute("""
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

        goals_fn = self.spain_cfg["goals"]["schoch"]
        goals, games = read_goals(self.raw_dir / goals_fn), {}
        files = {f"{s['year']}/{(s['year'] + 1) % 100:02d}": s["schoch"] for s in self.spain_cfg["seasons"]}

        for r in es_rows:
            (
                event_key, season, gidx, inc_idx, ldate, home, away, team,
                raw_clock, minute, raw_name, taker_name, wy_taker_id, keeper_name, wy_keeper_id, foot,
                provider_side, height, target, keeper_dir, outcome, method,
                attempt_id, source_file, ref_url, person_id, id_basis, id_url, rationale,
                wy_period, wy_kmethod, minute_delta, next_keeper_ev,
            ) = r

            fid = self.es_fixture_map[(season, gidx)]
            att_tid = self.teams_by_name[("España", team)]
            def_team = away if team == home else home
            def_tid = self.teams_by_name[("España", def_team)]

            clk = MatchClock.from_label(raw_clock, period=wy_period)

            is_pass = outcome == "pass"
            exec_type = "indirect_pass" if is_pass else "direct_shot"
            is_valid = 0 if is_pass else 1
            excl_reason = "indirect_pass_executed" if is_pass else None

            # Apply documented field-level outcome refinement (never altering v1 tables)
            source_outcome, source_method = outcome, method
            settled = None
            if outcome == "unknown" and id_basis != "disputed":
                if season not in games:
                    games[season] = json.loads((self.raw_dir / files[season]).read_text(encoding="utf-8"))
                game = games[season][gidx]
                settled = _settled_by_the_goals(goals, game, self.spain_cfg["teams"], game["incident"]["incidents"],
                                                inc_idx, (raw_name, taker_name))
                if settled:
                    outcome, method = settled[:2]
            decision = None if attempt_id else self.outcome_decisions_by_key.get(event_key)
            if decision:
                outcome, method, is_valid, excl_reason = _decided(decision, is_valid, excl_reason)

            # Keeper resolution: 2017/18 Wyscout OR verified 2018/19 keepers
            keeper_pid = None
            keeper_role = "unknown"
            keeper_method = "unknown"
            keeper_status = "insufficient_source"
            if wy_keeper_id is not None:
                keeper_pid = self.wy_person_to_v2[wy_keeper_id]
                keeper_role = "emergency_gk" if wy_kmethod == "emergency+event" else "gk"
                keeper_method = wy_kmethod
                keeper_status = "corroborated_event" if wy_kmethod == "lineup+event" else "inferred_intervals"
                self._grant_role(keeper_pid, "emergency_keeper" if keeper_role == "emergency_gk" else "keeper")
            elif event_key in self.verified_keepers_by_key:
                sk, _ = self.verified_keepers_by_key[event_key]
                keeper_pid = sk["keeper_person_id"]
                keeper_role = "gk"
                keeper_method = (
                    "documented_sub+schoch_subs"
                    if sk.get("evidence_type") == "bdfutbol_match_report+sub_gk"
                    else "documented_starter+schoch_subs"
                )
                keeper_status = "inferred_intervals"
                self._grant_role(keeper_pid, "keeper")

            source_basis = id_basis or "unknown"
            corrected = None if attempt_id else self.taker_decisions_by_key.get(event_key)
            if corrected:
                (person_id,), = self.db.execute("SELECT person_id FROM v2_people WHERE display_name=?", (corrected["decided_value"],))
                id_basis = "correction"
            if person_id:
                self._grant_role(person_id, "taker")

            exec_id = self._add_shot(
                fid, att_tid, def_tid, clk, inc_idx,
                event_key, person_id, raw_name, id_basis,
                keeper_pid, keeper_role, keeper_method, keeper_status,
                foot, provider_side, None, height, target, keeper_dir,
                exec_type, is_valid, excl_reason, outcome, method,
            )
            # Preserve legacy keys (wy:* AND es:*)
            self.db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (event_key, exec_id, "primary_v1"))
            if attempt_id is not None:
                es_alt = f"es:{season}:{gidx}:{inc_idx}"
                self.db.execute("INSERT OR IGNORE INTO v2_legacy_keys VALUES (?,?,?)", (es_alt, exec_id, "schoch_es"))

            # Field observations
            # The source is cited with what it says; the documented decision is a separate observation.
            self._add_obs(exec_id, "outcome", "e.zip" if attempt_id else source_file, source_outcome, source_outcome, source_method, url=ref_url)
            if settled:
                self._add_obs(exec_id, "outcome", goals_fn, f"row {settled[2]}" if settled[2] is not None else f"{game['GH']}-{game['GA']}",
                              *settled[:2])
            if decision:
                self._add_obs(exec_id, "outcome", "config/history/outcome_decisions.csv",
                              decision["decided_value"], outcome, "documented_outcome", url=decision["evidence_url"])
            if attempt_id:
                self._add_obs(exec_id, "taker", "e.zip", wy_taker_id, person_id, "wyscout")
            else:
                self._add_obs(exec_id, "taker", source_file, raw_name, None if corrected else person_id, "schoch_name" if corrected else source_basis, url=id_url)
                if corrected:
                    self._add_obs(exec_id, "taker", "config/history/outcome_decisions.csv", corrected["decided_value"], person_id,
                                  id_basis, url=corrected["evidence_url"])
            if wy_keeper_id is not None:
                self._add_obs(exec_id, "keeper", "matches.zip", wy_keeper_id, keeper_pid, keeper_method)
                if provider_side:
                    self._add_obs(exec_id, "ball_zone", "e.zip", provider_side, provider_side, "provider_tag", perspective="provider_unvalidated")
            elif event_key in self.verified_keepers_by_key:
                sk, k_source_id = self.verified_keepers_by_key[event_key]
                self._add_obs(exec_id, "keeper", k_source_id,
                              sk["keeper_name"], keeper_pid, keeper_method, url=sk["starter_evidence_url"])

            # Review items (multiple reasons per event, never duplicating tickets, D06)
            if id_basis == "disputed":
                self._add_review(exec_id, "high", "identity", "disputed_event_or_taker")
            elif id_basis == "club_season":
                self._add_review(exec_id, "low", "identity", "context_only_attribution")
            if outcome == "unknown":
                self._add_review(exec_id, "high", "outcome", "outcome_unknown")
            if is_pass:
                self._add_review(exec_id, "low", "special", "indirect_pass_excluded_from_direct")
            if minute_delta and minute_delta != 0:
                self._add_review(exec_id, "medium", "clock", "clock_delta")
            if wy_kmethod == "lineup":
                self._add_review(exec_id, "medium", "keeper", "keeper_lineup_only")

    def pilot(self) -> None:
        """The other four leagues in 2017/18."""
        # 5b. Load the 428 non-Spanish 2017/18 pilot records (541 - 113 = 428)
        other_rows = self.db.execute("""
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
            fid = self.wy_match_to_fixture[mid]
            att_tid = self.wy_team_to_v2[att_wy_team]
            home_tid, away_tid = self.db.execute(
                "SELECT home_team_id, away_team_id FROM v2_fixtures WHERE fixture_id=?", (fid,)
            ).fetchone()
            def_tid = away_tid if att_tid == home_tid else home_tid

            raw_clock = schoch_clock or f"{minute}'"
            clk = MatchClock.from_label(raw_clock, period=period)
            event_key = f"wy:{aid}"

            taker_pid = self.wy_person_to_v2[wy_tid_player]
            keeper_pid = self.wy_person_to_v2[wy_kid] if wy_kid is not None else None
            self._grant_role(taker_pid, "taker")
            krole = "unknown"
            if keeper_pid:
                krole = "emergency_gk" if kmethod == "emergency+event" else "gk"
                self._grant_role(keeper_pid, "emergency_keeper" if krole == "emergency_gk" else "keeper")

            kstatus = (
                "emergency_event" if kmethod == "emergency+event"
                else "corroborated_event" if kmethod == "lineup+event"
                else "inferred_intervals" if kmethod == "lineup"
                else "insufficient_source"
            )

            exec_id = self._add_shot(
                fid, att_tid, def_tid, clk, aid,
                event_key, taker_pid, schoch_name or taker_name, "wyscout",
                keeper_pid, krole, kmethod, kstatus,
                foot, pside, None, height, target, kdir,
                "direct_shot", 1, None, outcome, "paired",
            )
            self.db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (event_key, exec_id, "wyscout"))
            self._add_obs(exec_id, "outcome", "e.zip", outcome, outcome, "paired")
            self._add_obs(exec_id, "taker", "e.zip", wy_tid_player, taker_pid, "wyscout")
            if keeper_pid:
                self._add_obs(exec_id, "keeper", "matches.zip", wy_kid, keeper_pid, kmethod)
            if pside:
                self._add_obs(exec_id, "ball_zone", "e.zip", pside, pside, "provider_tag", perspective="provider_unvalidated")

            if minute_delta and minute_delta != 0:
                self._add_review(exec_id, "medium", "clock", "clock_delta")
            if kmethod == "lineup":
                self._add_review(exec_id, "medium", "keeper", "keeper_lineup_only")

    def premier(self) -> None:
        """Premier League 2018-2025."""
        from .preflight import keeper_documents
        # 5c. Additive Premier League 2018/19-2024/25 historical expansion (when local Schoch raw cache & configs exist)
        eng_cfg_path = self.root / "config/history/england.json"
        if eng_cfg_path.exists():
            eng_cfg = json.loads(eng_cfg_path.read_text(encoding="utf-8"))
            eng_teams = eng_cfg["teams"]
            for slug, en_name in sorted(eng_teams.items()):
                tid = self._ensure_team("Inglaterra", en_name)
                self.db.execute(
                    "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                    ("schoch_en", slug, tid, "2018/19", "2024/25"),
                )
                self.db.execute(
                    "INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                    ("premier_name", en_name, tid, "2018/19", "2024/25"),
                )

            eng_people_path = self.root / "config/history/england_people.csv"
            if eng_people_path.exists():
                with eng_people_path.open(encoding="utf-8", newline="") as f:
                    for row in csv.DictReader(f):
                        wy_id = int(row["wyscout_id"]) if row["wyscout_id"] else None
                        pid = self.wy_person_to_v2.get(wy_id, row["person_id"]) if wy_id else row["person_id"]
                        self._add_person(pid, row["display_name"], wy_id, row["primary_role"])
                        if row["primary_role"] in ("taker", "both"):
                            self._grant_role(pid, "taker")
                        if row["primary_role"] in ("GK", "keeper", "both"):
                            self._grant_role(pid, "keeper")

            for spec in eng_cfg["seasons"]:
                schoch_fn = spec["schoch"]
                schoch_path = self.raw_dir / schoch_fn
                kcsv_rel = spec["keepers_csv"]
                kcsv_path = self.root / kcsv_rel
                year = spec["year"]
                season = f"{year}/{(year + 1) % 100:02d}"
                ed_id = self._ensure_edition("Premier League", season, 380)

                games = json.loads(schoch_path.read_text(encoding="utf-8"))
                rows = keeper_documents(games, kcsv_path, "en", season)
                if len(games) != 380 or len(rows) != spec["events"]:
                    raise ValueError(f"Cobertura Premier League incompleta: {season}")
                k_by_key = {row["event_key"]: row for row in rows}
                for gidx, game in enumerate(games):
                    home_name = eng_teams[game["home"]]
                    away_name = eng_teams[game["away"]]
                    htid = self.teams_by_name[("Inglaterra", home_name)]
                    atid = self.teams_by_name[("Inglaterra", away_name)]
                    ldate = game["date"]
                    hg, ag = int(game["GH"]), int(game["GA"])
                    incs = game["incident"]["incidents"]
                    complete = inspect_score(incs, (hg, ag))

                    fid = _stable_id("fix", ed_id, ldate, htid, atid)
                    self.db.execute(
                        "INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (fid, ed_id, ldate, htid, atid, hg, ag, "played", int(bool(incs)), int(complete), None),
                    )
                    self.db.execute(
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

                        if "home_score" in inc:
                            outcome, out_method = "goal_inferred", "score_event"
                        elif complete:
                            outcome, out_method = "not_scored_inferred", "score_balance"
                        else:
                            outcome, out_method = "unknown", "unknown"

                        is_valid, excl_reason = 1, None
                        source_outcome, source_method = outcome, out_method
                        decision = self.outcome_decisions_by_key.get(event_key)
                        if decision:
                            outcome, out_method, is_valid, excl_reason = _decided(decision, is_valid, excl_reason)

                        taker_pid = krow["taker_person_id"]
                        keeper_pid = krow["keeper_person_id"]
                        self._grant_role(taker_pid, "taker")
                        self._grant_role(keeper_pid, "keeper")
                        kmethod_en = (
                            "documented_sub+schoch_subs"
                            if krow.get("evidence_type") == "bdfutbol_match_report+sub_gk"
                            else "documented_starter+schoch_subs"
                        )

                        exec_id = self._add_shot(
                            fid, att_tid, def_tid, clk, inc_idx,
                            event_key, taker_pid, inc["player_name"], "bdfutbol_squad",
                            keeper_pid, "gk", kmethod_en, "inferred_intervals",
                            None, None, None, None, None, None,
                            "direct_shot", is_valid, excl_reason, outcome, out_method,
                        )
                        self.db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (event_key, exec_id, "schoch_en"))
                        self._add_obs(exec_id, "outcome", schoch_fn, source_outcome, source_outcome, source_method)
                        if decision:
                            self._add_obs(exec_id, "outcome", "config/history/outcome_decisions.csv",
                                          decision["decided_value"], outcome, "documented_outcome", url=decision["evidence_url"])
                        self._add_obs(exec_id, "taker", kcsv_rel, inc["player_name"], taker_pid, "bdfutbol_squad", url=krow["starter_evidence_url"])
                        self._add_obs(exec_id, "keeper", kcsv_rel, krow["keeper_name"], keeper_pid, kmethod_en, url=krow["starter_evidence_url"])

    def leagues(self) -> None:
        """The rest of the seasons, from Schoch only."""
        # 5d. Schoch-only league history (Premier League 2002/03-2016/17, Bundesliga, Serie A, Ligue 1).
        # No keeper. Takers get a person from config/history/league_takers.csv (scripts/build_league_people.py);
        # homonyms that cannot be told apart keep the source name only. See config/history/leagues.json.
        leagues_path = self.root / "config/history/leagues.json"
        takers_path = self.root / "config/history/league_takers.csv"
        if self.league_people and takers_path.exists():
            with takers_path.open(encoding="utf-8", newline="") as f:
                self.league_takers = {row["event_key"]: row for row in csv.DictReader(f)}
        if leagues_path.exists():
            leagues_cfg = json.loads(leagues_path.read_text(encoding="utf-8"))
            for league in leagues_cfg["leagues"]:
                comp, key = league["competition"], league["key"]
                country = COMPETITION_META[comp][1]
                alias_source = f"schoch_{key}"
                for slug, name in sorted(league["teams"].items()):
                    tid = self._ensure_team(country, name)
                    self.db.execute("INSERT OR IGNORE INTO v2_team_aliases VALUES (?,?,?,?,?)",
                                    (alias_source, slug, tid, None, None))
                goals_fn = league["goals"]["schoch"]
                goals = read_goals(self.raw_dir / goals_fn)
                csv_names = league["goals_csv_names"]
                for spec in league["seasons"]:
                    schoch_fn, year = spec["schoch"], spec["year"]
                    season = f"{year}/{(year + 1) % 100:02d}"
                    ed_id = self._ensure_edition(comp, season, spec["league_games"])
                    games = json.loads((self.raw_dir / schoch_fn).read_text(encoding="utf-8"))
                    skip = {g["game_idx"] for g in spec.get("excluded_games", [])}
                    if len(games) != spec["games"] or len(games) - len(skip) != spec["league_games"]:
                        raise ValueError(f"Cobertura {comp} incompleta: {season}")
                    events = 0
                    for gidx, game in enumerate(games):
                        if gidx in skip:
                            continue
                        htid = self.teams_by_name[(country, league["teams"][game["home"]])]
                        atid = self.teams_by_name[(country, league["teams"][game["away"]])]
                        ldate = game["date"]
                        hg, ag = int(game["GH"]), int(game["GA"])
                        incs = game["incident"]["incidents"]
                        complete = _score_complete(incs, (hg, ag))
                        fid = _stable_id("fix", ed_id, ldate, htid, atid)
                        self.db.execute(
                            "INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (fid, ed_id, ldate, htid, atid, hg, ag, "played", int(bool(incs)), int(complete), None),
                        )
                        self.db.execute("INSERT INTO v2_fixture_sources VALUES (?,?,?)", (fid, alias_source, f"{season}:{gidx}"))
                        for inc_idx, inc in enumerate(incs):
                            if inc.get("incident_type") != "Penalty Awarded":
                                continue
                            events += 1
                            event_key = f"{key}:{season}:{gidx}:{inc_idx}"
                            att_tid = htid if inc["team"] == "home" else atid
                            def_tid = atid if inc["team"] == "home" else htid
                            clk = MatchClock.from_label(inc["minute"])
                            goal_row = None
                            in_goals_csv = game["home"] in csv_names and game["away"] in csv_names
                            if "home_score" in inc:
                                outcome, out_method = "goal_inferred", "score_event"
                            elif complete:
                                outcome, out_method = "not_scored_inferred", "score_balance"
                            else:
                                if in_goals_csv:
                                    goal_row = _goal_match(goals, game, csv_names, inc)
                                outcome, out_method = ("goal_inferred", "goals_csv") if goal_row is not None else ("unknown", "unknown")
                            source_outcome, source_method = outcome, out_method
                            settled = None
                            if outcome == "unknown" and in_goals_csv:
                                settled = _settled_by_the_goals(
                                    goals, game, csv_names, incs, inc_idx,
                                    (inc["player_name"], (self.league_takers.get(event_key) or {}).get("display_name")))
                                if settled:
                                    outcome, out_method, goal_row = settled
                            # The incident file counts a goal that the final score does not have.
                            contradicted = ("home_score" in inc and not complete and in_goals_csv
                                            and _missing_from_goals(goals, game, csv_names, inc))
                            if contradicted:
                                outcome, out_method = "not_scored_inferred", "score_balance"
                            deduced, deduced_method, is_valid, excl_reason = outcome, out_method, 1, None
                            decision = self.outcome_decisions_by_key.get(event_key)
                            if decision:
                                outcome, out_method, is_valid, excl_reason = _decided(decision, is_valid, excl_reason)
                            name = inc["player_name"].strip()
                            if not name:
                                raise ValueError(f"Lanzador vacío: {event_key}")
                            lt = self.league_takers.get(event_key)
                            if self.league_takers and lt is None:
                                raise ValueError(f"Lanzador sin resolver en league_takers.csv: {event_key}")
                            taker_pid = (lt or {}).get("person_id") or None
                            id_basis = lt["basis"] if lt else "schoch_name"
                            if taker_pid:
                                if self.db.execute("SELECT 1 FROM v2_people WHERE person_id=?", (taker_pid,)).fetchone() is None:
                                    if not taker_pid.startswith("sc:"):
                                        raise ValueError(f"Persona existente desconocida: {taker_pid}")
                                    self._add_person(taker_pid, lt["display_name"], None, "taker")
                                self._grant_role(taker_pid, "taker")
                            exec_id = self._add_shot(
                                fid, att_tid, def_tid, clk, inc_idx,
                                event_key, taker_pid, name, id_basis,
                                None, "unknown", "unknown", "insufficient_source",
                                None, None, None, None, None, None,
                                "direct_shot", is_valid, excl_reason, outcome, out_method,
                            )
                            self.db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (event_key, exec_id, alias_source))
                            self._add_obs(exec_id, "outcome", schoch_fn, source_outcome, source_outcome, source_method)
                            if contradicted:
                                self._add_obs(exec_id, "outcome", goals_fn, f"{hg}-{ag}", deduced, deduced_method)
                                self._add_review(exec_id, "medium", "outcome", "source_contradiction")
                            if goal_row is not None:
                                self._add_obs(exec_id, "outcome", goals_fn, f"row {goal_row}", deduced, "goals_csv")
                            elif settled:
                                self._add_obs(exec_id, "outcome", goals_fn, f"{hg}-{ag}", *settled[:2])
                            if decision:
                                self._add_obs(exec_id, "outcome", "config/history/outcome_decisions.csv",
                                              decision["decided_value"], outcome, "documented_outcome", url=decision["evidence_url"])
                            from_goals = bool(lt and lt["goals_row"])
                            corrected = self.taker_decisions_by_key.get(event_key)
                            self._add_obs(exec_id, "taker", schoch_fn, name, None if corrected else taker_pid,
                                          "schoch_name" if from_goals or corrected else id_basis)
                            if corrected:
                                self._add_obs(exec_id, "taker", "config/history/outcome_decisions.csv",
                                              corrected["decided_value"], taker_pid, id_basis, url=corrected["evidence_url"])
                            if from_goals:
                                self._add_obs(exec_id, "taker", goals_fn, lt["full_name"], taker_pid, id_basis)
                            if outcome == "unknown":
                                self._add_review(exec_id, "high", "outcome", "outcome_unknown")
                            self._add_review(exec_id, "low", "identity",
                                        "identity_by_name" if taker_pid else "source_name_only")
                            self._add_review(exec_id, "low", "keeper", "keeper_not_sourced")
                    if events != spec["events"]:
                        raise ValueError(f"Penaltis {comp} {season}: {events} != {spec['events']}")

    def recent(self) -> None:
        """The matches of the seasons that Schoch does not have yet (scripts/build_recent_seasons.py)."""
        for m in load_recent(self.root):
            comp = LEAGUE_OF_KEY[m["league"]]
            country = COMPETITION_META[comp][1]
            clubs = 18 if m["league"] in ("de", "fr") else 20
            ed_id = self._ensure_edition(comp, m["season"], clubs * (clubs - 1))
            home, away = self._ensure_team(country, m["home"]), self._ensure_team(country, m["away"])
            fid = _stable_id("fix", ed_id, m["date"], home, away)
            self.db.execute("INSERT INTO v2_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (fid, ed_id, m["date"], home, away, *m["score"], "played", 1, 1, None))
            self.db.execute("INSERT INTO v2_fixture_sources VALUES (?,?,?)", (fid, "11footy", m["prefix"]))

    def commentary(self) -> None:
        """Penalties that Schoch does not log. The match is Schoch's; the penalty, of the commentary
        (scripts/build_commentary_penalties.py) or of the match events of 11footy (scripts/build_11footy_penalties.py).
        In the seasons that Schoch does not have yet the match is of 11footy too."""
        if not self.league_takers:
            return
        for source, part, method in ((COMMENTARY_PENALTIES, "commentary", "commentary_only"),
                                     (FOOTY_PENALTIES, "11footy", "event_list_only"),
                                     (PENALTIES, "11footy", "event_list")):
            if (self.root / source).exists():
                self._added_penalties(source, part, method)

    def _added_penalties(self, source: str, part: str, method: str) -> None:
        england = json.loads((self.root / "config/history/england.json").read_text(encoding="utf-8"))
        leagues = json.loads((self.root / "config/history/leagues.json").read_text(encoding="utf-8"))["leagues"]
        files = {(key, spec["year"]): spec["schoch"]
                 for key, seasons in (("es", self.spain_cfg["seasons"]), ("en", england["seasons"]),
                                      *((lg["key"], lg["seasons"]) for lg in leagues)) for spec in seasons}
        with (self.root / source).open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                key, season, gidx, _ = row["event_key"].split(":")
                log, place = (f"schoch_{key}", f"{season}:{gidx}") if source != PENALTIES else ("11footy", f"{key}:{season}:{gidx}")
                fid, home, away = self.db.execute(
                    "SELECT f.fixture_id, f.home_team_id, f.away_team_id FROM v2_fixture_sources s JOIN v2_fixtures f USING(fixture_id) "
                    "WHERE s.source_system=? AND s.external_key=?", (log, place)).fetchone()
                team = self.teams_by_name[COMPETITION_META[LEAGUE_OF_KEY[key]][1], row["team"]]
                if team not in (home, away):
                    raise ValueError(f"{row['event_key']}: {row['team']} no jugó ese partido")
                pid = row["person_id"]
                if self.db.execute("SELECT 1 FROM v2_people WHERE person_id=?", (pid,)).fetchone() is None:
                    if not pid.startswith("sc:"):
                        raise ValueError(f"Persona existente desconocida: {pid}")
                    self._add_person(pid, row["display_name"], None, "taker")
                self._grant_role(pid, "taker")
                if row["former_id"]:
                    self._retire(row["former_id"], pid)
                basis = f"{part}_{row['basis']}"
                minute = row["minute"]
                if minute.isdigit() and int(minute) > 90:  # league games have no extra time: 91 is 90+1
                    minute = f"90+{int(minute) - 90}"
                clock = MatchClock.from_label(f"{minute}'")
                exec_id = self._add_shot(
                    fid, team, away if team == home else home, clock, part,
                    row["event_key"], pid, row["source_player"], basis,
                    None, "unknown", "unknown", "insufficient_source",
                    None, None, None, None, None, None,
                    "direct_shot", 1, None, row["outcome"], method,
                )
                self.db.execute("INSERT INTO v2_legacy_keys VALUES (?,?,?)", (row["event_key"], exec_id, part))
                if source == PENALTIES:
                    self._add_obs(exec_id, "fixture", MATCHES, gidx, fid, "11footy_fixture", url=row["evidence_url"])
                else:
                    self._add_obs(exec_id, "fixture", files[key, int(season[:4])], gidx, fid, "schoch_fixture")
                self._add_obs(exec_id, "outcome", row["source_id"], row["outcome"], row["outcome"], method, url=row["evidence_url"])
                self._add_obs(exec_id, "taker", source, row["source_player"], pid, basis, url=row["evidence_url"])
                self._add_review(exec_id, "low", "identity", "identity_by_name")
                self._add_review(exec_id, "low", "keeper", "keeper_not_sourced")

    def zones(self) -> None:
        """Side, height and foot from the shot descriptions (config/history/shot_zones_*.csv).

        Wyscout keeps its own zones in 2017/18; there the other sources only serve to compare.
        The same commentary, or the coordinates, tells how a miss ended when no other source does. Documented outcomes stay.
        """
        for key, sources in load_zones(self.root).items():
            found = self.db.execute("SELECT execution_id, outcome FROM v2_executions WHERE legacy_event_key=?",
                                    (key,)).fetchone()
            if found is None:
                if not self.league_takers and ":c" in key:  # commentary() has not run
                    continue
                raise ValueError(f"Zona de un penalti desconocido: {key}")
            if key.startswith("wy:"):
                continue
            exec_id, outcome = found
            ending = miss_ending(sources) if outcome == "not_scored_inferred" else None
            if ending:
                told, method = ending
                self.db.execute("UPDATE v2_executions SET outcome=?, outcome_method=? WHERE execution_id=?", (told, method, exec_id))
                for source, row in sources.items():
                    if ZONE_SOURCES[source] == method:
                        self._add_obs(exec_id, "outcome", source, row["source_zone"], told, method,
                                      url=row["evidence_url"])
            zone = resolve(sources)
            if zone is None:
                self._add_review(exec_id, "medium", "ball_zone", "sources_disagree_on_side")
            else:
                self.db.execute(
                    "UPDATE v2_executions SET provider_side=?, canonical_ball_side=?, height=?, foot=?, target=? "
                    "WHERE execution_id=?",
                    (zone["side"], zone["side"], zone["height"], zone["foot"], zone["target"], exec_id))
            if moved := dive(sources):
                self.db.execute("UPDATE v2_executions SET keeper_direction=? WHERE execution_id=?", (moved, exec_id))
            for source, row in sources.items():
                if row.get(DIVE):
                    self._add_obs(exec_id, "keeper_direction", source, row[DIVE], row[DIVE], ZONE_SOURCES[source],
                                  perspective="taker", url=row["evidence_url"])
                self._add_obs(exec_id, "ball_zone", source, row["source_zone"], row["side"] or None,
                              ZONE_SOURCES[source], perspective="taker", url=row["evidence_url"])

    def merged_records(self) -> None:
        """Retired ids and full names."""
        # Records of one player joined by scripts/build_league_people.py: the retired id stays as a former id.
        league_merges_path = self.root / "config/history/league_person_merges.csv"
        if self.league_takers and league_merges_path.exists():
            with league_merges_path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    if self.db.execute("SELECT 1 FROM v2_people WHERE person_id=?", (row["former_id"],)).fetchone():
                        raise ValueError(f"league_person_merges: {row['former_id']} sigue teniendo ficha")
                    self.db.execute("INSERT INTO v2_person_external_ids VALUES (?,?,?)",
                                    ("open_penalty_former_id", row["former_id"], row["person_id"]))

        names_path = self.root / "config/history/person_names.csv"
        if self.league_takers and names_path.exists():
            with names_path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    if self.db.execute("UPDATE v2_people SET display_name=? WHERE person_id=? AND display_name=?",
                                  (row["display_name"], row["person_id"], row["previous_name"])).rowcount != 1:
                        raise ValueError(f"person_names: {row['person_id']} no se llama {row['previous_name']}")

        recent_path = self.root / PENALTIES
        if self.league_takers and recent_path.exists():  # a record known by an initial takes the full name
            with recent_path.open(encoding="utf-8", newline="") as f:
                full = {row["person_id"]: row["display_name"] for row in csv.DictReader(f)}
            for pid, name in self.db.execute("SELECT person_id, display_name FROM v2_people WHERE display_name LIKE '_. %'").fetchall():
                if pid in full:  # the initial is kept: it comes back if this source is withdrawn (export_static)
                    self.db.execute("INSERT INTO v2_person_external_ids VALUES (?,?,?)", (INITIAL, name, pid))
                    self.db.execute("UPDATE v2_people SET display_name=? WHERE person_id=?", (full[pid], pid))

    def keepers(self) -> None:
        """Goalkeepers of the line-ups (config/history/match_keepers_*.csv) where nobody else gives one."""
        path = self.root / PEOPLE
        if not self.match_keepers or not path.exists():
            return
        with path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                pid = row["person_id"]
                known = self.db.execute("SELECT display_name FROM v2_people WHERE person_id=?", (pid,)).fetchone()
                if known is None:
                    if not pid.startswith("gk:"):
                        raise ValueError(f"Persona existente desconocida: {pid}")
                    self._add_person(pid, row["display_name"], None, "GK")
                elif known[0] != (row["previous_name"] or row["display_name"]):
                    raise ValueError(f"{PEOPLE}: {pid} no se llama {row['previous_name'] or row['display_name']}")
                else:
                    self.db.execute("UPDATE v2_people SET display_name=? WHERE person_id=?", (row["display_name"], pid))
                if row["former_id"]:
                    self._retire(row["former_id"], pid)
        lineups = load_match_keepers(self.root)
        for row in (s[DECISIONS] for s in lineups.values() if DECISIONS in s):  # who only appears in a decision
            if self.db.execute("SELECT 1 FROM v2_people WHERE person_id=?", (row["person_id"],)).fetchone() is None:
                if not row["person_id"].startswith("gk:"):
                    raise ValueError(f"Persona existente desconocida: {row['person_id']}")
                self._add_person(row["person_id"], row["source_player"], None, "GK")
        for key, sources in lineups.items():
            found = self.db.execute("SELECT execution_id, keeper_person_id FROM v2_executions WHERE legacy_event_key=?", (key,)).fetchone()
            if found is None:
                raise ValueError(f"Portero de un penalti desconocido: {key}")
            exec_id, known = found
            if known:
                continue
            keeper = keeper_of(sources)
            if keeper is None:
                self._add_review(exec_id, "medium", "keeper", "lineups_disagree")
            else:
                outfield = keeper[1] == METHODS["outfield"]
                status = "documented" if DECISIONS in sources else "inferred_intervals"
                self.db.execute("UPDATE v2_executions SET keeper_person_id=?, keeper_method=?, keeper_role=?, keeper_status=? WHERE execution_id=?",
                                (*keeper, "emergency_gk" if outfield else "gk", status, exec_id))
                self.db.execute("DELETE FROM v2_review_items WHERE execution_id=? AND reason='keeper_not_sourced'", (exec_id,))
                self._grant_role(keeper[0], "emergency_keeper" if outfield else "keeper")
            for source in KEEPER_SOURCES:
                if row := sources.get(source):
                    self._add_obs(exec_id, "keeper", source, row["source_player"], row["person_id"], METHODS[row["role"]],
                                  url=row["evidence_url"])

    def _retire(self, former: str, pid: str) -> None:
        """Join two records of one player: the retired id stays as a former id."""
        found = self.db.execute("SELECT wyscout_id FROM v2_people WHERE person_id=?", (former,)).fetchone()
        if found is None:  # a record that no file creates any more
            if not former.startswith(("gk:", "sc:")):
                raise ValueError(f"Ficha retirada desconocida: {former}")
            self.db.execute("INSERT INTO v2_person_external_ids VALUES (?,?,?)", ("open_penalty_former_id", former, pid))
            return
        wyscout, = found
        for table, column in (("v2_executions", "taker_person_id"), ("v2_executions", "keeper_person_id"),
                              ("v2_field_observations", "normalized_value"), ("v2_person_external_ids", "person_id")):
            self.db.execute(f"UPDATE {table} SET {column}=? WHERE {column}=?", (pid, former))
        for (role,) in self.db.execute("SELECT role FROM v2_person_roles WHERE person_id=?", (former,)).fetchall():
            self._grant_role(pid, role)
        self.db.execute("DELETE FROM v2_person_roles WHERE person_id=?", (former,))
        self.db.execute("DELETE FROM v2_people WHERE person_id=?", (former,))
        if wyscout is not None:
            self.db.execute("UPDATE v2_people SET wyscout_id=? WHERE person_id=? AND wyscout_id IS NULL", (wyscout, pid))
        self.db.execute("INSERT INTO v2_person_external_ids VALUES (?,?,?)", ("open_penalty_former_id", former, pid))
