import argparse
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from . import history, reconcile, sources

ROOT = Path(__file__).resolve().parents[1]


def build(paths, output, raw, offline, history_path=None):
    configs = [json.loads(p.read_text()) for p in paths]
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        snapshot = Path(tmp) / "build.sqlite"
        with closing(sqlite3.connect(snapshot)) as db:
            db.executescript(Path(__file__).with_name("schema.sql").read_text())
            sources.prepare(db, raw, configs, offline)
            players = {p["wyId"]: p for p in json.loads((raw / "players.json").read_text())}
            for path, config in zip(paths, configs):
                counts = reconcile.load(db, raw, config, sources.digest(path), players)
                print(path.stem, counts)
            if history_path:
                history.load(db, raw, history_path, offline)
            db.commit()
            reconcile.require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity")
            reconcile.require(not db.execute("PRAGMA foreign_key_check").fetchall(), "foreign keys")
        snapshot.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rebuild the complete local Open Penalty snapshot")
    parser.add_argument("--offline", action="store_true", help="use only previously verified local files")
    parser.add_argument("--output", type=Path, default=ROOT / "data/open-penalty.sqlite",
                        help="target SQLite path (use a candidate path to avoid overwriting production)")
    args = parser.parse_args()
    paths = sorted((ROOT / "config").glob("*.json"))
    reconcile.require(paths, "sin ediciones configuradas")
    build(paths, args.output, ROOT / "data/raw", args.offline,
          ROOT / "config/history/spain.json")
