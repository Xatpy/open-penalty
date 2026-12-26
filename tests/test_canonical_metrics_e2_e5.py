"""Acceptance tests for E2 (D01-D08), E3 (M01-M07), E4 (T01, T03, R01, R02), and E5 (P02-P04)."""
import csv
import gzip
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from pipeline.match_keepers import KEEPER_SOURCES
from pipeline.zones import ZONE_SOURCES
from pipeline.audit import diff_snapshots
from pipeline.canonical import build_canonical_v2, drop_canonical_v2, verify_v1_v2_parity, withdraw_source
from pipeline.corrections import create_proposal, transition_proposal
from pipeline.dictionary import ALWAYS, COLUMNS
from pipeline.release import WEB_MODULES
from pipeline.export_static import export_bundle, flag_underrecorded_misses
from pipeline.metrics import (
    compute_metrics,
    export_filtered_csv,
    filter_records,
    head_to_head,
    normalize_search_text,
    transform_attempt_perspective,
    wilson_interval,
)
from pipeline.shootouts import ShootoutExecution, ShootoutTurn, evaluate_shootout
from pipeline.sources import digest

ROOT = Path(__file__).resolve().parents[1]
REAL_DB = ROOT / "data/open-penalty.sqlite"


LALIGA, PREMIER = 2833, 2251  # penalties with a goalkeeper; all of them since 2017/18

class MetricsAndFiltersTests(unittest.TestCase):
    """Acceptance tests M01 through M07 and P03."""

    def test_M01_synthetic_14_records_exact_denominators(self):
        # Exact scenario from PLAN_MAESTRO.md Section 8.2:
        # 12 valid direct (9 goals, 2 saves, 1 off_target; 10 with side: 6L, 3C, 1R; 8 with keeper) + 1 pass + 1 annulled
        rows = []
        # 9 goals (6 left, 3 center)
        for i in range(6):
            rows.append({"outcome": "goal", "canonical_ball_side": "left", "keeper_id": 1 if i < 5 else None, "is_valid": 1})
        for i in range(3):
            rows.append({"outcome": "goal", "canonical_ball_side": "center", "keeper_id": 1 if i < 1 else None, "is_valid": 1})
        # 2 saves (1 right, 1 unknown side), both with keeper
        rows.append({"outcome": "save_confirmed", "canonical_ball_side": "right", "keeper_id": 1, "is_valid": 1})
        rows.append({"outcome": "save_inferred", "canonical_ball_side": None, "keeper_id": 1, "is_valid": 1})
        # 1 off_target (unknown side, no keeper)
        rows.append({"outcome": "off_target", "canonical_ball_side": None, "keeper_id": None, "is_valid": 1})
        # 1 pass + 1 annulled repeat (excluded from direct valid)
        rows.append({"outcome": "pass", "execution_type": "indirect_pass", "is_valid": 0})
        rows.append({"outcome": "goal", "is_valid": 0, "exclusion_reason": "annulled_retake"})

        m = compute_metrics(rows, include_inferred=True)
        self.assertEqual(m["counts"]["physical_records"], 14)
        self.assertEqual(m["counts"]["direct_valid"], 12)
        self.assertEqual(m["counts"]["goals"], 9)
        self.assertEqual(m["counts"]["saves"], 2)
        self.assertEqual(m["rates"]["conversion"]["k"], 9)
        self.assertEqual(m["rates"]["conversion"]["n"], 12)
        self.assertEqual(m["rates"]["save_per_attempt"]["k"], 2)
        self.assertEqual(m["rates"]["save_per_attempt"]["n"], 12)
        self.assertEqual(m["rates"]["save_among_goals_and_saves"]["k"], 2)
        self.assertEqual(m["rates"]["save_among_goals_and_saves"]["n"], 11)
        self.assertEqual(m["distributions"]["ball_side"], {"left": 6, "center": 3, "right": 1})
        self.assertEqual(m["distributions"]["ball_side_pct"]["left"], 60.0)
        self.assertEqual(m["coverage"]["ball_side"], {"known": 10, "eligible": 12})
        self.assertIsNone(m["rates"]["lateral_coincidence"])  # No keeper_direction -> never fabricated

        # Empty filter -> zero division yields None, never NaN
        empty_m = compute_metrics([])
        self.assertEqual(empty_m["counts"]["direct_valid"], 0)
        self.assertIsNone(empty_m["rates"]["conversion"])

    def test_M02_filter_union_intersection_unknowns_and_ordering(self):
        rows = [
            {"event_key": "e3", "competition": "LaLiga", "season": "2018/19", "local_date": "2018-09-01",
             "home": "Real Madrid", "away": "Leganés", "team": "Real Madrid", "period": "2H", "base_minute": 66,
             "added_minute": 0, "outcome": "goal_inferred", "keeper_id": None, "taker": "Sergio Ramos"},
            {"event_key": "e1", "competition": "LaLiga", "season": "2018/19", "local_date": "2018-08-26",
             "home": "Girona", "away": "Real Madrid", "team": "Real Madrid", "period": "1H", "base_minute": 39,
             "added_minute": 0, "outcome": "goal_inferred", "keeper_id": "OP00517", "taker": "Sergio Ramos"},
            {"event_key": "e2", "competition": "LaLiga", "season": "2018/19", "local_date": "2018-08-26",
             "home": "Girona", "away": "Real Madrid", "team": "Real Madrid", "period": "2H", "base_minute": 52,
             "added_minute": 0, "outcome": "goal_inferred", "keeper_id": "OP00517", "taker": "Karim Benzema"},
        ]
        # Ordered chronologically regardless of input order
        res = filter_records(rows, {"season": ["2018/19"]})
        self.assertEqual([r["event_key"] for r in res], ["e1", "e2", "e3"])
        # Explicit unknown keeper query
        unk = filter_records(rows, {"keeper": ["__unknown__"]})
        self.assertEqual([r["event_key"] for r in unk], ["e3"])
        # Accent-insensitive search
        self.assertEqual(normalize_search_text("Leganés — José"), "leganes — jose")

    def test_M03_double_reflection_and_unvalidated_perspective(self):
        sample = {"canonical_ball_side": "left", "keeper_direction": "right", "height": "high", "provider_side": "left"}
        k_view = transform_attempt_perspective(sample, "keeper")
        self.assertEqual(k_view["display_ball_side"], "right")
        self.assertEqual(k_view["display_keeper_direction"], "left")
        # Double flip returns to original
        back = transform_attempt_perspective(
            {"canonical_ball_side": k_view["display_ball_side"], "keeper_direction": k_view["display_keeper_direction"]},
            "keeper",
        )
        self.assertEqual(back["display_ball_side"], "left")
        self.assertEqual(back["display_keeper_direction"], "right")

        # Unvalidated provider_side is NOT promoted to canonical display_ball_side
        unval = transform_attempt_perspective({"provider_side": "left"}, "taker", validated_provider_perspective=False)
        self.assertFalse(unval["perspective_validated"])
        self.assertIsNone(unval["display_ball_side"])

    def test_M04_M06_M07_partial_height_zero_keeper_movement_and_head_to_head(self):
        # M04: 10 known sides (6L, 4R), only 2 with height, 1 woodwork
        rows = [
            {"outcome": "goal", "canonical_ball_side": "left", "height": "low", "target": "goal", "taker_person_id": "T1", "keeper_person_id": "K1"},
            {"outcome": "goal", "canonical_ball_side": "left", "height": "high", "target": "goal", "taker_person_id": "T1", "keeper_person_id": "K1"},
            {"outcome": "woodwork", "canonical_ball_side": "left", "height": "high", "target": "post", "taker_person_id": "T1", "keeper_person_id": "K1"},
        ] + [
            {"outcome": "goal", "canonical_ball_side": "left" if i < 3 else "right", "height": None, "target": "goal", "taker_person_id": "T1", "keeper_person_id": "K1"}
            for i in range(7)
        ]
        m = compute_metrics(rows)
        self.assertEqual(m["distributions"]["ball_side"]["left"], 6)
        self.assertEqual(m["coverage"]["ball_height"], {"known": 3, "eligible": 10})
        # Side-only shots are NEVER distributed into 3x3 cells; woodwork stays out of 3x3 goal cells
        self.assertEqual(sum(m["distributions"]["cells_3x3"].values()), 2)
        # M06: 0/10 keeper movement explicitly reported
        self.assertEqual(m["coverage"]["keeper_direction"], {"known": 0, "eligible": 10})
        self.assertTrue(m["warnings"]["no_keeper_movement_data"])

        # M07: No direct encounters between T1 and K2
        rows_with_k2 = rows + [{"outcome": "goal", "taker_person_id": "T2", "keeper_person_id": "K2"}]
        h2h = head_to_head(rows_with_k2, "T1", "K2")
        self.assertFalse(h2h["has_direct_encounters"])
        self.assertEqual(h2h["direct_encounters_count"], 0)
        self.assertIn("Sin enfrentamientos", h2h["message"])

    def test_P03_csv_export_formula_protection(self):
        rows = [{"name": "=cmd|' /C calc'!A0", "note": "Álvaro, \"test\"", "empty": None}]
        csv_text = export_filtered_csv(rows, ["name", "note", "empty"], spreadsheet_safe=True)
        parsed = list(csv.DictReader(csv_text.splitlines()))
        self.assertEqual(parsed[0]["name"], "'=cmd|' /C calc'!A0")
        self.assertEqual(parsed[0]["note"], 'Álvaro, "test"')
        self.assertEqual(parsed[0]["empty"], "")


