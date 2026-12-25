"""The penalties that only 11footy tells: what they are, what they complete and their withdrawal."""
import copy
import csv
import json
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

from pipeline.export_static import _ensure_v2_connection, export_bundle
from pipeline.public import COMMENTARY_PENALTIES, FOOTY_PENALTIES
from scripts import build_11footy_penalties as script

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/open-penalty.sqlite"


class Rules(unittest.TestCase):
    MATCH = dict(goals=[("home", 40, "Suarez L.")])

    def ours(self, minute, outcome, team="A", taker="Luis Suárez"):
        return dict(base_minute=minute, outcome=outcome, team=team, taker=taker)

    def problem(self, minute, scored, rows=(), told=None, player="Luis Suárez"):
        return script.problem(minute, player, "A", "home", scored, self.MATCH, list(rows), told)

    def test_when_a_penalty_is_new(self):
        self.assertEqual(self.problem(70, False), "")
        self.assertEqual(self.problem(41, True), "")
        self.assertEqual(self.problem(70, True), "gol que Schoch no tiene")
        self.assertEqual(self.problem(70, False, player=""), "sin nombre")
        self.assertEqual(self.problem(70, False, [self.ours(62, "save_confirmed")]), "ya está en el archivo")
        self.assertEqual(self.problem(70, False, [self.ours(71, "not_scored_inferred", taker="Otro")]), "ya está en el archivo")

    def test_another_result_nearby(self):
        goal = self.ours(76, "goal_inferred")
        saved = dict(minute=75, player="Luis Suárez", outcome="save_confirmed")
        self.assertEqual(self.problem(75, False, [goal], [saved]), "podría ser otro nuestro")
        # 11footy lists both: two penalties, as Charlie Adam's at Tottenham in 2010/11
        self.assertEqual(self.problem(75, False, [goal], [saved, dict(saved, minute=76, outcome="goal")]), "")


@unittest.skipUnless(DB.exists(), "Requiere base local compilada")
class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / FOOTY_PENALTIES).open(encoding="utf-8", newline="") as f:
            cls.added = {r["event_key"]: r for r in csv.DictReader(f)}

    def test_the_rows(self):
        with tempfile.TemporaryDirectory() as tmp, closing(_ensure_v2_connection(DB, Path(tmp), ROOT)) as db:
            rows = {r[0]: r[1:] for r in db.execute(
                "SELECT event_key, outcome, taker_person_id, keeper_person_id FROM v2_attempts_view WHERE outcome_method='event_list_only'")}
        self.assertEqual({k: v[:2] for k, v in rows.items()}, {k: (r["outcome"], r["person_id"]) for k, r in self.added.items()})
        self.assertEqual(Counter(v[0] for v in rows.values()), {"save_confirmed": 282, "goal": 218, "off_target": 57, "woodwork": 33})
        with (ROOT / COMMENTARY_PENALTIES).open(encoding="utf-8", newline="") as f:
            self.assertFalse(self.added.keys() & {r["event_key"] for r in csv.DictReader(f)})
        self.assertEqual(self.added["en:2010/11:25:c75"]["person_id"],
                         next(r["person_id"] for r in self.added.values() if r["source_player"] == "Charlie Adam"))
        # The goalkeeper of Las Palmas who took its penalties is one record, in goal and on the spot.
        self.assertEqual(self.added["es:2001/02:112:c10"]["person_id"], "OP00023")
        self.assertEqual(rows["es:2001/02:112:c90"][2], "OP00023")

    def test_without_permission_they_go_away(self):
        policy = copy.deepcopy(json.loads((ROOT / "config/rights/sources_rights.json").read_text(encoding="utf-8")))
        source = next(s for s in policy["sources"] if s["artefactos"] == [FOOTY_PENALTIES])
        source["operaciones"].update(dict.fromkeys(("mostrar_filas", "reexportar", "mostrar_agregados"), "pendiente"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.json"
            path.write_text(json.dumps(policy), encoding="utf-8")
            manifest = export_bundle(DB, Path(tmp) / "out", "public-release", ROOT, path)
            self.assertEqual(manifest["records_exported"], 11448)
            self.assertEqual(sum(a["misses_underrecorded"] for a in manifest["historical_aggregates"]), 31)
            for file in (Path(tmp) / "out").rglob("*.json"):
                if file.name != "manifest.json":
                    self.assertNotIn(FOOTY_PENALTIES, file.read_text(encoding="utf-8"), file.name)


if __name__ == "__main__":
    unittest.main()
