import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from pipeline.__main__ import ROOT, build
from pipeline.history import goal_match, inspect_score

RAW = ROOT / "data/raw"


class History(unittest.TestCase):
    def test_partial_and_invalid_scores(self):
        self.assertFalse(inspect_score([], (0, 0)))
        row = dict(team="home", incident_type="Penalty Awarded", home_score="1", away_score="0")
        self.assertFalse(inspect_score([row], (1, 1)))
        with self.assertRaises(ValueError):
            inspect_score([dict(row, team="away")], (1, 0))

    def test_ambiguous_goal(self):
        game = dict(date="2004-01-01", home="a", away="b", GH=2, GA=0)
        row = dict(team="home", player_name="Perez", minute="50'")
        key = (game["date"], "A vs. B 2:0", "A")
        goal = dict(time="49", scoring_player="Pérez")
        goals = {key: [(1, goal)]}
        teams = {"a":"A","b":"B"}
        self.assertEqual(goal_match(goals, game, teams, row), 1)
        goals[key].append((2, dict(goal, time="51")))
        self.assertIsNone(goal_match(goals, game, teams, row))

    @unittest.skipUnless((RAW / 'esp-primera-division.csv').exists(), 'Ejecuta python3 -m pipeline')
    def test_spain(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'history.sqlite'
            build([ROOT/'config/laliga-2017-18.json'], out, RAW, True,
                  ROOT/'config/history/spain.json')
            with closing(sqlite3.connect(out)) as db:
                def query(sql):
                    return db.execute(sql).fetchone()
                self.assertEqual(query("SELECT count(*),sum(matches),sum(records) FROM laliga_summary"),
                                 (25,9500,2392))
                self.assertEqual(query("SELECT count(*),count(DISTINCT event_key) FROM all_records"),
                                 (2392,2392))
                self.assertEqual(query("SELECT count(*),count(DISTINCT club),sum(records) FROM laliga_clubs"),
                                 (500,42,2392))
                self.assertEqual(query("SELECT count(attempt_id),count(keeper_id),count(provider_side),count(goal_row) FROM laliga"),
                                 (113,113,113,92))
                self.assertEqual(query("SELECT sum(unknown),sum(passes),sum(goals_including_inferred),sum(non_goals) FROM laliga_summary"),
                                 (32,1,1941,418))
                self.assertEqual(query("SELECT count(*) FROM es_fixtures WHERE NOT has_events"), (837,))
                self.assertEqual(query("SELECT home FROM es_fixtures WHERE correction_url IS NOT NULL"),
                                 ('Espanyol Barcelona',))
                self.assertEqual(query("""SELECT count(DISTINCT event_key),count(person_id),
                    count(DISTINCT person_id),count(taker_id) FROM laliga"""), (2392,2391,515,113))
                self.assertEqual(query("""SELECT count(*) FROM laliga JOIN es_people USING(person_id)
                    WHERE taker_id IS NOT NULL AND taker_id IS NOT wyscout_id"""), (0,))
                self.assertEqual(query("SELECT sum(records) FROM laliga_takers"), (2391,))
                self.assertEqual(query("SELECT identity_basis,person_id FROM laliga WHERE raw_name='Contra'"),
                                 ('disputed',None))
                self.assertEqual(query("SELECT count(*) FROM laliga WHERE identity_basis='correction'"), (7,))
                self.assertEqual(query("SELECT taker FROM laliga WHERE raw_name='Dealbert'"), ('Tino Costa',))
                for alias in ('Suarez L.', 'Garcia R.', 'Gomez M.', 'Adrian', 'Torres F.', 'Mata J.'):
                    self.assertEqual(db.execute("SELECT count(DISTINCT person_id) FROM laliga WHERE raw_name=?",
                                                (alias,)).fetchone(), (2,))
                self.assertEqual(query("""SELECT count(DISTINCT person_id),count(DISTINCT raw_name)
                    FROM laliga WHERE taker='Xabi Prieto'"""), (1,3))
