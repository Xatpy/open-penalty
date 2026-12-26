"""The season that the base does not have yet: whole, with the double entry of saves cleaned, and withdrawable."""
import copy
import csv
import json
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

from pipeline.export_static import _ensure_v2_connection, export_bundle
from pipeline.recent import MATCHES, PENALTIES, SOURCE_ID, load_recent
from scripts import build_recent_seasons as script

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/open-penalty.sqlite"


class Rules(unittest.TestCase):
    MATCH = dict(prefix="es:2025/26:1", match="1", home="A", away="B", home_id="10")

    def event(self, kind, player, team="10", minute="90", added="", detail=""):
        return dict(kind=kind, player_id=player, team_id=team, minute=minute, added_minute=added, detail=detail, period="2",
                    sequence="1", event_id=f"{kind}{player}{added}")

    def read(self, *events):
        found = script.read_penalties([self.MATCH], {self.MATCH["prefix"]: events}, {"p": "Taker", "k": "Keeper"}, {"k"})
        return [(p["key"].rsplit(":", 1)[1], p["told"], p["team"], p["minute"], p["outcome"]) for p in found]

    def test_a_save_listed_also_as_the_goalkeepers(self):
        saved = self.event("penalty_saved", "p")
        self.assertEqual(self.read(saved, self.event("penalty_saved", "k", team="20")), [("c90", "Taker", "A", "90", "save_confirmed")])
        # A goalkeeper who takes one and misses is a taker.
        self.assertEqual(self.read(self.event("penalty_saved", "k")), [("c90", "Keeper", "A", "90", "save_confirmed")])

    def test_two_in_the_added_time(self):
        self.assertEqual([r[0] for r in self.read(self.event("penalty_saved", "p", added="5"), self.event("penalty_goal", "p", added="10", detail="penalty"))],
                         ["c90", "c100"])

    def test_a_season_enters_whole(self):
        script.check_season(load_recent(ROOT))
        with self.assertRaises(ValueError):
            script.check_season(load_recent(ROOT)[1:])


@unittest.skipUnless(DB.exists(), "Requiere base local compilada")
class Published(unittest.TestCase):
    def test_the_rows(self):
        with (ROOT / PENALTIES).open(encoding="utf-8", newline="") as f:
            added = {r["event_key"]: r for r in csv.DictReader(f)}
        with tempfile.TemporaryDirectory() as tmp, closing(_ensure_v2_connection(DB, Path(tmp), ROOT)) as db:
            rows = {r[0]: r[1:] for r in db.execute(
                "SELECT event_key, outcome, taker_person_id, keeper_person_id, provider_side FROM v2_attempts_view WHERE season='2025/26'")}
        self.assertEqual({k: v[1] for k, v in rows.items()}, {k: r["person_id"] for k, r in added.items()})
        self.assertEqual(Counter(v[0] for v in rows.values()), {"goal": 426, "save_confirmed": 88, "woodwork": 20, "off_target": 20})
        self.assertTrue(all(v[2] for v in rows.values()))
        self.assertEqual(sum(bool(v[3]) for v in rows.values()), 533)
        self.assertFalse([k for k, v in rows.items() if v[1] == v[2]])

    def test_without_permission_the_season_goes_away(self):
        policy = copy.deepcopy(json.loads((ROOT / "config/rights/sources_rights.json").read_text(encoding="utf-8")))
        source = next(s for s in policy["sources"] if s["id"] == SOURCE_ID)
        source["operaciones"].update(dict.fromkeys(("mostrar_filas", "reexportar", "mostrar_agregados"), "pendiente"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.json"
            path.write_text(json.dumps(policy), encoding="utf-8")
            manifest = export_bundle(DB, Path(tmp) / "out", "public-release", ROOT, path)
            self.assertEqual((manifest["records_exported"], len(manifest["editions"])), (11487, 113))
            people = {p["person_id"]: p["name"] for p in json.loads((Path(tmp) / "out/people_index.json").read_text(encoding="utf-8"))}
            self.assertEqual(manifest["records_excluded_by_rights"], 554)
            self.assertEqual([people[p] for p in ("sc:de:woltemade-n", "sc:it:paz-n")], ["N. Woltemade", "N. Paz"])  # its full names go too
            self.assertNotIn("Woltemade", (Path(tmp) / "out/attempts.csv").read_text(encoding="utf-8").replace("N. Woltemade", ""))
            for file in (Path(tmp) / "out").rglob("*.json"):
                if file.name != "manifest.json":
                    text = file.read_text(encoding="utf-8")
                    self.assertNotIn(MATCHES, text, file.name)
                    self.assertNotIn("2025/26", text, file.name)


if __name__ == "__main__":
    unittest.main()
