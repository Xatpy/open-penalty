"""The v2 model shared by the processes of one check run (OPEN_PENALTY_MODEL_CACHE)."""
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from pipeline import export_static


def fake_build(db, root):
    db.execute("CREATE TABLE v2_people(person_id TEXT)")
    db.execute("INSERT INTO v2_people VALUES ('OP1')")
    db.commit()


class ModelCacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder / "config").mkdir()
        (self.folder / "config/a.json").write_text("{}")
        self.db = self.folder / "base.sqlite"
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TABLE sources(filename TEXT)")
            db.commit()
        for name in ("build", "prepare"):
            target = {"build": "build_canonical_v2", "prepare": "prepare_all"}[name]
            p = patch.object(export_static, target, side_effect=fake_build if name == "build" else None)
            setattr(self, name, p.start())
            self.addCleanup(p.stop)

    def people(self, cache):
        env = {"OPEN_PENALTY_MODEL_CACHE": str(self.folder / "cache") if cache else ""}
        with patch.dict(os.environ, env), tempfile.TemporaryDirectory() as tmp:
            with closing(export_static._ensure_v2_connection(self.db, Path(tmp), self.folder)) as db:
                rows = db.execute("SELECT * FROM v2_people").fetchall()
                db.execute("DELETE FROM v2_people")  # what one process changes, the others do not see
                db.commit()
                return rows

    def test_it_is_built_once_and_each_process_gets_its_own_copy(self):
        self.assertEqual([self.people(cache=True) for _ in range(3)], [[("OP1",)]] * 3)
        self.assertEqual(self.build.call_count, 1)
        self.assertEqual(self.prepare.call_count, 2)  # the raw files are checked on every reuse

    def test_another_configuration_or_base_is_another_model(self):
        self.people(cache=True)
        (self.folder / "config/a.json").write_text('{"changed": 1}')
        self.people(cache=True)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("INSERT INTO sources VALUES ('x')")
            db.commit()
        self.people(cache=True)
        self.assertEqual(self.build.call_count, 3)

    def test_without_the_variable_every_call_builds(self):
        self.people(cache=False)
        self.people(cache=False)
        self.assertEqual(self.build.call_count, 2)
        self.assertFalse((self.folder / "cache").exists())


if __name__ == "__main__":
    unittest.main()