class ShootoutAndCorrectionsTests(unittest.TestCase):
    """Acceptance tests T01, T03, R01, R02."""

    def test_T01_unknown_global_order_never_inferred_from_row_order(self):
        turns = [
            ShootoutTurn("A", 1, None, executions=[ShootoutExecution(1, "P1", "K1", "goal")]),
            ShootoutTurn("A", 2, None, executions=[ShootoutExecution(1, "P2", "K1", "missed")]),
            ShootoutTurn("B", 1, None, executions=[ShootoutExecution(1, "Q1", "K2", "goal")]),
            ShootoutTurn("B", 2, None, executions=[ShootoutExecution(1, "Q2", "K2", "goal")]),
        ]
        res = evaluate_shootout("A", "B", turns, order_known=False)
        self.assertFalse(res["order_known"])
        self.assertEqual(res["status"], "order_unknown")
        self.assertEqual(res["scores"], {"A": 1, "B": 2})
        self.assertEqual(res["timeline"], [])

    def test_T03_early_finish_retake_forfeit_and_sudden_death(self):
        # Early finish after 7 turns (A leads 4-1 after 4 kicks, B has only 2 left -> max 3 < 4)
        early_turns = [
            ShootoutTurn("A", 1, 1, executions=[ShootoutExecution(1, "A1", "KB", "goal")]),
            ShootoutTurn("B", 1, 2, executions=[ShootoutExecution(1, "B1", "KA", "goal")]),
            ShootoutTurn("A", 2, 3, executions=[
                ShootoutExecution(1, "A2", "KB", "annulled_retake", is_valid=False),
                ShootoutExecution(2, "A2", "KB", "goal", is_valid=True),
            ]),
            ShootoutTurn("B", 2, 4, administrative_forfeit=True),  # lost turn, 0 physical kicks
            ShootoutTurn("A", 3, 5, executions=[ShootoutExecution(1, "A3", "KB", "goal")]),
            ShootoutTurn("B", 3, 6, executions=[ShootoutExecution(1, "B3", "KA", "saved")]),
            ShootoutTurn("A", 4, 7, executions=[ShootoutExecution(1, "A4", "KB", "goal")]),
        ]
        res = evaluate_shootout("A", "B", early_turns, initial_series=5, order_known=True)
        self.assertEqual(res["winner"], "A")
        self.assertEqual(res["decided_at_turn"], 7)
        self.assertEqual(res["physical_kicks"], 7)  # 6 kicking turns + 1 retake - 1 forfeit = 7 physical
        self.assertEqual(res["valid_kicks"], 6)
        # Adding an 8th kick after mathematical clinch must be rejected
        with self.assertRaises(ValueError):
            evaluate_shootout("A", "B", early_turns + [
                ShootoutTurn("B", 4, 8, executions=[ShootoutExecution(1, "B4", "KA", "missed")])
            ], initial_series=5, order_known=True)

        # Sudden death: after 5-5, A scores kick 6 -> must NOT close until B responds
        sd = []
        t = 1
        for rnd in range(1, 6):
            sd.append(ShootoutTurn("A", rnd, t, executions=[ShootoutExecution(1, f"A{rnd}", "KB", "goal")]))
            t += 1
            sd.append(ShootoutTurn("B", rnd, t, executions=[ShootoutExecution(1, f"B{rnd}", "KA", "goal")]))
            t += 1
        sd.append(ShootoutTurn("A", 6, 11, executions=[ShootoutExecution(1, "A6", "KB", "goal")]))
        in_prog = evaluate_shootout("A", "B", sd, initial_series=5, order_known=True)
        self.assertEqual(in_prog["status"], "in_progress")
        self.assertIsNone(in_prog["winner"])
        sd.append(ShootoutTurn("B", 6, 12, executions=[ShootoutExecution(1, "B6", "KA", "saved")]))
        done = evaluate_shootout("A", "B", sd, initial_series=5, order_known=True)
        self.assertEqual(done["winner"], "A")
        self.assertEqual(done["decided_at_turn"], 12)

    def test_R01_R02_correction_proposal_duplicate_escape_and_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "proposals.json"
            p1 = create_proposal(
                store, "es:2018/19:362:2", "2026.12.16-v1", "keeper",
                None, "<script>alert(1)</script>Bono", "https://example.org/ref", "Crónica <b>oficial</b>",
            )
            self.assertEqual(p1["state"], "recibida")
            self.assertNotIn("<script>", p1["proposed_value"])
            # Duplicate detection
            p2 = create_proposal(
                store, "es:2018/19:362:2", "2026.12.16-v1", "keeper",
                None, "<script>alert(1)</script>Bono", "https://example.org/ref", "Repetida",
            )
            self.assertEqual(p2["state"], "duplicada")
            self.assertEqual(p2["duplicate_of"], p1["proposal_id"])
            # Accept and reopen with immutable history (R02)
            acc = transition_proposal(store, p1["proposal_id"], "aceptada", "Verificado en acta", "rev1")
            reop = transition_proposal(store, p1["proposal_id"], "reabierta", "Nueva evidencia contradice", "rev2")
            self.assertEqual(reop["state"], "reabierta")
            self.assertEqual([h["state"] for h in reop["history"]], ["recibida", "aceptada", "reabierta"])


