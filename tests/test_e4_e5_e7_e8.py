"""Acceptance tests for E4 (T02), E5 (P06-P08), E7 (V01, V03, V04), and E8 (V05)."""
import json
import re
import tempfile
import unicodedata
import unittest
import zipfile
from collections import Counter
from pathlib import Path

from pipeline.annotation import (
    BlindAnnotationStore,
    check_media_permission,
    compute_inter_annotator_agreement,
    validate_ml_splits,
)
from pipeline.release import build_public_release, run_p0_gate, simulate_source_revocation
from pipeline.tournaments_shootouts import build_all_shootouts, build_curated_shootouts
from pipeline.wc2018_shootouts import extract_wc2018_shootouts, extract_wyscout_shootouts

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
REAL_DB = ROOT / "data/open-penalty.sqlite"


class AnnotationAndMLSplitTests(unittest.TestCase):
    """Offline tests for V01, V03, V04, and V05."""

    def test_V01_media_permissions_enforced_per_operation(self):
        yt_link = check_media_permission("yt:lO36Q8Uj2bE", "consultar_enlace")
        self.assertTrue(yt_link["allowed"])
        for forbidden in ("descargar_copia", "procesar_cv", "entrenar_modelo", "mostrar_capturas", "redistribuir_video"):
            res = check_media_permission("yt:lO36Q8Uj2bE", forbidden)
            self.assertFalse(res["allowed"], f"{forbidden} debía estar denegada en YouTube")

        cc_dl = check_media_permission("commons:74624622", "descargar_copia")
        self.assertTrue(cc_dl["allowed"])
        cc_train = check_media_permission("commons:74624622", "entrenar_modelo")
        self.assertFalse(cc_train["allowed"])  # pendiente -> bloqueada

        unknown = check_media_permission("unregistered:clip", "consultar_enlace")
        self.assertFalse(unknown["allowed"])

    def test_V03_double_blind_isolation_and_single_observation_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BlindAnnotationStore(Path(tmp) / "blind.json")
            store.save_draft("case_1", "rev_A", {"ball_side": "left", "keeper_main_action": "right"})

            # Annotator B cannot see A's draft while open
            view_b = store.get_view_for_annotator("case_1", "rev_B")
            self.assertFalse(view_b["peer_drafts_visible"])
            self.assertIsNone(view_b["own_draft"])
            self.assertNotIn("drafts", view_b)

            # Closing with only one annotator marks single_observation_only (never double)
            closed_single = store.close_case("case_1")
            self.assertEqual(closed_single["review_tier"], "single_observation_only")

            # Case 2 with two independent annotators -> double_reviewed
            store.save_draft("case_2", "rev_A", {"ball_side": "left"})
            store.save_draft("case_2", "rev_B", {"ball_side": "left"})
            closed_double = store.close_case("case_2", adjudication={"ball_side": "left"})
            self.assertEqual(closed_double["review_tier"], "double_reviewed")

    def test_V04_cohen_kappa_matrix_and_abstentions(self):
        pairs = [
            ("left", "left"),
            ("left", "left"),
            ("right", "right"),
            ("right", "right"),
            ("center", "center"),
            ("left", "right"),
            ("not_visible", "left"),
            ("occluded", "occluded"),
        ]
        res = compute_inter_annotator_agreement(pairs)
        self.assertEqual(res["total_pairs"], 8)
        self.assertEqual(res["observable_pairs"], 6)
        self.assertEqual(res["abstention_pairs"], 2)
        self.assertEqual(res["abstention_rate_pct"], 25.0)
        self.assertAlmostEqual(res["raw_agreement_pct"], 83.33)
        self.assertIsNotNone(res["cohen_kappa"])
        self.assertGreater(res["cohen_kappa"], 0.7)

        # Single dominant class -> kappa gracefully None (no ZeroDivisionError)
        deg = compute_inter_annotator_agreement([("left", "left"), ("left", "left")])
        self.assertEqual(deg["raw_agreement_pct"], 100.0)
        self.assertIsNone(deg["cohen_kappa"])

    def test_V05_ml_split_rejects_same_match_or_camera_leakage(self):
        leaking = [
            {"fixture_id": "M1", "execution_id": "E1", "broadcast_id": "B1", "split": "train"},
            {"fixture_id": "M1", "execution_id": "E1", "broadcast_id": "B1", "split": "test"},
        ]
        res_bad = validate_ml_splits(leaking)
        self.assertFalse(res_bad["valid"])
        self.assertIn("M1", res_bad["fixture_leaks"])

        clean_splits = [
            {"fixture_id": "M1", "execution_id": "E1", "broadcast_id": "B1", "split": "train"},
            {"fixture_id": "M1", "execution_id": "E2", "broadcast_id": "B1", "split": "train"},
            {"fixture_id": "M2", "execution_id": "E3", "broadcast_id": "B2", "split": "test"},
        ]
        self.assertTrue(validate_ml_splits(clean_splits)["valid"])

    @unittest.skipUnless((RAW / "e.zip").exists(), "requiere eventos Wyscout")
    def test_T05_euro2016_wyscout_shootouts_ifab_validated(self):
        e16 = extract_wyscout_shootouts("euro2016", RAW)
        self.assertEqual((e16["shootouts_count"], e16["total_kicks"], e16["total_goals"]), (3, 37, 28))
        by_label = {s["match_label"].split(",")[0]: s for s in e16["shootouts"]}
        sui_pol = by_label["Switzerland - Poland"]
        self.assertEqual((sui_pol["first_team"], sui_pol["winner"]), ("Switzerland", "Poland"))
        self.assertEqual((sui_pol["kicks"][2]["taker"], sui_pol["kicks"][2]["outcome"]), ("G. Xhaka", "off_target"))
        pol_por = by_label["Poland - Portugal"]
        self.assertEqual(pol_por["winner"], "Portugal")
        self.assertEqual((pol_por["kicks"][7]["taker"], pol_por["kicks"][7]["keeper"]), ("J. Błaszczykowski", "Rui Patrício"))
        ger_ita = by_label["Germany - Italy"]
        self.assertEqual((ger_ita["first_team"], ger_ita["winner"], ger_ita["kicks_count"]), ("Italy", "Germany", 18))
        self.assertEqual(ger_ita["final_shootout_score"], {"Germany": 6, "Italy": 5})
        self.assertEqual([k["taker"] for k in ger_ita["kicks"][-2:]], ["M. Darmian", "J. Hector"])
        self.assertTrue(all(k["event_key"].startswith("wy:") and k["shootout_id"].startswith("euro2016:")
                            for k in e16["kicks"]))
        combined = build_all_shootouts(RAW)
        self.assertEqual((combined["shootouts_count"], combined["total_kicks"], combined["total_goals"]), (108, 1054, 770))
        recent = build_all_shootouts(RAW, history_path=None)
        self.assertEqual((recent["shootouts_count"], recent["total_kicks"], recent["total_goals"]), (19, 179, 123))
        self.assertIn("UEFA Euro 2016", combined["competitions"])

    @unittest.skipUnless((RAW / "e.zip").exists(), "requiere eventos Wyscout")
    def test_T06_tournament_in_match_penalties(self):
        from pipeline.tournament_penalties import build_tournament_penalties
        data = build_tournament_penalties(RAW)
        self.assertEqual((data["total_kicks"], data["total_goals"]), (156, 109))
        self.assertEqual(sum(not k["provider_side"] for k in data["kicks"]), 0)
        self.assertEqual(build_tournament_penalties(RAW, None)["total_kicks"], 41)  # without the permission of StatsBomb
        self.assertEqual(data["by_competition"]["Mundial 2018"], {"kicks": 29, "goals": 22})
        self.assertEqual(data["by_competition"]["UEFA Euro 2016"], {"kicks": 12, "goals": 8})
        kicks = data["kicks"]
        self.assertTrue(all(k["period"] != "P" and k["keeper"] for k in kicks))
        shootout_keys = {k["event_key"] for k in build_all_shootouts(RAW, curated_path=None)["kicks"]}
        self.assertFalse(shootout_keys & {k["event_key"] for k in kicks})
        by = {(k["taker"], k["local_date"]): k for k in kicks}
        modric = by[("L. Modrić", "2018-07-01")]  # Extra time, saved by Schmeichel
        self.assertEqual((modric["period"], modric["clock"], modric["keeper"], modric["outcome"]),
                         ("E2", "116'", "K. Schmeichel", "save_inferred"))
        self.assertEqual(by[("L. Messi", "2018-06-16")]["keeper"], "H. Halldórsson")
        self.assertEqual(by[("Cristiano Ronaldo", "2016-06-18")]["outcome"], "woodwork")
        self.assertEqual(by[("B. Ruiz", "2018-06-27")]["clock"], "90+3'")

    def test_T07_historical_shootout_lists_ifab_validated(self):
        from pipeline.tournaments_shootouts import DEFAULT_HISTORY
        hist = build_curated_shootouts(DEFAULT_HISTORY)
        self.assertEqual((hist["shootouts_count"], hist["total_kicks"], hist["total_goals"]), (89, 875, 647))
        kicks = hist["kicks"]
        self.assertEqual({k["outcome"] for k in kicks}, {"goal", "not_scored"})
        self.assertTrue(all(k["keeper"] and k["keeper_method"] == "documented_list" for k in kicks))
        self.assertTrue(all("oldid=" in s["reference_url"] for s in hist["shootouts"]))
        families = Counter(re.sub(r" (Centenario )?\d{4}$", "", s["competition"]) for s in hist["shootouts"])
        self.assertEqual(families, {"Mundial": 30, "UEFA Euro": 15, "Mundial femenino": 11, "Copa América": 33})
        by_id = {s["shootout_id"]: s for s in hist["shootouts"]}
        panenka = by_id["euro1976:final:tch-frg"]["kicks"][-1]
        self.assertEqual((panenka["taker"], panenka["keeper"], panenka["outcome"], panenka["decided_here"]),
                         ("Antonín Panenka", "Sepp Maier", "goal", True))
        baggio = by_id["wc1994:final:bra-ita"]["kicks"][-1]
        self.assertEqual((baggio["taker"], baggio["keeper"], baggio["outcome"]), ("Roberto Baggio", "Cláudio Taffarel", "not_scored"))
        chastain = by_id["wwc1999:final:usa-chn"]
        self.assertEqual((chastain["local_date"], chastain["kicks"][-1]["taker"], chastain["kicks"][-1]["keeper"]),
                         ("1999-07-10", "Brandi Chastain", "Gao Hong"))
        self.assertEqual(by_id["euro1980:tercer:tch-ita"]["final_shootout_score"], {"Checoslovaquia": 9, "Italia": 8})

    @unittest.skipUnless((RAW / "wikipedia").is_dir(), "requiere revisiones fijadas de Wikipedia (--fetch)")
    def test_T08_historical_lists_match_published_shootouts(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("imp", ROOT / "scripts/import_wiki_shootout_lists.py")
        imp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(imp)
        _, overlap = imp.build_specs(fetch=False)
        self.assertEqual(len(overlap), 19)
        published = build_all_shootouts(RAW, history_path=None)["shootouts"]

        def fold(x):
            return "".join(c for c in unicodedata.normalize("NFKD", x) if not unicodedata.combining(c)).lower()

        def same(a, b):  # any shared name token of 3+ letters (Alisson / Alisson Becker)
            ta, tb = ({t for t in fold(x).replace(".", " ").split() if len(t) > 2} for x in (a, b))
            return bool(ta & tb)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "overlap.json"
            path.write_text(json.dumps({"budget_eur": 0, "shootouts": overlap}, ensure_ascii=False))
            listed = build_curated_shootouts(path)["shootouts"]
        name_mismatches = 0
        for lst in listed:
            same_day = [p for p in published if p["local_date"] == lst["local_date"]
                        and [k["outcome"] == "goal" for k in p["kicks"]] == [k["outcome"] == "goal" for k in lst["kicks"]]]
            self.assertEqual(len(same_day), 1, lst["shootout_id"])
            pub = same_day[0]
            for a, b in zip(lst["kicks"], pub["kicks"]):
                self.assertTrue(same(a["keeper"], b["keeper"]), (lst["shootout_id"], a["keeper"], b["keeper"]))
                name_mismatches += not same(a["taker"], b["taker"])
        self.assertEqual(name_mismatches, 1)  # Kuzyayev (Wikipedia) / Kuzyaev (Wyscout)

    def test_T04_curated_shootouts_euro2020_wc2022_euro2024_ifab_validated(self):
        cur = build_curated_shootouts(ROOT / "config/shootouts/tournaments_2020_2024.json")
        self.assertEqual(cur["shootouts_count"], 12)
        self.assertEqual(cur["total_kicks"], 103)
        self.assertEqual(cur["total_goals"], 69)
        keys = [k["event_key"] for k in cur["kicks"]]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(k["keeper"] for k in cur["kicks"]))

        # Verify Euro 2020 final, WC 2022 final, and Euro 2024 Diogo Costa 3/3 saves
        by_id = {s["shootout_id"]: s for s in cur["shootouts"]}
        e20_fin = by_id["euro2020:final:ita-eng"]
        self.assertEqual(e20_fin["winner"], "Italia")
        self.assertEqual(e20_fin["kicks"][0]["taker"], "Domenico Berardi")
        self.assertEqual(e20_fin["kicks"][-1]["taker"], "Bukayo Saka")
        self.assertEqual(e20_fin["kicks"][-1]["outcome"], "save_confirmed")

        wc22_fin = by_id["wc2022:final:arg-fra"]
        self.assertEqual(wc22_fin["first_team"], "Francia")
        self.assertEqual(wc22_fin["winner"], "Argentina")
        self.assertEqual(wc22_fin["kicks"][-1]["taker"], "Gonzalo Montiel")
        self.assertEqual(wc22_fin["decided_at_turn"], 8)

        e24_por_svn = by_id["euro2024:r16:por-svn"]
        self.assertEqual(e24_por_svn["first_team"], "Eslovenia")
        self.assertEqual(e24_por_svn["winner"], "Portugal")
        self.assertEqual(e24_por_svn["decided_at_turn"], 6)
        svn_outcomes = [k["outcome"] for k in e24_por_svn["kicks"] if k["team"] == "Eslovenia"]
        self.assertEqual(svn_outcomes, ["save_confirmed", "save_confirmed", "save_confirmed"])


