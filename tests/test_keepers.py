"""Acceptance tests for E1 (Goalkeepers): K01 through K10."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from pipeline.keeper_pilot import (
    evaluate_keeper_batch,
    export_e1_artifacts,
    resolve_schoch_match_penalties,
    select_stratified_sample,
)
from pipeline.keepers import (
    DefensiveEvent,
    DisciplineEvent,
    MatchClock,
    Participation,
    SubstitutionEvent,
    blind_reprocess_wyscout_edition,
    compare_clocks,
    resolve_keeper,
)
from pipeline.rights import evaluate_publication

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
REAL_DB = ROOT / "data/open-penalty.sqlite"


class KeeperEngineUnitTests(unittest.TestCase):
    """Offline unit tests for K01, K02, K03, K04, K06, K09 (synthetic), and K10."""

    def test_K01_source_capability_and_rights_separation(self):
        # Source with only season/match aggregate minutes cannot determine instant without lineup/subs
        parts = [Participation("GK_A", "GK", starter=True)]
        res_no_subs = resolve_keeper(
            parts, [], [], MatchClock.from_label("70'"), substitutions_complete=False
        )
        self.assertIsNone(res_no_subs.keeper_id)
        self.assertEqual(res_no_subs.status, "insufficient_source")

        # Source with starter + complete substitutions produces candidate resolution
        res_with_subs = resolve_keeper(
            parts, [], [], MatchClock.from_label("70'"), substitutions_complete=True
        )
        self.assertEqual(res_with_subs.keeper_id, "GK_A")
        self.assertEqual(res_with_subs.status, "inferred_intervals")

        # Schoch rows are publishable by the promoter decision of 2026-12-18; commercial use is not
        eval_res = evaluate_publication(["spanien_la-liga-2018-2019.json"])
        self.assertTrue(eval_res["publishable"])
        commercial = evaluate_publication(["spanien_la-liga-2018-2019.json"], required_ops=("uso_comercial",))
        self.assertFalse(commercial["publishable"])

    def test_K02_structured_clock_ordering_and_raw_preservation(self):
        c_45_3 = MatchClock.from_label("45+3'", period="1H")
        c_ht = MatchClock.from_label("HT")
        c_46 = MatchClock.from_label("46'", period="2H")
        c_51 = MatchClock.from_label("51'", period="2H")
        c_90_4 = MatchClock.from_label("90+4'", period="2H")
        c_et1 = MatchClock.from_label("91'", period="ET1")
        c_et_ht = MatchClock.from_label("ET_HT")
        c_et2 = MatchClock.from_label("106'", period="ET2")
        c_pen = MatchClock("P", 120, 0, None, None, "period_only", "P")

        ordered = [c_45_3, c_ht, c_46, c_51, c_90_4, c_et1, c_et_ht, c_et2, c_pen]
        shuffled = [c_pen, c_46, c_et1, c_45_3, c_et_ht, c_90_4, c_ht, c_et2, c_51]
        self.assertEqual(sorted(shuffled, key=lambda c: c.sort_key()), ordered)

        # Raw label preserved; 45+3 is strictly before HT and 46 (never converted to 48 of 2H)
        self.assertEqual(c_45_3.raw_label, "45+3'")
        self.assertEqual(c_45_3.period, "1H")
        self.assertEqual(compare_clocks(c_45_3, c_ht), "before")
        self.assertEqual(compare_clocks(c_45_3, c_46), "before")
        self.assertEqual(compare_clocks(c_90_4, c_et1), "before")

        # Real historical bug guard: Osasuna-Alaves 2019-11-03 had 45+6' vs 51'
        c_45_6 = MatchClock.from_label("45+6'")
        self.assertEqual(c_45_6.period, "1H")
        self.assertEqual(compare_clocks(c_45_6, c_51), "before")

    def test_K03_substitution_and_red_card_on_pitch_vs_bench(self):
        parts = [
            Participation("A", "GK", starter=True),
            Participation("B", "GK", starter=False),
            Participation("SUB_BENCH", "FW", starter=False),
        ]
        subs = [SubstitutionEvent("A", "B", MatchClock.from_label("63'", period="2H"))]
        bench_red = [DisciplineEvent("SUB_BENCH", "red", MatchClock.from_label("40'", period="1H"), on_pitch=False)]

        # Shot at 50' -> A active; bench red does not remove A
        r50 = resolve_keeper(parts, subs, bench_red, MatchClock.from_label("50'", period="2H"))
        self.assertEqual(r50.keeper_id, "A")
        self.assertEqual(r50.status, "inferred_intervals")

        # Shot at 71' -> B active after 63' sub
        r71 = resolve_keeper(parts, subs, bench_red, MatchClock.from_label("71'", period="2H"))
        self.assertEqual(r71.keeper_id, "B")

        # Red card to bench GK before entering does not remove active GK A
        bench_gk_red = [DisciplineEvent("B", "red", MatchClock.from_label("30'", period="1H"), on_pitch=False)]
        r40 = resolve_keeper(parts, [], bench_gk_red, MatchClock.from_label("40'", period="1H"))
        self.assertEqual(r40.keeper_id, "A")

        # Red card to active GK A before shot withdraws A -> no active nominal GK
        active_red = [DisciplineEvent("A", "red", MatchClock.from_label("48'", period="2H"), on_pitch=True)]
        r50_red = resolve_keeper(parts, [], active_red, MatchClock.from_label("50'", period="2H"))
        self.assertIsNone(r50_red.keeper_id)
        self.assertIn("no_active_nominal_gk_needs_review", r50_red.anomalies)

    def test_K04_same_minute_substitution_ambiguity_and_disambiguation(self):
        parts = [
            Participation("A", "GK", starter=True),
            Participation("B", "GK", starter=False),
            Participation("OUT1", "MF", starter=True),
            Participation("OUT2", "MF", starter=False),
        ]
        # 1. GK sub A->B at 63' without seconds, penalty at 63' without seconds -> ambiguous [A, B]
        gk_sub = [SubstitutionEvent("A", "B", MatchClock.from_label("63'", period="2H"))]
        r_amb = resolve_keeper(parts, gk_sub, [], MatchClock.from_label("63'", period="2H"))
        self.assertIsNone(r_amb.keeper_id)
        self.assertEqual(r_amb.status, "ambiguous")
        self.assertEqual(r_amb.candidates, ["A", "B"])

        # 2. Add timing evidence that sub occurred AFTER the penalty -> resolves cleanly to A
        gk_sub_after = [SubstitutionEvent("A", "B", MatchClock("2H", 63, 0, second=1075.0, precision="second", raw_label="63'"))]
        shot_before = MatchClock("2H", 63, 0, second=1040.0, precision="second", raw_label="63'")
        r_resolved = resolve_keeper(parts, gk_sub_after, [], shot_before)
        self.assertEqual(r_resolved.keeper_id, "A")
        self.assertEqual(r_resolved.status, "inferred_intervals")

        # 3. Unrelated outfield sub in minute 63 does NOT create fictitious ambiguity for GK A
        outfield_sub = [SubstitutionEvent("OUT1", "OUT2", MatchClock.from_label("63'", period="2H"))]
        r_outfield = resolve_keeper(parts, outfield_sub, [], MatchClock.from_label("63'", period="2H"))
        self.assertEqual(r_outfield.keeper_id, "A")
        self.assertEqual(r_outfield.status, "inferred_intervals")

    def test_K06_defensive_event_validation_and_goal_not_converted_to_save(self):
        from pipeline.reconcile import outcome
        # Goal with defensive event remains goal (never converted to save)
        self.assertEqual(outcome(True, 1201, 99999), "goal")

        parts = [Participation(10, "GK", starter=True)]
        shot_clk = MatchClock.from_wyscout_event("2H", 500.0)

        # Compatible defensive event (+2.0s)
        ev_ok = DefensiveEvent(901, 100, 2, 10, "2H", 502.0, event_type=9)
        r_ok = resolve_keeper(parts, [], [], shot_clk, shot_match_id=100, shot_team_id=1, following=ev_ok)
        self.assertEqual(r_ok.keeper_id, 10)
        self.assertEqual(r_ok.status, "corroborated_event")
        self.assertEqual(r_ok.defensive_event_id, 901)
        self.assertAlmostEqual(r_ok.defensive_delta_sec, 2.0)

        # Incompatible events (same team, wrong period, wrong match, >5s delta) -> rejected, falls back to lineup
        for bad_ev in (
            DefensiveEvent(902, 100, 1, 10, "2H", 501.0, event_type=9),   # same team
            DefensiveEvent(903, 100, 2, 10, "1H", 501.0, event_type=9),   # wrong period
            DefensiveEvent(904, 999, 2, 10, "2H", 501.0, event_type=9),   # wrong match
            DefensiveEvent(905, 100, 2, 10, "2H", 505.5, event_type=9),   # > 5s delta
        ):
            r = resolve_keeper(parts, [], [], shot_clk, shot_match_id=100, shot_team_id=1, following=bad_ev)
            self.assertEqual(r.status, "inferred_intervals")
            self.assertIsNone(r.defensive_event_id)

        # Conflicting defensive event player opens explicit conflict
        ev_conflict = DefensiveEvent(906, 100, 2, 99, "2H", 501.5, event_type=9)
        r_conf = resolve_keeper(parts, [], [], shot_clk, shot_match_id=100, shot_team_id=1, following=ev_conflict)
        self.assertEqual(r_conf.status, "conflict")
        self.assertIsNone(r_conf.keeper_id)
        self.assertEqual(r_conf.candidates, [10, 99])

    def test_K10_evaluation_separates_coverage_accuracy_and_not_evaluable(self):
        batch = [
            {"predicted_keeper": "K1", "status": "corroborated_event", "reference_keeper": "K1", "source": "s1"},
            {"predicted_keeper": "K2", "status": "inferred_intervals", "reference_keeper": "K2", "source": "s1"},
            {"predicted_keeper": "K3", "status": "inferred_intervals", "reference_keeper": "K4", "error_type": "substitution", "source": "s2"},
            {"predicted_keeper": "K5", "status": "inferred_intervals", "reference_keeper": None, "source": "s2"},  # not evaluable
            {"predicted_keeper": None, "status": "ambiguous", "reference_keeper": "K6", "source": "s1"},           # abstention
        ]
        ev = evaluate_keeper_batch(batch)
        self.assertEqual(ev["total_eligible"], 5)
        self.assertEqual(ev["assigned"], 4)
        self.assertEqual(ev["abstained"], 1)
        self.assertEqual(ev["coverage_pct"], 80.0)
        self.assertEqual(ev["evaluable_total"], 4)
        self.assertEqual(ev["not_evaluable_total"], 1)
        self.assertEqual(ev["evaluable_assigned"], 3)
        self.assertEqual(ev["correct"], 2)
        self.assertEqual(ev["incorrect"], 1)
        # Not-evaluable record is NOT counted as a hit: 2/3 = 66.67%
        self.assertAlmostEqual(ev["accuracy_on_evaluable_assigned_pct"], 66.67)
        self.assertEqual(ev["errors_by_type"], {"substitution": 1})
        self.assertEqual(ev["errors_by_source"], {"s2": 1})


@unittest.skipUnless((RAW / "e.zip").exists() and REAL_DB.exists(), "Requiere caché local y SQLite base")
class KeeperRealDataIntegrationTests(unittest.TestCase):
    """Real data acceptance tests for K05, K07, K08, and K09."""

    def test_K05_amadou_emergency_keeper_strasbourg_lille(self):
        fr_no = blind_reprocess_wyscout_edition(RAW, "France")
        r_no = next(r for r in fr_no if r["attempt_id"] == 178487325)
        self.assertIsNone(r_no["keeper_id"])
        self.assertEqual(r_no["status"], "ambiguous")
        self.assertEqual(r_no["candidates"], [28232])
        self.assertIn("no_active_nominal_gk_needs_review", r_no["anomalies"])

        fr_yes = blind_reprocess_wyscout_edition(RAW, "France", emergency_decisions={178487325: 28232})
        r_yes = next(r for r in fr_yes if r["attempt_id"] == 178487325)
        self.assertEqual(r_yes["keeper_id"], 28232)
        self.assertEqual(r_yes["effective_role"], "emergency_gk")
        self.assertEqual(r_yes["method"], "emergency+event")

    def test_K07_blind_reprocess_spain_2017_18_113_shots(self):
        spain = blind_reprocess_wyscout_edition(RAW, "Spain")
        self.assertEqual(len(spain), 113)
        methods = {}
        for r in spain:
            methods[r["method"]] = methods.get(r["method"], 0) + 1
        self.assertEqual(methods, {"lineup+event": 106, "lineup": 7})

        with closing(sqlite3.connect(f"{REAL_DB.as_uri()}?mode=ro", uri=True)) as db:
            ref = {r[0]: (r[1], r[2]) for r in db.execute(
                "SELECT id, keeper_id, keeper_method FROM penalties WHERE competition='LaLiga'"
            )}
        for r in spain:
            self.assertEqual((r["keeper_id"], r["method"]), ref[r["attempt_id"]])

        # Explicitly verify Pacheco (3299) after 63' sub in wy:247586643 and wy:247586769
        for eid in (247586643, 247586769):
            row = next(r for r in spain if r["attempt_id"] == eid)
            self.assertEqual(row["keeper_id"], 3299)
            self.assertEqual(row["method"], "lineup+event")

    def test_K08_deterministic_20_match_sample_2018_19_and_2024_25_counts(self):
        s1 = select_stratified_sample("2018/19", "spanien_la-liga-2018-2019.json", REAL_DB, RAW)
        s2 = select_stratified_sample("2018/19", "spanien_la-liga-2018-2019.json", REAL_DB, RAW)
        self.assertEqual(s1, s2)
        self.assertEqual(s1["total_season_penalties"], 130)
        self.assertEqual(s1["total_season_penalty_matches"], 112)
        self.assertEqual(s1["sample_matches_count"], 20)
        game_idxs = [m["game_idx"] for m in s1["matches"]]
        self.assertEqual(len(game_idxs), len(set(game_idxs)))  # no duplicates
        self.assertIn(362, game_idxs)  # Girona-Real Madrid 2018-08-26 included
        girona = next(m for m in s1["matches"] if m["game_idx"] == 362)
        self.assertEqual(girona["event_keys"], ["es:2018/19:362:2", "es:2018/19:362:3"])

        # Verify 2024/25 control counts (K08: 130 records in 113 matches)
        s24 = select_stratified_sample("2024/25", "spanien_la-liga-2024-2025.json", REAL_DB, RAW, required_game_idxs=())
        self.assertEqual(s24["total_season_penalties"], 130)
        self.assertEqual(s24["total_season_penalty_matches"], 113)

    def test_K09_girona_real_madrid_two_penalties_and_source_withdrawal(self):
        games = json.loads((RAW / "spanien_la-liga-2018-2019.json").read_text(encoding="utf-8"))
        girona_game = games[362]
        starters = {"home": [Participation("wy:120631", "GK", starter=True, name="Yassine Bounou")]}

        # With Schoch substitutions continuity -> both 39' and 52' resolved individually to Bono
        cards = resolve_schoch_match_penalties("2018/19", 362, girona_game, starters, substitutions_complete=True)
        self.assertEqual(len(cards), 2)
        self.assertEqual([c["event_key"] for c in cards], ["es:2018/19:362:2", "es:2018/19:362:3"])
        self.assertEqual([c["clock"] for c in cards], ["39'", "52'"])
        for c in cards:
            self.assertEqual(c["keeper_id"], "wy:120631")
            self.assertEqual(c["status"], "inferred_intervals")

        # Withdraw substitutions source -> attribution degrades cleanly to insufficient_source
        degraded = resolve_schoch_match_penalties("2018/19", 362, girona_game, starters, substitutions_complete=False)
        self.assertEqual(len(degraded), 2)
        for c in degraded:
            self.assertIsNone(c["keeper_id"])
            self.assertEqual(c["status"], "insufficient_source")
            self.assertEqual(c["candidates"], ["wy:120631"])

    def test_export_e1_artifacts_in_temp_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = export_e1_artifacts(Path(tmp), REAL_DB, RAW)
            self.assertEqual(summary["control_2017_18"], {"total": 113, "discrepancies": 0})
            self.assertEqual(summary["sample_2018_19"]["matches"], 20)
            self.assertEqual(len(summary["girona_real_madrid"]), 2)
            # OP-01.12+: Full LaLiga 2018/19 through 2024/25 coverage (7 seasons, 737 matches, 905 penalties, 100% resolved)
            all_s = summary["seasons_2018_2025"]
            self.assertEqual(
                sorted(all_s.keys()),
                ["2018/19", "2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25"],
            )
            self.assertEqual(sum(x["matches"] for x in all_s.values()), 737)
            self.assertEqual(sum(x["penalties"] for x in all_s.values()), 905)
            self.assertEqual(sum(x["sub_gk_cases"] for x in all_s.values()), 6)
            for s_label, info in all_s.items():
                ev = info["evaluation"]
                self.assertEqual(ev["coverage_pct"], 100.0, f"{s_label} coverage != 100%")
                self.assertIsNone(ev["accuracy_on_evaluable_assigned_pct"])
                self.assertEqual(ev["evaluable_total"], 0)
                self.assertEqual(ev["abstained"], 0, f"{s_label} had abstentions")
                self.assertEqual(ev["incorrect"], 0, f"{s_label} had errors")

            # Premier League 2018/19 through 2024/25 coverage (7 seasons, 621 matches, 713 penalties, 7 sub-GK cases)
            all_pl = summary["premier_2018_2025"]
            self.assertEqual(
                sorted(all_pl.keys()),
                ["2018/19", "2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25"],
            )
            self.assertEqual(sum(x["matches"] for x in all_pl.values()), 621)
            self.assertEqual(sum(x["penalties"] for x in all_pl.values()), 713)
            self.assertEqual(sum(x["sub_gk_cases"] for x in all_pl.values()), 7)
            for s_label, info in all_pl.items():
                ev = info["evaluation"]
                self.assertEqual(ev["coverage_pct"], 100.0, f"PL {s_label} coverage != 100%")
                self.assertIsNone(ev["accuracy_on_evaluable_assigned_pct"])
                self.assertEqual(ev["evaluable_total"], 0)
                self.assertEqual(ev["abstained"], 0, f"PL {s_label} had abstentions")
                self.assertEqual(ev["incorrect"], 0, f"PL {s_label} had errors")


if __name__ == "__main__":
    unittest.main()