@unittest.skipUnless(REAL_DB.exists(), "Requiere data/open-penalty.sqlite")
class CanonicalAndPublicExportTests(unittest.TestCase):
    """Integration tests for E2 (D01-D08) and E5 (P02, P04)."""

    def test_E2_canonical_parity_10946_fixtures_withdrawal_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            cand = Path(tmp) / "cand.sqlite"
            with closing(sqlite3.connect(f"{REAL_DB.as_uri()}?mode=ro", uri=True)) as s, closing(sqlite3.connect(cand)) as d:
                s.backup(d)
            with closing(sqlite3.connect(cand)) as db:
                parity = build_canonical_v2(db, ROOT)
                self.assertTrue(parity["parity_ok"])
                self.assertEqual(parity["v1_all_records"], (2820, 2820))
                self.assertEqual(parity["v2_attempts_view"], (12038, 12038))  # 2820 v1 + 713 Premier 2018/19-2024/25 + 7067 leagues.json + 294 commentary + 590 of 11footy + 554 of 2025/26
                self.assertEqual(parity["missing_in_v2"], 0)
                self.assertEqual(parity["v2_fixtures"], 42741)  # 10946 v1 + 2660 Premier 2018/19-2024/25 + 27383 leagues.json + 1752 of 2025/26
                self.assertEqual(parity["v2_additive_schoch_leagues"], 7067)
                self.assertEqual(parity["v2_additive_commentary"], 294)
                self.assertEqual(parity["v2_additive_event_list"], 590)
                self.assertEqual(parity["v2_additive_recent_seasons"], 554)
                self.assertEqual(parity["v2_laliga_with_keeper"], LALIGA)
                self.assertEqual(parity["v2_premier_total"], 2251)  # 80 (2017/18) + 713 (2018/19-2024/25) + 1143 (2002/03-2016/17) + 89 commentary + 133 of 11footy + 93 (2025/26)
                self.assertEqual(parity["v2_premier_with_keeper"], PREMIER)

                # Cross-league unification: Cristiano Ronaldo OP00175 appears in BOTH LaLiga and Premier League
                cr7_comps = {
                    r[0] for r in db.execute("SELECT DISTINCT competition FROM v2_attempts_view WHERE taker_person_id='OP00175'")
                }
                self.assertEqual(cr7_comps, {"LaLiga", "Premier League", "Serie A"})

                # Documented outcome decisions: 97 PL saves + 1 annulled retake + 51 LaLiga 23/24-24/25 classified misses
                pl_saves = db.execute(
                    "SELECT count(*) FROM v2_attempts_view WHERE competition='Premier League' AND season>='2018/19' AND outcome='save_confirmed'"
                ).fetchone()[0]
                self.assertEqual(pl_saves, 108)  # and 11 of 2025/26
                retake = db.execute(
                    "SELECT outcome, is_valid, exclusion_reason FROM v2_attempts_view WHERE event_key='en:2020/21:369:6'"
                ).fetchone()
                self.assertEqual(retake, ("annulled_retake", 0, "annulled_retake"))
                ll_recent_unclass = db.execute(
                    "SELECT count(*) FROM v2_attempts_view WHERE competition='LaLiga' AND season IN ('2023/24','2024/25') AND outcome='not_scored_inferred'"
                ).fetchone()[0]
                self.assertEqual(ll_recent_unclass, 0)

                # D03: Marko Dmitrovic unified under single persistent ID OP00425 as both taker and keeper
                dmitrovic = db.execute(
                    "SELECT primary_role, wyscout_id FROM v2_people WHERE person_id='OP00425'"
                ).fetchone()
                self.assertEqual(dmitrovic, ("both", 140046))
                dm_taker = db.execute("SELECT count(*) FROM v2_attempts_view WHERE taker_person_id='OP00425'").fetchone()[0]
                dm_keeper = db.execute("SELECT count(*) FROM v2_attempts_view WHERE keeper_person_id='OP00425'").fetchone()[0]
                self.assertEqual(dm_taker, 2)
                self.assertGreaterEqual(dm_keeper, 25)

                # D06: review items never duplicate on repeated runs, and distinct events < total issues
                self.assertGreater(parity["v2_review_items"], parity["v2_review_distinct_events"])

                # D05 / M05: Messi indirect pass OP00129 excluded from direct valid shots
                messi_pass = db.execute(
                    "SELECT execution_type, is_valid, outcome FROM v2_attempts_view WHERE event_key='es:2015/16:141:13'"
                ).fetchone()
                self.assertEqual(messi_pass, ("indirect_pass", 0, "pass"))

                # D07: Contra disputed event has NULL taker_person_id
                contra = db.execute(
                    "SELECT taker_person_id, identity_basis FROM v2_attempts_view WHERE event_key='es:2000/01:118:4'"
                ).fetchone()
                self.assertEqual(contra, (None, "disputed"))

                # D04: Withdrawing 2024/25 LaLiga, 2018/19 LaLiga, and 2024/25 Premier sources cleanly degrades keepers
                w24 = withdraw_source(db, "config/history/keepers_2024_25.csv")
                self.assertEqual(w24["keepers_degraded"], 130)
                w18 = withdraw_source(db, "config/history/keepers_2018_19.csv")
                self.assertEqual(w18["keepers_degraded"], 130)
                wpl24 = withdraw_source(db, "config/history/england_keepers_2024_25.csv")
                self.assertEqual(wpl24["keepers_degraded"], 83)
                after = db.execute(
                    "SELECT count(keeper_person_id) FROM v2_attempts_view WHERE competition='LaLiga'"
                ).fetchone()[0]
                self.assertEqual(after, LALIGA - 260)
                after_pl = db.execute(
                    "SELECT count(keeper_person_id) FROM v2_attempts_view WHERE competition='Premier League'"
                ).fetchone()[0]
                self.assertEqual(after_pl, PREMIER - 83)

                # OP-02.12: Full rollback leaves v1 100% unchanged
                drop_canonical_v2(db)
                db.commit()
            self.assertFalse(diff_snapshots(REAL_DB, cand)["has_differences"])

    def test_P02_P04_public_release_never_leaks_restricted_data_and_verifies_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            # Inject a sentinel string into a restricted (Schoch-only 2018/19) record on a temp DB copy
            cand = t / "sentinel.sqlite"
            with closing(sqlite3.connect(f"{REAL_DB.as_uri()}?mode=ro", uri=True)) as s, closing(sqlite3.connect(cand)) as d:
                s.backup(d)
            sentinel = "SENTINEL_RESTRICTED_SCHOCH_998877"
            with closing(sqlite3.connect(cand)) as db:
                build_canonical_v2(db, ROOT)
                db.execute(
                    "UPDATE v2_executions SET taker_raw_name=? WHERE legacy_event_key='es:2018/19:362:2'",
                    (sentinel,),
                )
                db.commit()

            # Current policy (2026-12-18): Schoch rows and documented keepers are publishable,
            # but internal raw names never leave the working model.
            pub_dir = t / "public_out"
            manifest = export_bundle(cand, pub_dir, mode="public-release", root=ROOT)
            self.assertEqual(manifest["records_exported"], 12038)
            self.assertEqual(manifest["records_excluded_by_rights"], 0)
            self.assertGreaterEqual(len(manifest.get("historical_aggregates", [])), 16)
            for p in pub_dir.rglob("*"):
                if p.is_file():
                    self.assertNotIn(sentinel, p.read_text(encoding="utf-8", errors="replace"), f"Fuga en {p}")

            # Revert Schoch to "pending": every dependent row disappears, aggregates stay.
            reg = json.loads((ROOT / "config/rights/sources_rights.json").read_text(encoding="utf-8"))
            for src in reg["sources"]:
                if src["id"] == "schoch_football_data_6ba5e7e":
                    src["operaciones"].update(mostrar_filas="pendiente", reexportar="pendiente")
            restricted = t / "restricted.json"
            restricted.write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")
            pub_dir = t / "public_restricted"
            manifest = export_bundle(cand, pub_dir, mode="public-release", root=ROOT, registry_path=restricted)
            self.assertEqual(manifest["records_exported"], 1095)  # 541 of Wyscout and the 554 of 2025/26, which come from 11footy
            self.assertEqual(manifest["records_excluded_by_rights"], 10943)
            # Without the Schoch base the rows keep the Wyscout short name, not the name of the record.
            names = {p["person_id"]: p["name"] for p in json.loads((pub_dir / "people_index.json").read_text(encoding="utf-8"))}
            self.assertEqual(names["wy:player:21384"], "C. Immobile")
            self.assertGreaterEqual(len(manifest.get("historical_aggregates", [])), 16)

            # P02: Sentinel must NOT appear in ANY file inside public_out
            for p in pub_dir.rglob("*"):
                if p.is_file():
                    content = p.read_text(encoding="utf-8", errors="replace")
                    self.assertNotIn(sentinel, content, f"Fuga de dato restringido en {p}")
                    self.assertNotIn("es:2018/19:362:2", content, f"Fila restringida en {p}")

            # P04: Every SHA-256 in manifest.json matches actual files on disk
            for rel, meta in manifest["files"].items():
                self.assertEqual(digest(pub_dir / rel), meta["sha256"])
            for ed_meta in manifest["editions"].values():
                self.assertEqual(digest(pub_dir / ed_meta["path"]), ed_meta["sha256"])

    def test_web_first_screen_budget_under_500kb_gzipped(self):
        web_dir = ROOT / "web"
        demo_dir = web_dir / "data/demo"
        if not demo_dir.exists():
            self.skipTest("Ejecuta python3 -m pipeline.export_static --mode demo-local")
        first_screen_files = [
            web_dir / "index.html",
            web_dir / "styles.css",
            web_dir / "fonts/archivo-latin.woff2",
            *(web_dir / name for name in WEB_MODULES),
            demo_dir / "manifest.json",
            demo_dir / "people_index.json",
            demo_dir / "coverage.json",
        ]
        self.assertEqual({p.name for p in web_dir.glob("*.js")}, set(WEB_MODULES))  # every module gets published
        gz_bytes = sum(len(gzip.compress(p.read_bytes())) for p in first_screen_files)
        self.assertLess(gz_bytes, 500 * 1024, f"Primera pantalla supera 500 KB gzip: {gz_bytes} bytes")


