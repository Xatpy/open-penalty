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


def validate_snapshot(path):
    from .canonical import build_canonical_v2
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as src, closing(sqlite3.connect(":memory:")) as candidate:
        src.backup(candidate)
        result = build_canonical_v2(candidate)
        reconcile.require(result["v2_attempts_view"] == (10894, 10894), result)
        reconcile.require(result["v2_laliga_with_keeper"] == 2433 and result["v2_premier_with_keeper"] == 2020, result)
        return result


def main(argv=None):
    from .preflight import prepare_all
    parser = argparse.ArgumentParser(description="Open Penalty · reconstrucción completa a 0 €")
    parser.add_argument("command", choices=("fetch", "build", "validate"))
    parser.add_argument("--offline", action="store_true", help="Solo caché local verificada")
    parser.add_argument("--output", type=Path, default=ROOT / "data/open-penalty.sqlite")
    parser.add_argument("--replace", action="store_true", help="build: sustituye la base si ya existe")
    args = parser.parse_args(argv)
    if args.command == "build" and args.output.exists() and not args.replace:
        parser.error(f"{args.output} ya existe; usa --replace para sustituirla o --output para escribir en otro sitio")
    raw = ROOT / "data/raw"
    report = prepare_all(ROOT, offline=args.offline or args.command == "validate")
    if args.command == "build":
        paths = sorted((ROOT / "config").glob("*.json"))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
            candidate = Path(tmp) / "snapshot.sqlite"
            build(paths, candidate, raw, True, ROOT / "config/history/spain.json")
            report["coverage"] = validate_snapshot(candidate)
            candidate.replace(args.output)
    elif args.command == "validate":
        report["coverage"] = validate_snapshot(args.output)
    if "coverage" in report:
        report["sqlite_sha256"] = sources.digest(args.output)
    reports = ROOT / "data/reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / f"{args.command}_manifest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"command": args.command, "inputs": len(report["inputs"]), "csv": len(report["csv"]),
                      "coverage": report.get("coverage"), "budget_eur": 0}))


if __name__ == "__main__":
    main()
