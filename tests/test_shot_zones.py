"""Where each shot went: the words of the source, the tie to our rows and what happens on withdrawal."""
import copy
import csv
import importlib.util
import json
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

from pipeline.export_static import _ensure_v2_connection, export_bundle
from pipeline.public import ADDED_METHODS
from pipeline.zones import DIVE, ZONE_SOURCES, classify, dive, load_zones, miss_outcome, resolve

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/open-penalty.sqlite"
EUROPEAN, SEASON_2024, EVENTS, MANUAL, AREDE = ZONE_SOURCES
ROWS = ("mostrar_filas", "reexportar", "mostrar_agregados")

spec = importlib.util.spec_from_file_location("build_shot_zones", ROOT / "scripts/build_shot_zones.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def zone(side, height="low", foot="right", target="goal"):
    return dict(side=side, height=height, foot=foot, target=target)


class Words(unittest.TestCase):
    def test_every_class_of_zone(self):
        for words, expected in {
            "bottom left corner": ("left", "low", "goal"), "top right corner": ("right", "high", "goal"),
            "centre of the goal": ("center", "", "goal"), "high centre of the goal": ("center", "high", "goal"),
            "left post": ("left", "", "post"), "bar": ("", "high", "post"), "too high": ("", "high", "out"),
            "wide to the right": ("right", "", "out"), "high and wide to the left": ("left", "high", "out"),
            "wide of the top right corner": ("right", "high", "out"),
        }.items():
            self.assertEqual(classify(words, False), expected, words)
        self.assertEqual(classify("kick left", True), ("left", "", "goal"))
        self.assertEqual(classify("kick left", False), ("left", "", ""))  # saved or wide: it does not say
        with self.assertRaises(ValueError):
            classify("somewhere", True)

    def test_commentary(self):
        shot = dict(match="1", date="2024-08-19", home="A", away="B", minute=9, url="https://x")
        saved = script.commentary("Penalty saved. Serhou Guirassy (Borussia Dortmund) right footed shot saved in the "
                                  "bottom left corner by Nikola Vasilj (FC St. Pauli Hamburg).", **shot)
        self.assertEqual((saved["player"], saved["scored"], saved["zone"], saved["foot"]),
                         ("Serhou Guirassy", False, "bottom left corner", "right"))
        post = script.commentary("Penalty missed! Still  Dijon 1, Rennes 3. Gregory Thil (Dijon) hits the left post "
                                 "with a right footed shot.", **shot)
        self.assertEqual((post["player"], post["zone"], post["foot"]), ("Gregory Thil", "left post", "right"))
        near = script.commentary("Penalty missed! Bad penalty by Guido Carrillo (Leganés) right footed shot is close, "
                                 "but misses the top right corner. Guido Carrillo should be disappointed.", **shot)
        self.assertEqual(near["zone"], "wide of the top right corner")
        self.assertIsNone(script.commentary("Penalty saved. The keeper was brilliant.", **shot))

    def test_broken_accents(self):
        for broken in ("Carlos TÃ©vez", "Carlos TA©vez"):
            self.assertEqual(script.repair(broken), "Carlos Tévez")
        self.assertEqual(script.repair("André Ayew"), "André Ayew")


class Tie(unittest.TestCase):
    row = dict(event_key="k", local_date="2015-05-10", home="Real Madrid", away="Valencia CF",
               taker="Cristiano Ronaldo", base_minute=40, outcome="goal_inferred")
    shot = dict(date="2015-05-10", home="Real Madrid", away="Valencia", minute=40, player="Cristiano Ronaldo", scored=True)

    def score(self, **changes):
        return script.pair_score({**self.shot, **changes}, self.row, 1)

    def test_all_the_conditions(self):
        self.assertIsNotNone(self.score())
        self.assertIsNotNone(self.score(date="2015-05-11", minute=42))
        for wrong in (dict(date="2015-05-12"), dict(minute=46), dict(player="Karim Benzema"), dict(scored=False),
                      dict(away="Sevilla")):
            self.assertIsNone(self.score(**wrong), wrong)

    def test_one_to_one(self):
        early, late = self.row, {**self.row, "event_key": "late", "base_minute": 44}
        pairs = script.tie([{**self.shot, "minute": 44}, self.shot], {"2015-05-10": [early, late]}, 1)
        self.assertEqual({(r["event_key"], s["minute"]) for r, s in pairs}, {("k", 40), ("late", 44)})


class Resolve(unittest.TestCase):
    def test_disagreement(self):
        self.assertIsNone(resolve({EUROPEAN: zone("left"), EVENTS: zone("center")}))
        self.assertEqual(resolve({EVENTS: zone("left"), MANUAL: zone("right")})["side"], "left")
        self.assertEqual(resolve({MANUAL: zone("right", "")}), dict(side="right", height=None, foot="right", target="goal"))
        self.assertIsNone(resolve({}))
        self.assertEqual(resolve({EUROPEAN: zone("", "high", target="out"), AREDE: zone("left", "", target="")}),
                         dict(side="left", height="high", foot="right", target="out"))

    def test_the_dive_is_never_taken_from_the_ball(self):
        self.assertIsNone(dive({EUROPEAN: zone("left"), AREDE: {**zone("left"), DIVE: ""}}))
        self.assertEqual(dive({EUROPEAN: zone("left"), AREDE: {**zone("left"), DIVE: "right"}}), "right")

    def test_how_a_miss_ended(self):
        for target, outcome in (("goal", "save_confirmed"), ("post", "woodwork"), ("out", "off_target")):
            self.assertEqual(miss_outcome({EUROPEAN: zone("left", target=target)}), outcome)
        self.assertIsNone(miss_outcome({EUROPEAN: zone("left", target="post"), EVENTS: zone("left", target="out")}))
        self.assertIsNone(miss_outcome({MANUAL: zone("left", target="")}))


@unittest.skipUnless(DB.exists(), "sin base")
class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.zones = load_zones(ROOT)
        with tempfile.TemporaryDirectory() as tmp, closing(_ensure_v2_connection(DB, Path(tmp), ROOT)) as db:
            cls.rows, cls.outcomes = {}, {}
            with (ROOT / "config/history/outcome_decisions.csv").open(encoding="utf-8", newline="") as f:
                cls.cited = {r["event_key"]: r for r in csv.DictReader(f)
                             if r["field_name"] == "outcome" and "espn.com/soccer/commentary" in r["evidence_url"]}
            for k, side, person, outcome, method in db.execute(
                    "SELECT event_key, provider_side, taker_person_id, outcome, outcome_method FROM v2_attempts_view"):
                cls.rows[k], cls.outcomes[k] = (side, person), (outcome, method)

    def test_left_and_right_are_the_same_as_in_wyscout(self):
        """The commentary against 2017/18, which it does not feed: no shot changes from left to right."""
        seen = Counter((self.rows[k][0], resolve(z)["side"]) for k, z in self.zones.items() if k.startswith("wy:"))
        self.assertEqual(seen["left", "left"] + seen["right", "right"], 291)
        self.assertEqual(seen["left", "right"] + seen["right", "left"], 0)

    def test_the_hand_made_file_uses_the_view_of_the_taker(self):
        seen = Counter()
        for sources in self.zones.values():
            told = resolve({s: z for s, z in sources.items() if s != MANUAL})
            if MANUAL in sources and told:
                seen[sources[MANUAL]["side"], told["side"]] += 1
        self.assertEqual(seen["left", "left"] + seen["right", "right"], 63)
        self.assertEqual(seen["left", "right"] + seen["right", "left"], 7)

    def test_the_file_with_the_dives_uses_the_view_of_the_taker(self):
        seen, saves = Counter(), Counter()
        for key, sources in self.zones.items():
            if AREDE in sources:
                told = resolve({s: z for s, z in sources.items() if s not in (MANUAL, AREDE)})
                seen[sources[AREDE]["side"], told and told["side"]] += 1
                # A saved shot is where the goalkeeper went, except when a leg or the rebound saves it.
                if self.outcomes[key][0].startswith("save"):
                    saves[sources[AREDE]["side"] == sources[AREDE][DIVE]] += 1
        self.assertEqual(sum(seen.values()), 364)
        self.assertEqual(seen["left", "left"] + seen["right", "right"], 117)
        self.assertEqual(seen["left", "right"] + seen["right", "left"], 2)  # the commentary is kept
        self.assertEqual(saves, {True: 26, False: 2})

    def test_the_commentary_agrees_with_the_misses_already_known(self):
        seen = Counter()
        for key, sources in self.zones.items():
            if key in self.cited:  # known from the commentary itself
                continue
            outcome, method = self.outcomes[key]
            told = miss_outcome(sources)
            if told and method not in ("match_commentary", *ADDED_METHODS) and outcome in ("save_confirmed", "save_inferred", "woodwork", "off_target"):
                seen[outcome.replace("inferred", "confirmed"), told] += 1
        self.assertEqual(seen["save_confirmed", "save_confirmed"], 185)
        self.assertEqual(seen["woodwork", "save_confirmed"], 1)
        self.assertEqual(sum(n for (ours, told), n in seen.items() if ours != told), 4)

    def test_only_unexplained_misses_change(self):
        changed = Counter(outcome for outcome, method in self.outcomes.values() if method == "match_commentary")
        self.assertEqual(changed.keys(), {"save_confirmed", "woodwork", "off_target"})
        self.assertEqual(sum(outcome in ("goal", "goal_inferred") for outcome, method in self.outcomes.values() if method not in ADDED_METHODS), 8809)

    def test_the_documented_outcomes_agree_with_the_commentary_they_cite(self):
        self.assertEqual(len(self.cited), 13)  # and one taker, which is not an outcome
        for key, row in self.cited.items():
            zone = self.zones[key][EUROPEAN]
            self.assertEqual(zone["evidence_url"], row["evidence_url"])
            scored = row["decided_value"] == "goal_confirmed"
            self.assertEqual(self.outcomes[key], ("goal" if scored else miss_outcome({EUROPEAN: zone}), "documented_outcome"), key)

    def test_penalties_that_only_the_commentary_tells(self):
        with (ROOT / "config/history/commentary_penalties.csv").open(encoding="utf-8", newline="") as f:
            added = {r["event_key"]: r for r in csv.DictReader(f)}
        self.assertEqual({k for k, (_, method) in self.outcomes.items() if method == "commentary_only"}, added.keys())
        self.assertEqual(len(added), 294)
        # In 2017/18 Wyscout logs every penalty: the commentary has none to add.
        self.assertFalse([k for k in added if ":2017/18:" in k])
        for key, row in added.items():  # the zone files, tied on their own, describe the same shot
            if key in self.zones and row["outcome"] != "goal":
                self.assertEqual(miss_outcome(self.zones[key]), row["outcome"], key)
        self.assertEqual(len(added.keys() - self.zones.keys()), 1)  # Javier Hernández, "Chicharito" here

    def test_unknown_results_settled_by_the_goals(self):
        self.assertEqual([k for k, (outcome, _) in self.outcomes.items() if outcome == "unknown"], ["es:2000/01:118:4"])
        for key, told in (("es:2000/01:236:2", ("goal_inferred", "goals_csv")), ("es:2001/02:16:5", ("goal_inferred", "goals_csv")), ("en:2003/04:170:0", ("goal_inferred", "goals_csv")),
                          ("de:2004/05:212:8", ("not_scored_inferred", "score_balance")),
                          ("es:2007/08:273:8", ("not_scored_inferred", "score_balance"))):
            self.assertEqual(self.outcomes[key], told, key)

    def test_coverage(self):
        self.assertGreater(sum(bool(side) for side, _ in self.rows.values()), 6800)
        ronaldo = [side for side, person in self.rows.values() if person == "OP00175"]
        self.assertEqual((len(ronaldo), sum(map(bool, ronaldo))), (115, 100))

    def test_each_source_is_allowed_by_itself(self):
        """Without permission the row stays and loses only what that source says."""
        registry = json.loads((ROOT / "config/rights/sources_rights.json").read_text(encoding="utf-8"))
        permitted = {}
        with (ROOT / "config/history/commentary_penalties.csv").open(encoding="utf-8", newline="") as f:
            added = list(csv.DictReader(f))
        with tempfile.TemporaryDirectory() as tmp:
            for name, allowed in (("none", ()), ("one", (EUROPEAN,))):
                policy = copy.deepcopy(registry)
                for source in policy["sources"]:
                    if source["artefactos"][0] in ZONE_SOURCES:
                        value = "permitida" if source["artefactos"][0] in allowed else "pendiente"
                        source["operaciones"].update(dict.fromkeys(ROWS, value))
                path = Path(tmp) / f"{name}.json"
                path.write_text(json.dumps(policy), encoding="utf-8")
                manifest = export_bundle(DB, Path(tmp) / name, "public-release", ROOT, path)
                # A penalty that only the commentary tells goes away with its source.
                kept = [r for r in added if r["source_id"] in allowed]
                self.assertEqual(manifest["records_exported"], 11190 + len(kept))  # 590 of 11footy
                self.assertEqual(len(manifest["historical_aggregates"]), 113)
                with (Path(tmp) / name / "attempts.csv").open(encoding="utf-8", newline="") as f:
                    rows = list(csv.DictReader(f))
                self.assertFalse([r for r in rows if r["keeper_direction"]])
                permitted[name] = {r["event_key"]: r["provider_side"] for r in rows}
                told = {r["event_key"]: r["outcome"] for r in rows if r["outcome_method"] == "match_commentary"}
                self.assertEqual(bool(told), bool(allowed))
                for key, outcome in told.items():
                    self.assertEqual(outcome, miss_outcome({EUROPEAN: self.zones[key][EUROPEAN]}))
        self.assertTrue(all(k.startswith("wy:") for k, side in permitted["none"].items() if side))
        for key, side in permitted["one"].items():
            if not key.startswith("wy:"):
                self.assertEqual(side, self.zones.get(key, {}).get(EUROPEAN, {}).get("side", ""), key)


if __name__ == "__main__":
    unittest.main()
