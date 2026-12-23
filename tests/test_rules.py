"""Rules that decide an outcome, a match list or an identity, on small made-up cases (no cache needed)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from pipeline.release import quarantine_release
from pipeline.v2_build import _decided, _goal_match, _missing_from_goals, _score_complete

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import build_league_people as people  # noqa: E402
from scripts import build_schoch_leagues as leagues  # noqa: E402

NAMES = {"a": "Club A", "b": "Club B"}
GAME = {"date": "2010-01-01", "home": "a", "away": "b", "GH": 2, "GA": 0}


def goals(*rows):
    key = (GAME["date"], "Club A vs. Club B 2:0", "Club A")
    return {key: [(i, {"time": time, "scoring_player": player}) for i, (time, player) in enumerate(rows)]}


def penalty(minute="30'", player="Pérez J.", team="home", **score):
    return {"incident_type": "Penalty Awarded", "minute": minute, "player_name": player, "team": team, **score}


class OutcomeRules(unittest.TestCase):
    def test_goal_match_needs_one_row_with_that_minute_and_name(self):
        for expected, rows in (
            (1, [("10", "Juan Pérez"), ("31", "Juan Pérez")]),      # one minute apart is the same goal
            (None, [("32", "Juan Pérez")]),                         # two minutes is not
            (None, [("30", "Luis Gómez")]),                         # another scorer
            (None, [("30", "Juan Pérez"), ("31", "José Pérez")]),   # two candidates: never guess
            (None, [("?", "Juan Pérez")]),
        ):
            with self.subTest(rows=rows):
                self.assertEqual(_goal_match(goals(*rows), GAME, NAMES, penalty()), expected)

    def test_missing_from_goals_needs_the_full_list(self):
        for expected, rows in (
            (True, [("10", "X"), ("80", "Y")]),
            (False, [("10", "X"), ("30", "Y")]),   # a goal at that minute
            (False, [("10", "X")]),                # one of the two goals is not listed
            (False, [("10", "X"), ("?", "Y")]),    # unreadable minute
        ):
            with self.subTest(rows=rows):
                self.assertEqual(_missing_from_goals(goals(*rows), GAME, NAMES, penalty()), expected)

    def test_score_complete_tolerates_bad_sequences(self):
        first = {"incident_type": "Goal", "team": "home", "home_score": 1, "away_score": 0}
        second = penalty(home_score=2, away_score=0)
        self.assertTrue(_score_complete([first, second], (2, 0)))
        self.assertFalse(_score_complete([first], (2, 0)))
        self.assertFalse(_score_complete([second], (2, 0)))  # jumps from 0-0 to 2-0
        self.assertFalse(_score_complete([], (0, 0)))

    def test_documented_decisions(self):
        self.assertEqual(_decided({"decided_value": "goal_confirmed"}, 1, None), ("goal", "documented_outcome", 1, None))
        self.assertEqual(_decided({"decided_value": "woodwork"}, 1, None), ("woodwork", "documented_outcome", 1, None))
        self.assertEqual(_decided({"decided_value": "annulled_retake"}, 1, None),
                         ("annulled_retake", "documented_outcome", 0, "annulled_retake"))


class CalendarRules(unittest.TestCase):
    clubs = [f"c{i}" for i in range(12)]

    def season(self):
        pairs = [(h, a) for h in self.clubs for a in self.clubs if h != a]
        return [{"date": f"2010-{1 + i // 28:02d}-{1 + i % 28:02d}", "home": h, "away": a} for i, (h, a) in enumerate(pairs)]

    def test_play_offs_are_left_out_and_the_first_meeting_stays(self):
        games = self.season()
        repeated = {"date": "2010-12-01", "home": "c0", "away": "c1"}
        other_division = {"date": "2010-12-02", "home": "c0", "away": "second"}
        core, keep, dropped = leagues.league_games("de", 2010, [repeated, other_division, *games])
        self.assertEqual((core, dropped), (set(self.clubs), [0, 1]))
        self.assertEqual(keep, list(range(2, len(games) + 2)))

    def test_incomplete_seasons_stop_the_generator(self):
        with self.assertRaises(ValueError):
            leagues.league_games("de", 2010, self.season()[:-1])
        # The documented exception must be dropped once it is no longer needed.
        self.assertEqual(len(leagues.league_games("fr", 2019, self.season()[:-1])[1]), 131)
        with self.assertRaises(ValueError):
            leagues.league_games("fr", 2019, self.season())


class IdentityRules(unittest.TestCase):
    def test_short_forms(self):
        self.assertEqual(people.short_forms("angel di maria"), {("di maria", "a"), ("maria", "a")})
        self.assertEqual(people.short_forms("kaka"), set())

    def test_first_names(self):
        for first, full, same in (("max", ["maximilian", "kruse"], True), ("sehrou", ["serhou", "guirassy"], True),
                                  ("timo", ["tobias", "werner"], False), ("james", ["jay", "rodriguez"], False)):
            with self.subTest(first=first):
                self.assertEqual(people.same_first_name(first, full), same)

    def test_only_scorer_needs_a_single_candidate(self):
        squad = {("de", "2014/15", "Augsburg"): {"Tobias Werner": 7}}
        self.assertEqual(people.only_scorer(squad, "de", "2014/15", "Augsburg", "Werner T."), ("Tobias Werner", 7))
        self.assertIsNone(people.only_scorer(squad, "de", "2014/15", "Stuttgart", "Werner T."))
        squad["de", "2014/15", "Augsburg"]["Timo Werner"] = 9
        self.assertIsNone(people.only_scorer(squad, "de", "2014/15", "Augsburg", "Werner T."))


class Quarantine(unittest.TestCase):
    def test_moves_site_and_zip_together_or_not_at_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            site, archive, store = Path(tmp) / "site", Path(tmp) / "release.zip", Path(tmp) / "quarantine"
            site.mkdir()
            (site / "release_checksums.json").write_text(json.dumps({"files": {}}))
            with self.assertRaises(FileNotFoundError):
                quarantine_release(site, archive, store)
            self.assertTrue(site.is_dir())
            archive.write_bytes(b"zip")
            target = quarantine_release(site, archive, store)
            self.assertFalse(site.exists() or archive.exists())
            self.assertEqual((target / "release.zip").read_bytes(), b"zip")
            self.assertTrue((target / "site/release_checksums.json").is_file())


if __name__ == "__main__":
    unittest.main()