@unittest.skipUnless(REAL_DB.exists(), "Requiere data/open-penalty.sqlite")
class SchochLeaguesTests(unittest.TestCase):
    """L01-L05: Premier League 2002-2017, Bundesliga, Serie A and Ligue 1 from config/history/leagues.json."""

    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        with closing(sqlite3.connect(f"{REAL_DB.as_uri()}?mode=ro", uri=True)) as src:
            src.backup(cls.db)
        build_canonical_v2(cls.db, ROOT)
        cls.cfg = json.loads((ROOT / "config/history/leagues.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def rows(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def test_L01_counts_per_league_and_known_season_totals(self):
        counts = dict(self.rows(
            "SELECT competition, count(*) FROM v2_attempts_view WHERE event_key NOT GLOB '*:c[0-9]*' AND (substr(event_key,1,3) IN ('de:','it:','fr:') "
            "OR (event_key LIKE 'en:%' AND season < '2018/19')) GROUP BY 1"))
        self.assertEqual(counts, {"Premier League": 1143, "Bundesliga": 1554, "Serie A": 2413, "Ligue 1": 1957})
        # Serie A 2019/20 holds the record of 187 penalties in a 20-team season.
        self.assertEqual(self.rows("SELECT count(*) FROM v2_attempts_view WHERE competition='Serie A' AND season='2019/20'"),
                         [(187,)])
        for lg in self.cfg["leagues"]:
            for spec in lg["seasons"]:
                season = f"{spec['year']}/{(spec['year'] + 1) % 100:02d}"
                with self.subTest(league=lg["key"], season=season):
                    n = self.rows("SELECT count(*) FROM v2_attempts_view WHERE event_key NOT GLOB '*:c[0-9]*' AND event_key LIKE ?", f"{lg['key']}:{season}:%")
                    self.assertEqual(n, [(spec["events"],)])

    def test_L02_only_round_robin_fixtures(self):
        fixtures = dict(self.rows("""
            SELECT c.name || ' ' || ed.season, count(*) FROM v2_fixtures f
            JOIN v2_editions ed USING(edition_id) JOIN v2_competitions c USING(competition_id)
            WHERE c.name IN ('Bundesliga','Ligue 1','Serie A') OR (c.name='Premier League' AND ed.season < '2017/18')
            GROUP BY 1"""))
        self.assertEqual(fixtures["Ligue 1 2019/20"], 279)  # suspended season
        self.assertEqual(fixtures["Bundesliga 2023/24"], 306)
        self.assertEqual(fixtures["Ligue 1 2023/24"], 306)
        self.assertEqual(fixtures["Serie A 2022/23"], 380)
        dates = lambda comp, season, home, away: [r[0] for r in self.rows("""
            SELECT f.local_date FROM v2_fixtures f JOIN v2_editions ed USING(edition_id)
            JOIN v2_competitions c USING(competition_id)
            JOIN v2_teams h ON h.team_id=f.home_team_id JOIN v2_teams a ON a.team_id=f.away_team_id
            WHERE c.name=? AND ed.season=? AND h.canonical_name=? AND a.canonical_name=?""", comp, season, home, away)]
        # The relegation play-off (June 2023) is excluded; the league game (March 2023) is kept.
        self.assertEqual(dates("Serie A", "2022/23", "Spezia Calcio", "Hellas Verona"), ["2023-03-05"])
        # The 2024 Bundesliga relegation play-off ended in a shoot-out: none of its kicks may leak in.
        self.assertEqual(dates("Bundesliga", "2023/24", "Fortuna Düsseldorf", "VfL Bochum"), [])

    def test_L03_excluded_seasons_have_no_rows(self):
        for comp, season in (("Premier League", "2001/02"), ("Bundesliga", "2002/03"),
                             ("Serie A", "2002/03"), ("Ligue 1", "2003/04")):
            with self.subTest(comp=comp, season=season):
                self.assertEqual(self.rows("SELECT count(*) FROM v2_attempts_view WHERE competition=? AND season=?",
                                           comp, season), [(0,)])

    def test_L04_no_invented_keeper_and_traceable_identity(self):
        scope = """(substr(event_key,1,3) IN ('de:','it:','fr:') OR (event_key LIKE 'en:%' AND season < '2018/19'))"""
        bad = self.rows(f"""
            SELECT event_key FROM v2_attempts_view WHERE {scope}
              AND ((keeper_person_id IS NULL) != (keeper_method = 'unknown') OR (keeper_person_id IS NULL) != (keeper_role = 'unknown')
                   OR keeper_method NOT IN ('unknown','lineup+schoch_subs','lineup_sub+schoch_subs','documented_report','emergency+documented') OR length(trim(taker)) = 0
                   OR identity_basis NOT IN ('goals_csv_fullname','goals_csv_club_season','schoch_fullname','schoch_name_league',
                                             'schoch_name_only','ambiguous_name','commentary_club_season','commentary_full_name',
                                             'commentary_confirmed','commentary_new_record','11footy_same_id','11footy_club_season',
                                             '11footy_full_name','11footy_confirmed','11footy_new_record')
                       AND event_key NOT IN ('de:2009/10:178:7','it:2007/08:0:9','it:2010/11:314:3','it:2011/12:112:6')
                   OR (identity_basis = 'ambiguous_name') != (taker_person_id IS NULL))""")
        self.assertEqual(bad, [])
        self.assertEqual(self.rows("SELECT event_key, taker_person_id FROM v2_attempts_view WHERE identity_basis='correction' AND event_key NOT LIKE 'es:%' ORDER BY 1"),
                         [("de:2009/10:178:7", "sc:ivica-banovic"), ("it:2007/08:0:9", "OP00177"), ("it:2010/11:314:3", "OP00093"), ("it:2011/12:112:6", "sc:claudio-terzi")])
        # Homonyms that cannot be told apart keep the source name only.
        self.assertEqual(self.rows(f"SELECT count(*) FROM v2_attempts_view WHERE {scope} AND taker_person_id IS NULL"), [(1,)])
        # A row whose full name comes from the goals CSV cites that CSV.
        missing = self.rows(f"""
            SELECT e.legacy_event_key FROM v2_executions e
            WHERE e.taker_identity_basis IN ('goals_csv_fullname','goals_csv_club_season')
              AND NOT EXISTS (SELECT 1 FROM v2_field_observations o WHERE o.execution_id = e.execution_id
                              AND o.field_name = 'taker' AND o.method = e.taker_identity_basis)""")
        self.assertEqual(missing, [])
        # Same club, same canonical team as the 2017/18 Wyscout pilot.
        self.assertEqual(self.rows("SELECT count(*) FROM v2_teams WHERE canonical_name='Bayern München'"), [(1,)])

    def test_L08_homonyms_split_and_existing_people_reused(self):
        def people(comp, raw):
            return {r[0] for r in self.rows(
                "SELECT DISTINCT taker_person_id FROM v2_attempts_view WHERE competition=? AND raw_name=?", comp, raw)}
        # "Johnson A." is Andy and Adam Johnson; "Niang M." is M'Baye and Mamadou Niang.
        self.assertTrue({"sc:andy-johnson", "sc:adam-johnson"} <= people("Premier League", "Johnson A."))
        self.assertEqual(len(people("Ligue 1", "Niang M.") - {None}), 2)
        # Thomas Henry (Verona 2023/24) is not Thierry Henry (Arsenal), despite the same short name.
        self.assertEqual(people("Serie A", "Henry T."), {"sc:it:henry-t"})
        self.assertEqual(people("Premier League", "Henry T."), {"sc:thierry-henry"})
        # Same surname and initial, another first name: James is not Jay Rodriguez, Tobias is not Timo Werner.
        self.assertEqual(people("Ligue 1", "Rodriguez J."), {"sc:james-rodriguez"})
        self.assertEqual(self.rows("SELECT taker_person_id FROM v2_attempts_view WHERE event_key='de:2014/15:95:3'"),
                         [("sc:tobias-werner",)])
        # Cristiano Ronaldo keeps one record across LaLiga, Premier League and Serie A.
        comps = {r[0] for r in self.rows("SELECT DISTINCT competition FROM v2_attempts_view WHERE taker_person_id='OP00175'")}
        self.assertEqual(comps, {"LaLiga", "Premier League", "Serie A"})
        # Wyscout 2017/18 records continue into the other seasons of the same league.
        self.assertGreater(self.rows(
            "SELECT count(*) FROM v2_attempts_view WHERE taker_person_id='wy:player:21384' AND season != '2017/18'")[0][0], 40)

    def test_L09_league_takers_csv_is_reproducible(self):
        import subprocess, sys
        out = subprocess.run([sys.executable, str(ROOT / "scripts/build_league_people.py"), "--check"],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_L10_laliga_and_wyscout_records_merged(self):
        import csv as _csv
        with (ROOT / "config/history/person_merges.csv").open(encoding="utf-8", newline="") as f:
            merges = list(_csv.DictReader(f))
        self.assertEqual(len(merges), 16)
        for m in merges:
            # The retired Wyscout record is gone everywhere; the OP record carries its Wyscout id.
            self.assertEqual(self.rows("SELECT count(*) FROM v2_people WHERE person_id=?", m["former_id"])[0][0], 0)
            self.assertEqual(self.rows(
                "SELECT count(*) FROM v2_executions WHERE taker_person_id=? OR keeper_person_id=?",
                m["former_id"], m["former_id"])[0][0], 0)
            self.assertEqual(self.rows("SELECT wyscout_id FROM v2_people WHERE person_id=?", m["person_id"])[0][0],
                             int(m["wyscout_id"]))
            self.assertEqual(self.rows(
                "SELECT person_id FROM v2_person_external_ids WHERE source_system='open_penalty_former_id' AND external_id=?",
                m["former_id"])[0][0], m["person_id"])
        comps = {c for (c,) in self.rows(
            "SELECT DISTINCT competition FROM v2_attempts_view WHERE taker_person_id='OP00461'")}
        self.assertEqual(comps, {"LaLiga", "Bundesliga"})  # Lewandowski
        comps = {c for (c,) in self.rows(
            "SELECT DISTINCT competition FROM v2_attempts_view WHERE taker_person_id='OP00455'")}
        self.assertEqual(comps, {"LaLiga", "Serie A", "Ligue 1"})  # Cavani
        # Agüero: one record for Atlético and every Manchester City season, 2017/18 included.
        self.assertIn("2017/18", {s for (s,) in self.rows(
            "SELECT DISTINCT season FROM v2_attempts_view WHERE taker_person_id='OP00205'")})
        # Look-alike names stay apart (Jesé / Jay Rodriguez, Moi / Maxi / Mario Gómez).
        self.assertEqual(self.rows("SELECT count(*) FROM v2_people WHERE person_id IN ('wy:player:8958','wy:player:14731')")[0][0], 2)

    def test_L12_league_records_of_one_player_are_joined(self):
        import csv as _csv
        with (ROOT / "config/history/league_person_merges.csv").open(encoding="utf-8", newline="") as f:
            merges = list(_csv.DictReader(f))
        people = {p for (p,) in self.rows("SELECT person_id FROM v2_people")}
        former = dict(self.rows("SELECT external_id, person_id FROM v2_person_external_ids "
                                "WHERE source_system='open_penalty_former_id'"))
        for m in merges:
            with self.subTest(former=m["former_id"]):
                self.assertTrue(m["former_id"].startswith("sc:"))  # ids older than the league history never retire
                self.assertNotIn(m["former_id"], people)
                self.assertEqual(former[m["former_id"]], m["person_id"])
                self.assertIn(m["person_id"], people)
                self.assertTrue(m["evidence"])
        seasons = lambda pid: {s for (s,) in self.rows(
            "SELECT DISTINCT competition || ' ' || season FROM v2_attempts_view WHERE taker_person_id=?", pid)}
        self.assertTrue({"Bundesliga 2014/15", "Serie A 2019/20"} <= seasons("wy:player:21384"))  # Immobile
        self.assertTrue({"LaLiga 2009/10", "Serie A 2006/07"} <= seasons("OP00177"))  # Kaká
        self.assertEqual(seasons("OP00216"), {"Ligue 1 2009/10", "LaLiga 2011/12"})  # Tino (Alberto) Costa
        # Same name, different players: two Nenê, two Ederson, two João Pedro, two Palmer.
        for pid in ("OP00086", "sc:it:nene", "sc:fr:ederson", "wy:player:71654", "wy:player:116171",
                    "en:bdf:27706", "en:bdf:24952", "en:bdf:84151"):
            self.assertIn(pid, people)

    def test_L13_sources_are_cited_with_what_they_say(self):
        # A documented outcome never appears as if the match file had said it.
        self.assertEqual(self.rows("""SELECT count(*) FROM v2_field_observations
            WHERE method='documented_outcome' AND source_id != 'config/history/outcome_decisions.csv'"""), [(0,)])
        # Two 2011/12 penalties logged as scored that the final score rules out; the commentary tells how they ended.
        for key, told in (("fr:2011/12:319:9", "woodwork"), ("fr:2011/12:287:14", "save_confirmed")):
            with self.subTest(key=key):
                self.assertEqual(self.rows("SELECT outcome, outcome_method FROM v2_attempts_view WHERE event_key=?", key),
                                 [(told, "match_commentary")])
                self.assertEqual(self.rows("""SELECT o.normalized_value, o.method FROM v2_field_observations o
                    JOIN v2_executions e USING(execution_id)
                    WHERE e.legacy_event_key=? AND o.field_name='outcome' AND o.method != 'match_commentary' ORDER BY o.observation_id""", key),
                    [("goal_inferred", "score_event"), ("not_scored_inferred", "score_balance")])
        self.assertEqual(self.rows("SELECT count(*) FROM v2_review_items WHERE reason='source_contradiction'"), [(2,)])

    def test_L11_person_merges_csv_is_reproducible(self):
        import subprocess, sys
        out = subprocess.run([sys.executable, str(ROOT / "scripts/build_person_merges.py"), "--check"],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_L05_outcomes_trace_to_schoch(self):
        schoch = {s["schoch"] for lg in self.cfg["leagues"] for s in lg["seasons"]}
        goals = {lg["goals"]["schoch"] for lg in self.cfg["leagues"]}
        per_exec = {}
        for exec_id, field, source in self.rows("""
            SELECT o.execution_id, o.field_name, o.source_id FROM v2_field_observations o
            JOIN v2_executions e USING(execution_id)
            WHERE e.legacy_event_key NOT GLOB '*:c[0-9]*' AND (substr(e.legacy_event_key,1,3) IN ('de:','it:','fr:') OR e.legacy_event_key LIKE 'en:200%'
               OR e.legacy_event_key LIKE 'en:2010/%' OR e.legacy_event_key LIKE 'en:2011/%'
               OR e.legacy_event_key LIKE 'en:2012/%' OR e.legacy_event_key LIKE 'en:2013/%'
               OR e.legacy_event_key LIKE 'en:2014/%' OR e.legacy_event_key LIKE 'en:2015/%'
               OR e.legacy_event_key LIKE 'en:2016/%')"""):
            per_exec.setdefault(exec_id, []).append((field, source))
        self.assertEqual(len(per_exec), 7067)
        for obs in per_exec.values():
            self.assertTrue(any(f == "outcome" and s in schoch for f, s in obs))
            self.assertTrue(any(f == "taker" and s in schoch for f, s in obs))
            self.assertTrue(all(s in {"ball_zone": ZONE_SOURCES.keys(), "keeper_direction": ZONE_SOURCES.keys(), "keeper": set(KEEPER_SOURCES),
                                      "taker": schoch | goals | {"config/history/outcome_decisions.csv"}, "outcome": ZONE_SOURCES.keys() | schoch | goals | {"config/history/outcome_decisions.csv"}}.get(f, schoch | goals)
                                for f, s in obs))
        methods = dict(self.rows("""
            SELECT outcome_method, count(*) FROM v2_attempts_view
            WHERE event_key NOT GLOB '*:c[0-9]*' AND (substr(event_key,1,3) IN ('de:','it:','fr:') OR (event_key LIKE 'en:%' AND season < '2018/19'))
            GROUP BY 1"""))
        self.assertEqual(sum(methods.values()), 7067)
        self.assertEqual(methods.get("unknown", 0), 0)


class UnderrecordedMissesTests(unittest.TestCase):
    """L06: seasons whose source barely logs missed penalties are flagged, never silently compared."""

    def test_L06_flag_rule_synthetic(self):
        conv = {"A": [100.0, 82.0, 95.0, 79.0, 81.0, 88.0], "B": [76.0, 78.0], "C": [97.0, None]}
        aggs = [dict(competition=c, season=f"20{10 + i:02d}/{11 + i:02d}", conversion_pct=v)
                for c, vals in conv.items() for i, v in enumerate(vals)]
        flags = flag_underrecorded_misses(aggs)
        self.assertEqual([flags[("A", a["season"])] for a in aggs if a["competition"] == "A"],
                         [True, True, True, False, False, False])
        self.assertFalse(any(flags[("B", a["season"])] for a in aggs if a["competition"] == "B"))
        self.assertEqual([flags[("C", a["season"])] for a in aggs if a["competition"] == "C"], [True, False])

    @unittest.skipUnless(REAL_DB.exists(), "Requiere data/open-penalty.sqlite")
    def test_L07_published_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "public"
            m = export_bundle(REAL_DB, out, mode="public-release", root=ROOT)
            cov = json.loads((out / "coverage.json").read_text(encoding="utf-8"))
            people = {p["person_id"]: p["name"] for p in json.loads((out / "people_index.json").read_text(encoding="utf-8"))}
            rows = [r for e in m["editions"].values() for r in json.loads((out / e["path"]).read_text(encoding="utf-8"))]
        # Every column and value is described in the dictionary.
        for name, _, _, nulls, values in COLUMNS:
            seen = {None if r[name] in (None, "") else str(r[name]) for r in rows}
            with self.subTest(column=name):
                self.assertFalse(nulls == ALWAYS and None in seen)
                self.assertFalse(values and seen - {None} - values.keys())
        flags = {(a["competition"], a["season"]): a["misses_underrecorded"] for a in m["historical_aggregates"]}
        self.assertTrue(all(r["misses_underrecorded"] == flags[r["competition"], r["season"]] for r in rows))
        # One name per person and per club, in every row and in the index.
        for role in ("taker", "keeper"):
            wrong = {(r[f"{role}_person_id"], r[role]) for r in rows
                     if r[f"{role}_person_id"] and r[role] != people[r[f"{role}_person_id"]]}
            self.assertEqual(wrong, set(), role)
        clubs = {t for r in rows if r["competition"] == "LaLiga" for t in (r["home"], r["away"], r["team"], r["defending_team"])}
        spain = set(json.loads((ROOT / "config/history/spain.json").read_text(encoding="utf-8"))["teams"].values())
        self.assertEqual(clubs - spain, set())
        self.assertTrue(all({r["team"], r["defending_team"]} == {r["home"], r["away"]} for r in rows))
        flagged = {}
        for a in m["historical_aggregates"]:
            if a["misses_underrecorded"]:
                flagged.setdefault(a["competition"], []).append(a["season"])
        self.assertEqual({c: (min(v), max(v), len(v)) for c, v in flagged.items()}, {
            "LaLiga": ("2000/01", "2005/06", 6), "Premier League": ("2002/03", "2002/03", 1),
            "Bundesliga": ("2003/04", "2005/06", 3), "Serie A": ("2003/04", "2005/06", 3),
            "Ligue 1": ("2004/05", "2005/06", 2)})
        reliable = [a for a in m["historical_aggregates"] if not a["misses_underrecorded"]]
        self.assertTrue(all(a["conversion_pct"] <= 90.0 for a in reliable))
        self.assertEqual(sum(c["misses_underrecorded"] for c in cov), 15)


if __name__ == "__main__":
    unittest.main()
