"""Additive canonical v2 migration, fixture/person reconciliation, and field-level provenance (E2: OP-02.01 to OP-02.08, OP-02.12)."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .public import ADDED_METHODS
from .v2_build import EXPECTED_FIXTURES, EXPECTED_SCHOCH_LEAGUES, ModelBuilder

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data/open-penalty.sqlite"
SCHEMA_V2 = Path(__file__).with_name("schema_v2.sql")


def drop_canonical_v2(db: sqlite3.Connection) -> None:
    """Cleanly remove v2 objects for rollback or idempotent rebuild without touching v1 tables/views (OP-02.12)."""
    for view in ("v2_attempts_view", "v2_review_summary"):
        db.execute(f"DROP VIEW IF EXISTS {view}")
    for table in (
        "v2_review_items",
        "v2_field_observations",
        "v2_legacy_keys",
        "v2_executions",
        "v2_awards",
        "v2_person_external_ids",
        "v2_person_roles",
        "v2_people",
        "v2_fixture_sources",
        "v2_fixtures",
        "v2_team_aliases",
        "v2_teams",
        "v2_editions",
        "v2_competitions",
    ):
        db.execute(f"DROP TABLE IF EXISTS {table}")


def build_canonical_v2(db: sqlite3.Connection, root: Path = ROOT, league_people: bool = True,
                       person_merges: bool = True, match_keepers: bool = True) -> dict:
    """Populate additive v2_* canonical tables from v1 tables + versioned keeper configs (idempotent).

    league_people=False skips config/history/league_takers.csv, league_person_merges.csv and person_names.csv (used by the script that generates it).
    person_merges=False skips config/history/person_merges.csv (used by scripts/build_person_merges.py).
    match_keepers=False skips the goalkeepers of the line-ups (used by scripts/build_match_keepers.py). They need the other two.
    """
    from .preflight import prepare_all, verify_snapshot_inputs
    prepare_all(root)
    verify_snapshot_inputs(db, root)
    drop_canonical_v2(db)
    db.executescript(SCHEMA_V2.read_text(encoding="utf-8"))

    ModelBuilder(db, root, league_people, person_merges, match_keepers and league_people and person_merges).run()
    parity = verify_v1_v2_parity(db)
    if (not parity["parity_ok"] or parity["v2_fixtures"] != EXPECTED_FIXTURES
            or parity["v2_additive_premier"] != 713 or parity["v2_additive_schoch_leagues"] != EXPECTED_SCHOCH_LEAGUES):
        raise ValueError(f"Modelo incompleto: {parity}")
    db.commit()
    return parity


def withdraw_source(db: sqlite3.Connection, source_id: str) -> dict:
    """Withdraw a source's active observations and degrade dependent fields in v2_executions (OP-02.04 / D04)."""
    affected_keepers = db.execute(
        "SELECT DISTINCT execution_id FROM v2_field_observations WHERE source_id=? AND field_name='keeper' AND status='active'",
        (source_id,),
    ).fetchall()
    cur = db.execute(
        "UPDATE v2_field_observations SET status='withdrawn' WHERE source_id=? AND status='active'",
        (source_id,),
    )
    degraded = 0
    for (exec_id,) in affected_keepers:
        remaining = db.execute(
            "SELECT normalized_value, method FROM v2_field_observations WHERE execution_id=? AND field_name='keeper' AND status='active' LIMIT 1",
            (exec_id,),
        ).fetchone()
        if remaining is None:
            db.execute(
                "UPDATE v2_executions SET keeper_person_id=NULL, keeper_role='unknown', keeper_method='unknown', keeper_status='insufficient_source' WHERE execution_id=?",
                (exec_id,),
            )
            degraded += 1
    db.commit()
    return {"source_id": source_id, "observations_withdrawn": cur.rowcount, "keepers_degraded": degraded}


