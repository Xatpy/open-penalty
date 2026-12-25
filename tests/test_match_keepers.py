"""Goalkeepers of the line-ups: who was in goal at the penalty, agreement between sources and withdrawal."""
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
from pipeline.match_keepers import KEEPER_SOURCES, METHODS, keeper_allowed, keeper_of, load_match_keepers

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/open-penalty.sqlite"
DECISIONS, TRANSFERMARKT, ESPN, FOOTY = KEEPER_SOURCES
ROWS = ("mostrar_filas", "reexportar", "mostrar_agregados")

spec = importlib.util.spec_from_file_location("build_match_keepers", ROOT / "scripts/build_match_keepers.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def change(minute, out, came, team="home"):
    return dict(team=team, minute=minute, incident_type="Substitution", player_out=out, player_in=came, player_name=None)


def red(minute, player, team="home"):
    return dict(team=team, minute=minute, incident_type="Red Card", player_name=player)


class InGoal(unittest.TestCase):
    STARTER, BENCH = ("1", "Iker Casillas"), ("2", "Jerzy Dudek")

    def at(self, minute, *incidents):
        return script.in_goal(list(incidents), "home", minute, self.STARTER, [self.STARTER, self.BENCH])

    def test_the_starter_unless_he_left(self):
        self.assertEqual(self.at("30"), (self.STARTER, "starter"))
        self.assertEqual(self.at("30", change("60", "Casillas", "Dudek")), (self.STARTER, "starter"))
        self.assertEqual(self.at("70", change("60", "Casillas", "Dudek")), (self.BENCH, "substitute"))
        self.assertEqual(self.at("70", change("60", "Raúl", "Guti")), (self.STARTER, "starter"))
        self.assertEqual(self.at("70", change("60", "Casillas", "Dudek", "away")), (self.STARTER, "starter"))

    def test_the_penalty_that_sends_him_off_is_faced_by_the_substitute(self):
        self.assertEqual(self.at("30", red("30", "Casillas"), change("31", "Raúl", "Dudek")), (self.BENCH, "substitute"))

    def test_the_change_logged_just_before_the_red_card(self):
        self.assertEqual(self.at("33", change("31", "Raúl", "Dudek"), red("32", "Casillas")), (self.BENCH, "substitute"))

    def test_names_of_the_base(self):
        for short, full in (("Bajza P.", "Pavol Bajza"), ("Kameni I. C.", "Carlos Kameni"), ("Casillas", "Iker Casillas")):
            self.assertTrue(script.is_short_for(short, full), short)
        for short, full in (("De Rossi D.", "Morgan De Sanctis"), ("Diego Godin", "Diego López")):
            self.assertFalse(script.is_short_for(short, full), short)

    def test_blank_when_in_doubt(self):
        for incidents in ([change("30", "Casillas", "Dudek")],   # the same minute: before or after?
                          [change("20", "Casillas", "Nobody")],  # not in the line-up
                          [red("20", "Casillas")],               # an outfield player in goal?
                          [change("20", "Raúl", "Dudek")]):      # a goalkeeper for an outfield player
            with self.subTest(incidents=incidents):
                self.assertIsNone(self.at("30", *incidents)[0])


class Agreement(unittest.TestCase):
    def test_two_sources(self):
        def row(person, role="starter"):
            return dict(person_id=person, role=role)
        self.assertEqual(keeper_of({FOOTY: row("a"), TRANSFERMARKT: row("a", "substitute")}), ("a", METHODS["substitute"]))
        self.assertIsNone(keeper_of({FOOTY: row("a"), ESPN: row("b")}))
        self.assertIsNone(keeper_of({}))
        # A decision settles what two line-ups leave open
        self.assertEqual(keeper_of({FOOTY: row("a"), ESPN: row("b"), DECISIONS: row("a", "documented")}), ("a", METHODS["documented"]))


@unittest.skipUnless(DB.exists(), "Requiere base local compilada")
class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keepers = load_match_keepers(ROOT)
        with tempfile.TemporaryDirectory() as tmp, closing(_ensure_v2_connection(DB, Path(tmp), ROOT)) as db:
            cls.rows = {r[0]: r[1:] for r in db.execute(
                "SELECT event_key, keeper_person_id, keeper_method, competition, season FROM v2_attempts_view")}
            cls.people = dict(db.execute("SELECT person_id, display_name FROM v2_people"))
            cls.former = dict(db.execute(
                "SELECT external_id, person_id FROM v2_person_external_ids WHERE source_system='open_penalty_former_id'"))
            cls.disputed = {r[0] for r in db.execute(
                "SELECT e.legacy_event_key FROM v2_review_items i JOIN v2_executions e USING(execution_id) WHERE i.reason='lineups_disagree'")}

    def test_the_line_ups_agree_with_every_keeper_already_known(self):
        seen = Counter()
        for key, sources in self.keepers.items():
            person, method, *_ = self.rows[key]
            if person and method not in METHODS.values():
                for source, row in sources.items():
                    seen[source, row["person_id"] == person] += 1
        self.assertEqual(seen, {(TRANSFERMARKT, True): 1603, (ESPN, True): 968, (FOOTY, True): 1616})

    def test_only_blanks_are_filled_and_disagreements_stay_blank(self):
        for key, (person, method, *_) in self.rows.items():
            told = keeper_of(self.keepers.get(key, {}))
            if method in METHODS.values():
                self.assertEqual((person, method), told, key)
            elif person is None:
                self.assertIsNone(told, key)
        self.assertEqual(self.disputed, set())  # the one of fr:2014/15:356:1 has a decision
        self.assertEqual(script.DOUBTFUL, {"es:2008/09:371:c68", "es:2010/11:326:c64", "es:2010/11:153:11", "fr:2007/08:8:c45"})
        self.assertEqual({k for k in script.DOUBTFUL if self.rows[k][0] is None}, {"fr:2007/08:8:c45"})

    def test_decisions_fill_what_the_line_ups_leave_open(self):
        decided = {k: s[DECISIONS] for k, s in self.keepers.items() if DECISIONS in s}
        self.assertEqual(Counter(d["role"] for d in decided.values()), {"documented": 106, "outfield": 18})
        for key, row in decided.items():
            self.assertEqual(self.rows[key][:2], (row["person_id"], METHODS[row["role"]]), key)
        # Lemmens got hurt in the foul and Ceballos came on to face the kick
        self.assertEqual(self.people[self.rows["es:2000/01:227:9"][0]], "José Ceballos")
        self.assertEqual(self.people[self.rows["es:2003/04:351:13"][0]], "Samuel Eto'o")

    def test_coverage(self):
        self.assertEqual(sum(bool(r[0]) for r in self.rows.values()), 12018)
        without = {(c, s) for *_, c, s in self.rows.values()} - {(c, s) for p, _, c, s in self.rows.values() if p}
        self.assertEqual(without, set())

    def test_players_with_the_same_name_stay_apart(self):
        """Raúl Fernández of Nice was born in 1985 and the one of Granada in 1988; Juan Carlos, in 1987 and 1988."""
        def clubs(person):
            return {(c, s) for p, _, c, s in self.rows.values() if p == person}
        self.assertEqual(clubs("gk:raul-fernandez"), {("Ligue 1", "2011/12")})
        self.assertNotIn(("Ligue 1", "2011/12"), clubs("OP00592"))
        self.assertEqual(self.rows["es:2014/15:1:1"][0], "gk:juan-carlos")
        self.assertEqual(self.rows["es:2014/15:342:17"][0], "OP00576")
        # Júlio César of Inter, whom 11footy calls "Julio César De León", and the one of Granada, both in 2011/12
        self.assertEqual({c for c, _ in clubs("gk:julio-cesar-2008")}, {"Serie A", "Premier League"})
        self.assertEqual(clubs("gk:julio-cesar-2011"), {("LaLiga", "2011/12")})
        self.assertEqual([self.people[p] for p in ("gk:ricardo-2005", "gk:ricardo-2007")], ["Ricardo López Felipe", "Ricardo Pereira"])

    def test_outfield_players_are_not_goalkeepers(self):
        """ESPN lists Michael Delura in goal; 11footy has one id for several goalkeepers, "Fausto Rossini"."""
        names = {self.people[r[0]] for r in self.rows.values() if r[0]}
        self.assertFalse(names & {"Michael Delura", "Fausto Rossini", "Lukas Sinkiebicz", "Winfried Sanou"})
        self.assertEqual(self.rows["de:2003/04:23:4"][0], "gk:frank-rost")

    def test_nobody_has_a_second_record(self):
        """"G. Buffon", from the season that Wyscout gives, and "Gianluigi Buffon", from the line-ups."""
        def short(name):
            return script.words(name)[0][0], script.words(name)[-1]
        keepers = {r[0] for r in self.rows.values() if r[0]}
        new = {short(self.people[p]): p for p in keepers if p.startswith("gk:")}
        self.assertEqual([p for p in keepers if not p.startswith("gk:") and self.people[p][1:3] == ". " and short(self.people[p]) in new], [])
        buffon = {(c, s) for p, _, c, s in self.rows.values() if p == "wy:player:20455"}
        self.assertEqual(self.people["wy:player:20455"], "Gianluigi Buffon")
        self.assertTrue({("Serie A", "2009/10"), ("Serie A", "2017/18"), ("Ligue 1", "2018/19")} <= buffon)

    def test_one_record_for_emiliano_martinez(self):
        self.assertEqual(self.former["wy:player:7848"], "en:bdf:84032")
        self.assertEqual(self.former["gk:manuel-riemann"], "sc:de:riemann-m")
        self.assertEqual(self.former["sc:es:adrian"], "OP00332")
        self.assertTrue({"gk:manuel-riemann", "sc:es:adrian"}.isdisjoint(self.people))
        self.assertNotIn("wy:player:7848", self.people)
        self.assertIn("en:bdf:84032", self.people)

    def test_each_source_is_allowed_by_itself(self):
        """Without permission the shot stays and loses only the goalkeeper that nobody else gives."""
        policy = json.loads((ROOT / "config/rights/sources_rights.json").read_text(encoding="utf-8"))
        policy = copy.deepcopy(policy)
        for source in policy["sources"]:
            if source["artefactos"][0] in (DECISIONS, ESPN, FOOTY):
                source["operaciones"].update(dict.fromkeys(ROWS, "pendiente"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.json"
            path.write_text(json.dumps(policy), encoding="utf-8")
            self.assertEqual(export_bundle(DB, Path(tmp) / "out", "public-release", ROOT, path)["records_exported"], 12038)
            with (Path(tmp) / "out/attempts.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            for r in rows:
                person, method, *_ = self.rows[r["event_key"]]
                if method in METHODS.values():
                    told = keeper_allowed(self.keepers[r["event_key"]], {TRANSFERMARKT})
                    self.assertEqual((r["keeper_person_id"], r["keeper_method"]), told or ("", "unknown"), r["event_key"])
                else:
                    self.assertEqual(r["keeper_person_id"], person or "", r["event_key"])
            for path in (Path(tmp) / "out").rglob("*.json"):
                if path.name not in ("manifest.json",):
                    text = path.read_text(encoding="utf-8")
                    self.assertNotIn(f'"{ESPN}"', text, path.name)
                    self.assertNotIn(f'"{FOOTY}"', text, path.name)


if __name__ == "__main__":
    unittest.main()
