import unittest

from pipeline.identities import scope, supporting_goal


class IdentityRules(unittest.TestCase):
    def test_scoped_homonyms_and_collisions(self):
        row = dict(team="A", raw_name="Torres F.", seasons="2005/06 2006/07", person_id="OP00001")
        other = dict(row, team="B", person_id="OP00002")
        rules = scope([row, other])
        self.assertNotEqual(rules["2006/07","A","Torres F."], rules["2006/07","B","Torres F."])
        self.assertNotIn(("2021/22","A","Torres F."), rules)
        with self.assertRaises(ValueError):
            scope([row, dict(other,team="A")])

    def test_no_guess_between_adjacent_goals(self):
        key = ("2022-01-01","FC Barcelona vs. SD Eibar 2:0","FC Barcelona")
        row = dict(time="45+1",scoring_player="Torres")
        goals = {key: [(1,row)]}
        args = (goals,key[0],"FC Barcelona","Eibar","2:0","FC Barcelona",46,"Ferran Torres")
        self.assertEqual(supporting_goal(*args), 1)
        goals[key].append((2,dict(row,time="45+2")))
        self.assertIsNone(supporting_goal(*args))
