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
from pipeline.tournaments_shootouts import build_all_shootouts
from pipeline.zones import DIVE, SHOOTOUT_ZONES, ZONE_SOURCES, classify, dive, load_zones, miss_ending, miss_outcome, resolve

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/open-penalty.sqlite"
EUROPEAN, SEASON_2024, EVENTS, FOTMOB, STATSBOMB, MANUAL, AREDE, REPORTS, FOOTY = ZONE_SOURCES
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
            "goal, 1.40 m left, 1.24 m high": ("center", "low", "goal"), "saved, 1.41 m left, 1.25 m high": ("left", "high", "goal"),
            "post, 3.72 m right, 0.40 m high": ("right", "low", "post"), "out, 0.30 m left, 2.49 m high": ("center", "high", "out"),
            "low centre of the goal": ("center", "low", "goal"), "saved to the left": ("left", "", "goal"),
            "saved": ("", "", "goal"), "woodwork": ("", "", "post"), "missed": ("", "", "out"),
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

    def test_the_wording_of_2007(self):
        shot = dict(match="1", date="2008-02-23", home="A", away="B", minute=9, url="https://x")
        for text, expected in {
            "James McFadden powers the penalty kick with his left foot to the upper right corner and scores!!": (True, "top right corner", "left"),
            "Benedict McCarthy powers the penalty kick with his right foot low through the middle and scores!!": (True, "low centre of the goal", "right"),
            "Gareth Barry powers the penalty kick with his left foot and sends it high and wide left. What a missed chance!": (False, "high and wide to the left", "left"),
        }.items():
            found = script.commentary(text, **shot)
            self.assertEqual((found["scored"], found["zone"], found["foot"]), expected)

    def test_the_sentences_read_by_hand(self):
        """Every one is quoted, at its minute, and says a side; a miss also says how it ended."""
        self.assertEqual(len(script.WRITTEN), 40)
        match, when, *_, quote = script.WRITTEN[0]
        with self.assertRaises(ValueError):
            list(script.read_written({match: {}}, {(match, when): ["other words"]} | {(w[0], w[1]): [w[5]] for w in script.WRITTEN[1:]}))
        for *_, scored, words, _ in script.WRITTEN:
            side, _, target = classify(words, scored)
            self.assertTrue(side and target, words)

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

    def test_two_penalties_of_one_taker_follow_their_order(self):
        def shot(minute):
            return dict(match="1", date="2013-10-30", home="A", away="B", minute=minute, player="Jonathan Viera", scored=True, zone="")
        rows = [dict(event_key=str(m), base_minute=m) for m in (50, 54)]
        shots = [shot(52), shot(55)]  # the first one is as near to 54 as to 50
        pairs = [(1.0, i, r["event_key"], r) for i in (0, 1) for r in rows]
        self.assertEqual({(i, key) for score, i, key, _ in script.in_order(pairs, shots) if score > 100}, {(0, "50"), (1, "54")})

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

    def test_the_coordinates_and_the_list_complete_the_words(self):
        words = {EUROPEAN: zone("center", "", foot="")}
        self.assertEqual(resolve({**words, FOTMOB: zone("center", "low", "left")}), dict(side="center", height="low", foot="left", target="goal"))
        self.assertEqual(resolve({**words, FOTMOB: zone("left", "high", "left")}), dict(side="center", height=None, foot=None, target="goal"))
        self.assertEqual(resolve({FOTMOB: zone("left"), AREDE: zone("right", "", "left")})["side"], "left")
        self.assertEqual(resolve({**words, FOOTY: zone("", "", "left")}), dict(side="center", height=None, foot="left", target="goal"))
        self.assertIsNone(resolve({FOOTY: zone("", "", "left")})["side"])

    def test_the_dive_is_never_taken_from_the_ball(self):
        self.assertIsNone(dive({EUROPEAN: zone("left"), AREDE: {**zone("left"), DIVE: ""}}))
        self.assertEqual(dive({EUROPEAN: zone("left"), AREDE: {**zone("left"), DIVE: "right"}}), "right")

    def test_how_a_miss_ended(self):
        for target, outcome in (("goal", "save_confirmed"), ("post", "woodwork"), ("out", "off_target")):
            self.assertEqual(miss_outcome({EUROPEAN: zone("left", target=target)}), outcome)
        self.assertIsNone(miss_outcome({EUROPEAN: zone("left", target="post"), EVENTS: zone("left", target="out")}))
        self.assertIsNone(miss_outcome({MANUAL: zone("left", target="")}))
        self.assertEqual(miss_ending({EUROPEAN: zone("left"), FOTMOB: zone("left", target="post")}), ("save_confirmed", "match_commentary"))
        self.assertEqual(miss_ending({FOTMOB: zone("left", target="post"), FOOTY: zone("", "", target="out")}), ("woodwork", "shot_coordinates"))
        self.assertEqual(miss_ending({FOOTY: zone("", "", target="out")}), ("off_target", "event_list"))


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

    def test_the_coordinates_say_the_same_as_the_commentary(self):
        """Every side, height, foot and ending that both tell. CENTRE and MIDDLE come from here."""
        seen = Counter()
        for sources in self.zones.values():
            for commentary in (EUROPEAN, SEASON_2024):
                if FOTMOB in sources and commentary in sources:
                    seen.update((field, sources[commentary][field] == sources[FOTMOB][field])
                                for field in ("side", "height", "foot", "target") if sources[commentary][field])
        self.assertEqual(seen, {("side", True): 1277, ("height", True): 1113, ("foot", True): 1310, ("target", True): 1310})

    def test_statsbomb_never_takes_left_for_right(self):
        """Measured on its own, so it also proves the view of the others and CENTRE."""
        sides, feet = Counter(), Counter()
        for sources in self.zones.values():
            told = resolve({s: z for s, z in sources.items() if s != STATSBOMB})
            if STATSBOMB in sources and told and told["side"]:
                sides[told["side"], sources[STATSBOMB]["side"]] += 1
                feet[told["foot"] in (None, "", sources[STATSBOMB]["foot"])] += 1
        self.assertEqual((sides["left", "right"], sides["right", "left"]), (1, 0))  # Charlie Daniels, en:2015/16:164:3: two commentaries say left
        same = sum(n for (a, b), n in sides.items() if a == b)
        self.assertGreater(sum(sides.values()), 480)
        self.assertGreater(same / sum(sides.values()), 0.9)  # the rest, a side against the centre
        self.assertLessEqual(feet[False], 1)

    def test_the_kicks_of_the_shoot_outs(self):
        self.assertEqual(script.check_shootouts(), 192)
        told, silent = (build_all_shootouts(zones_path=z)["kicks"] for z in (ROOT / SHOOTOUT_ZONES, None))
        self.assertEqual([sum(bool(k["provider_side"]) for k in kicks) for kicks in (told, silent)], [268, 76])
        zone = {"provider_side", "height", "foot", "target", "zone_url"}
        for a, b in zip(told, silent):  # withdrawing the source takes away its zones and nothing else
            self.assertEqual({f: v for f, v in a.items() if f not in zone}, {f: v for f, v in b.items() if f not in zone})
            if b["provider_side"]:
                self.assertEqual(a, b)
        messi = next(k for k in told if k["competition"] == "Mundial 2022" and k["taker"] == "Lionel Messi" and "final" in k["shootout_id"])
        self.assertIn("/statsbomb/open-data/", messi["zone_url"])

    def test_the_yards_of_statsbomb(self):
        def told(end, outcome, period=2, minute=93):
            shot = dict(minute=minute, period=period, player={"id": 1, "name": "Long Name"},
                        shot=dict(end_location=end, outcome={"name": outcome}, body_part={"name": "Left Foot"}))
            return script.statsbomb_shot(dict(match_id=7, date="2020-01-01", home="A", away="B", nicknames={"1": "Short"}), {"shot": shot})
        goal = told([120, 36.5, 1.0], "Goal")
        self.assertEqual((goal["zone"], goal["minute"], goal["player"], goal["foot"]), ("goal, 3.20 m left, 0.91 m high", 90, "Short", "left"))
        self.assertEqual(classify(told([120, 45, 3], "Off T")["zone"], False), ("right", "high", "out"))
        self.assertEqual(classify(told([118, 40, 0.2], "Saved")["zone"], False), ("center", "low", "goal"))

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
        self.assertEqual(seen["left", "left"] + seen["right", "right"], 283)
        self.assertEqual(seen["left", "right"] + seen["right", "left"], 7)  # the commentary or the coordinates are kept
        self.assertEqual(saves, {True: 41, False: 3})

    def test_the_reports_read_by_hand_only_fill_gaps(self):
        zones = load_zones(ROOT)
        told = {key: s for key, s in zones.items() if REPORTS in s}
        self.assertEqual(script.check_reports(zones), len(told))
        self.assertEqual(len(told), 56)
        for key, sources in told.items():
            self.assertEqual(resolve(sources)["side"], sources[REPORTS]["side"], key)
            if "saved" in sources[REPORTS]["source_zone"] and sources[REPORTS][DIVE]:
                self.assertEqual(sources[REPORTS][DIVE], sources[REPORTS]["side"], key)  # he reached it
        key = next(iter(told))
        for change in ({"side": ""}, {"words": " "}, {DIVE: "up"}, {"evidence_url": ""}):
            with self.assertRaises(SystemExit):
                script.check_reports({key: {REPORTS: {**told[key][REPORTS], **change}}})
        with self.assertRaises(SystemExit):
            script.check_reports({key: {**told[key], EVENTS: zone("left")}})

    def test_the_commentary_agrees_with_the_misses_already_known(self):
        seen = Counter()
        for key, sources in self.zones.items():
            if key in self.cited:  # known from the commentary itself
                continue
            outcome, method = self.outcomes[key]
            told = miss_outcome(sources)
            if told and method not in ("match_commentary", "shot_coordinates", "event_list", *ADDED_METHODS) and outcome in ("save_confirmed", "save_inferred", "woodwork", "off_target"):
                seen[outcome.replace("inferred", "confirmed"), told] += 1
        self.assertEqual(seen["save_confirmed", "save_confirmed"], 228)
        self.assertEqual(seen["woodwork", "save_confirmed"], 2)
        self.assertEqual(sum(n for (ours, told), n in seen.items() if ours != told), 5)

    def test_only_unexplained_misses_change(self):
        changed = Counter(outcome for outcome, method in self.outcomes.values() if method == "match_commentary")
        self.assertEqual(changed.keys(), {"save_confirmed", "woodwork", "off_target"})
        self.assertEqual(sum(outcome in ("goal", "goal_inferred") for outcome, method in self.outcomes.values() if method not in ADDED_METHODS), 9235)  # 8809 and the 426 of 2025/26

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
        self.assertEqual(added.keys() - self.zones.keys(), set())

    def test_unknown_results_settled_by_the_goals(self):
        self.assertEqual([k for k, (outcome, _) in self.outcomes.items() if outcome == "unknown"], ["es:2000/01:118:4"])
        for key, told in (("es:2000/01:236:2", ("goal_inferred", "goals_csv")), ("es:2001/02:16:5", ("goal_inferred", "goals_csv")), ("en:2003/04:170:0", ("goal_inferred", "goals_csv")),
                          ("de:2004/05:212:8", ("not_scored_inferred", "score_balance")),
                          ("es:2007/08:273:8", ("off_target", "event_list"))):
            self.assertEqual(self.outcomes[key], told, key)

    def test_coverage(self):
        self.assertGreater(sum(bool(side) for side, _ in self.rows.values()), 8800)
        ronaldo = [side for side, person in self.rows.values() if person == "OP00175"]
        self.assertEqual((len(ronaldo), sum(map(bool, ronaldo))), (115, 105))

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
                self.assertEqual(manifest["records_exported"], 11744 + len(kept))  # 590 and the 554 of 2025/26, of 11footy
                self.assertEqual(len(manifest["historical_aggregates"]), 118)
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