def verify_v1_v2_parity(db: sqlite3.Connection) -> dict:
    """Verify exact 1-to-1 parity between v1 views and v2 canonical tables (OP-02.06)."""
    v1_all = db.execute("SELECT count(*), count(DISTINCT event_key) FROM all_records").fetchone()
    v2_all = db.execute("SELECT count(*), count(DISTINCT event_key) FROM v2_attempts_view").fetchone()
    v1_es = db.execute("SELECT count(*) FROM laliga").fetchone()[0]
    v2_es = db.execute("SELECT count(*) FROM v2_attempts_view WHERE competition='LaLiga' AND NOT event_key GLOB '*:c[0-9]*'").fetchone()[0]
    v2_es_keepers = db.execute(
        "SELECT count(keeper_person_id) FROM v2_attempts_view WHERE competition='LaLiga'"
    ).fetchone()[0]
    v2_premier = db.execute(
        "SELECT count(*) FROM v2_attempts_view WHERE competition='Premier League'"
    ).fetchone()[0]
    v2_premier_keepers = db.execute(
        "SELECT count(keeper_person_id) FROM v2_attempts_view WHERE competition='Premier League'"
    ).fetchone()[0]
    v2_fixtures = db.execute("SELECT count(*) FROM v2_fixtures").fetchone()[0]
    v2_people = db.execute("SELECT count(*) FROM v2_people").fetchone()[0]
    v2_reviews_total = db.execute("SELECT count(*) FROM v2_review_items").fetchone()[0]
    v2_reviews_events = db.execute("SELECT count(DISTINCT execution_id) FROM v2_review_items").fetchone()[0]

    # Exact v1 preservation: all 2,820 v1 all_records exist 1-to-1 in v2; extra rows are strictly additive v2 expansions (en:*)
    missing_in_v2 = db.execute(
        "SELECT count(*) FROM all_records WHERE event_key NOT IN (SELECT event_key FROM v2_attempts_view)"
    ).fetchone()[0]
    extra_in_v2 = db.execute(
        "SELECT count(*) FROM v2_attempts_view WHERE event_key NOT IN (SELECT event_key FROM all_records)"
    ).fetchone()[0]
    additive_en = db.execute(
        "SELECT count(*) FROM v2_attempts_view WHERE event_key LIKE 'en:%' AND season >= '2018/19' AND NOT event_key GLOB '*:c[0-9]*'"
    ).fetchone()[0]
    additive_commentary, additive_events = (
        db.execute("SELECT count(*) FROM v2_attempts_view WHERE event_key GLOB '*:c[0-9]*' AND outcome_method=?", (method,)).fetchone()[0]
        for method in ADDED_METHODS)
    additive_recent = db.execute("SELECT count(*) FROM v2_attempts_view WHERE season >= '2025/26'").fetchone()[0]
    additive_leagues = db.execute(
        "SELECT count(*) FROM v2_attempts_view WHERE substr(event_key,1,3) IN ('en:','de:','it:','fr:') "
        "AND NOT (event_key LIKE 'en:%' AND season >= '2018/19') AND NOT event_key GLOB '*:c[0-9]*'"
    ).fetchone()[0]

    integrity = db.execute("PRAGMA integrity_check").fetchall()
    fk = db.execute("PRAGMA foreign_key_check").fetchall()

    return {
        "parity_ok": (
            v2_all[0] == v2_all[1]
            and v1_all[0] + additive_en + additive_leagues + additive_commentary + additive_events + additive_recent == v2_all[0]
            and v1_es == v2_es
            and missing_in_v2 == 0
            and extra_in_v2 == additive_en + additive_leagues + additive_commentary + additive_events + additive_recent
            and integrity == [("ok",)]
            and len(fk) == 0
        ),
        "v1_all_records": v1_all,
        "v2_attempts_view": v2_all,
        "v1_laliga": v1_es,
        "v2_laliga": v2_es,
        "v2_laliga_with_keeper": v2_es_keepers,
        "v2_premier_total": v2_premier,
        "v2_premier_with_keeper": v2_premier_keepers,
        "v2_additive_premier": additive_en,
        "v2_additive_schoch_leagues": additive_leagues,
        "v2_additive_commentary": additive_commentary,
        "v2_additive_event_list": additive_events,
        "v2_additive_recent_seasons": additive_recent,
        "v2_fixtures": v2_fixtures,
        "v2_people": v2_people,
        "v2_review_items": v2_reviews_total,
        "v2_review_distinct_events": v2_reviews_events,
        "missing_in_v2": missing_in_v2,
        "extra_in_v2": extra_in_v2,
        "integrity_ok": integrity == [("ok",)],
        "foreign_key_errors": len(fk),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Construir y validar el modelo canónico v2 (aditivo)")
    parser.add_argument("--db", type=Path, help="SQLite en la que escribir; sin ella, se construye y valida en memoria")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    if args.db and args.db.resolve() == DEFAULT_DB.resolve() and not args.verify_only:
        parser.error("La base v1 no se modifica; escribe en una copia")
    if args.db is None and not args.verify_only:
        from .__main__ import validate_snapshot
        result = validate_snapshot(DEFAULT_DB)
    else:
        with closing(sqlite3.connect(args.db or f"{DEFAULT_DB.as_uri()}?mode=ro", uri=args.db is None)) as db:
            result = verify_v1_v2_parity(db) if args.verify_only else build_canonical_v2(db, ROOT)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
