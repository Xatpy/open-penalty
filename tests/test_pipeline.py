import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from pipeline.__main__ import ROOT, build
from pipeline.reconcile import clock, keeper_for, link, outcome, schoch_matches
from pipeline.sources import digest, fetch

CONFIG = ROOT / "config/laliga-2017-18.json"
RAW = ROOT / "data/raw"


class Rules(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(clock("90+5'"), 95)
        with self.assertRaises(ValueError):
            clock("1")  # Possible shoot-out, not a match minute.

    def test_ambiguous_or_distant_match(self):
        alias = {"X": 1}
        row = (10, "X", "15'", None)
        with self.assertRaises(ValueError):
            link({1: row, 2: row}, alias, 10, 1, 15, 123)
        with self.assertRaises(ValueError):
            link({1: row}, alias, 10, 1, 17, 123)
        with self.assertRaises(ValueError):
            link({1: row}, alias, 10, 2, 15, 123)

    def test_duplicate_match(self):
        game = dict(date="2017-08-20", home="A", away="B", GH=0, GA=0, incident={"incidents":[]})
        with self.assertRaises(ValueError):
            schoch_matches([game, game], {"A": 1, "B": 2})

    def test_no_save_by_default(self):
        self.assertEqual(outcome(False, 1201, None), "not_scored")
        self.assertEqual(outcome(False, 1221, None), "woodwork")
        self.assertEqual(outcome(True, 1201, 77), "goal")

    def test_keeper_substitution_and_red_card(self):
        players = {i: {"role": {"code2": "GK"}} for i in [1, 2]}
        formation = {"lineup": [{"playerId": 1}], "substitutions": [
            {"playerIn": 2, "playerOut": 1, "minute": 63}]}
        self.assertEqual(keeper_for(formation, players, 71, "2H", set(), {}, None)[0], 2)
        self.assertIsNone(keeper_for(formation, players, 71, "2H", {2}, {}, None)[0])

    def test_bad_cache(self):
        with self.assertRaisesRegex(ValueError, "SHA256"):
            fetch(CONFIG, "", "0"*64, True)


@unittest.skipUnless((RAW / 'e.zip').exists(), "Ejecuta python3 -m pipeline primero")
class Pilot(unittest.TestCase):
    def test_rebuild_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "db.sqlite"
            build([CONFIG], output, RAW, True)
            original = digest(output)
            with closing(sqlite3.connect(output)) as db:
                def query(sql):
                    return db.execute(sql).fetchone()
                self.assertEqual(query("SELECT count(*) FROM matches"), (380,))
                self.assertEqual(query("""SELECT count(*), count(DISTINCT id), count(DISTINCT match_id),
                    count(DISTINCT taker_id), count(DISTINCT keeper_id), count(keeper_id),
                    count(keeper_direction) FROM penalties"""), (113,113,100,57,33,113,0))
                self.assertEqual(query("""SELECT sum(outcome='goal'),sum(outcome='save_inferred'),
                    sum(outcome='woodwork'),sum(outcome='off_target') FROM penalties"""), (81,25,4,3))
                self.assertEqual(query("""SELECT count(*),count(next_keeper_event),sum(minute_delta<>0),
                    count(score_increment) FROM evidence"""), (113,106,4,81))
                self.assertEqual(query("""SELECT count(*) FROM attempts WHERE taker_id IN (7908,25445)
                    AND keeper_id=3299"""), (2,))
                self.assertEqual(query("SELECT count(*) FROM review"), (11,))
            build([CONFIG], output, RAW, True)
            self.assertEqual(digest(output), original)
            config = json.loads(CONFIG.read_text())
            config["expected"]["goals"] = 80
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps(config))
            with self.assertRaisesRegex(ValueError, "Revisión"):
                build([bad], output, RAW, True)
            self.assertEqual(digest(output), original)


@unittest.skipUnless((RAW / 'e.zip').exists(), "Ejecuta python3 -m pipeline primero")
class FiveLeagues(unittest.TestCase):
    def test_complete_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "all.sqlite"
            paths = [ROOT / "config" / f"{league}-2017-18.json" for league in
                     ("bundesliga", "laliga", "ligue-1", "premier-league", "serie-a")]
            build(paths, output, RAW, True)
            with closing(sqlite3.connect(output)) as db:
                def query(sql):
                    return db.execute(sql).fetchone()

                self.assertEqual(query("SELECT count(*) FROM matches"), (1826,))
                self.assertEqual(query("""SELECT count(*),count(DISTINCT id),count(DISTINCT match_id),
                    count(keeper_id),count(foot),count(provider_side),count(keeper_direction)
                    FROM penalties"""), (541,541,473,541,541,541,0))
                self.assertEqual(query("""SELECT count(*),count(incident_index),sum(score_increment),
                    count(next_keeper_event),sum(abs(minute_delta)) FROM evidence"""),
                    (541,540,393,505,42))
                self.assertEqual(dict(db.execute("SELECT outcome,count(*) FROM attempts GROUP BY 1")),
                                 {"goal":393, "save_inferred":111, "save_confirmed":2,
                                  "off_target":19, "woodwork":16})
                self.assertEqual(query("SELECT count(*) FROM adjudications"), (5,))
                self.assertEqual(query("""SELECT raw_taker_id,taker_id FROM evidence
                    JOIN attempts ON attempt_id=id WHERE id=224291816"""), (388267,40657))
                self.assertEqual(query("SELECT keeper_id,keeper_method FROM attempts WHERE id=178487325"),
                                 (28232,"emergency+event"))
                self.assertEqual(query("SELECT attempt_id FROM evidence WHERE incident_index IS NULL"),
                                 (190030056,))
                self.assertEqual(query("SELECT foot FROM attempts WHERE id=196253975"), ("left",))
                self.assertEqual(query("SELECT outcome FROM attempts WHERE id=240631365"),
                                 ("save_confirmed",))

    def test_exclusions_are_pinned_to_fixture(self):
        game = dict(date="2018-05-01", home="A", away="B")
        self.assertEqual(schoch_matches([game], {}, {"0":[game["date"], "A", "B"]}), {})
        with self.assertRaises(ValueError):
            schoch_matches([game], {}, {"0":[game["date"], "B", "A"]})