@unittest.skipUnless((RAW / "e.zip").exists() and REAL_DB.exists(), "Requiere caché local y SQLite")
class WorldCupAndReleaseIntegrationTests(unittest.TestCase):
    """Real data integration tests for T02, P06, P07, and P08."""

    def test_T02_world_cup_2018_four_shootouts_39_kicks_26_goals(self):
        data = extract_wc2018_shootouts(RAW)
        self.assertEqual(data["shootouts_count"], 4)
        self.assertEqual(data["total_kicks"], 39)
        self.assertEqual(data["total_goals"], 26)
        counts = sorted(s["kicks_count"] for s in data["shootouts"])
        self.assertEqual(counts, [9, 10, 10, 10])

        # Verify Croatia-Denmark order: Eriksen precedes Badelj (T02)
        cro_den = next(s for s in data["shootouts"] if s["match_id"] == 2058005)
        self.assertEqual(cro_den["first_team"], "Denmark")
        self.assertEqual(cro_den["kicks"][0]["taker"], "C. Eriksen")
        self.assertEqual(cro_den["kicks"][1]["taker"], "M. Badelj")
        self.assertEqual(cro_den["winner"], "Croatia")

        # Verify every kick has a resolved keeper (including Uribe & Mario Fernandes via lineup)
        self.assertTrue(all(k["keeper_id"] is not None for k in data["kicks"]))
        # Zero duplicate event_keys
        keys = [k["event_key"] for k in data["kicks"]]
        self.assertEqual(len(keys), len(set(keys)))

    def test_P06_P07_P08_public_zip_gate_and_revocation_drill(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            rel = build_public_release(REAL_DB, RAW, t / "site", t / "public.zip", root=ROOT)
            self.assertTrue(rel["p0_gate"]["passed"])
            self.assertEqual(rel["league_records"], 12041)
            self.assertEqual(rel["wc2018_shootout_kicks"], 39)
            self.assertEqual(rel["all_shootouts_count"], 108)
            self.assertEqual(rel["all_shootout_kicks"], 1054)
            self.assertEqual(rel["excluded_by_rights"], 0)

            # ZIP must exclude internal annotator and demo data
            with zipfile.ZipFile(t / "public.zip") as zf:
                names = set(zf.namelist())
            self.assertIn("index.html", names)
            self.assertIn("data/attempts.csv", names)
            self.assertIn("data/shootouts_wc2018.csv", names)
            self.assertIn("data/shootouts_all.csv", names)
            self.assertIn("data/shootouts_all.json", names)
            self.assertNotIn("annotator.html", names)
            self.assertFalse(any("demo" in n for n in names))

            # P06 gate must fail if a required file is removed
            (t / "site/data/data_dictionary.csv").unlink()
            failed_gate = run_p0_gate(t / "site")
            self.assertFalse(failed_gate["passed"])

            # P07 revocation drill removes dependent records cleanly
            drill = simulate_source_revocation(REAL_DB, RAW, root=ROOT)
            self.assertTrue(drill["dependent_records_removed"])
            self.assertTrue(drill["revoked_version_restore_blocked"])


if __name__ == "__main__":
    unittest.main()
