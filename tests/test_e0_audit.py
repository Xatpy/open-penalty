"""Acceptance tests for E0: I01, I02, I03, I04, I05, I06 and P01."""
import csv
import hashlib
import json
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path

from pipeline.__main__ import ROOT, build
from pipeline.audit import (
    backup_snapshot,
    build_manifest,
    diff_snapshots,
    inventory,
    promote_candidate,
    restore_snapshot,
    validate_candidate,
)
from pipeline.rights import artifact_map, evaluate_publication, load_registry
from pipeline.sources import digest

RAW = ROOT / "data/raw"
REAL_DB = ROOT / "data/open-penalty.sqlite"


def _write_synthetic_pilot(base: Path) -> tuple[Path, Path]:
    """Create a minimal offline synthetic league with 2 keepers, 1 sub, and 4 penalties (I03)."""
    raw = base / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    players = [
        {"wyId": 101, "shortName": "Taker One", "firstName": "Taker", "lastName": "One", "role": {"code2": "FW"}},
        {"wyId": 102, "shortName": "Taker Two", "firstName": "Taker", "lastName": "Two", "role": {"code2": "MF"}},
        {"wyId": 201, "shortName": "Keeper A", "firstName": "Keeper", "lastName": "A", "role": {"code2": "GK"}},
        {"wyId": 202, "shortName": "Keeper B", "firstName": "Keeper", "lastName": "B", "role": {"code2": "GK"}},
        {"wyId": 301, "shortName": "Keeper Home", "firstName": "Keeper", "lastName": "Home", "role": {"code2": "GK"}},
    ]
    (raw / "players.json").write_text(json.dumps(players), encoding="utf-8")

    tags_csv = (
        "Tag,Label,Description\n"
        "101,Goal,Goal\n"
        "401,Left,Left foot\n"
        "402,Right,Right foot\n"
        "1201,gb,Position: Goal low center\n"
        "1202,gbr,Position: Goal low right\n"
        "1203,gc,Position: Goal center\n"
        "1212,ol,Position: Out low left\n"
        "1217,pl,Position: Post low left\n"
    )
    (raw / "tags2name.csv").write_text(tags_csv, encoding="utf-8")

    matches_data = [
        {
            "wyId": 9001,
            "seasonId": 1,
            "competitionId": 99,
            "dateutc": "2024-09-01 18:00:00",
            "label": "Alpha FC - Beta FC, 2 - 1",
            "teamsData": {
                "10": {
                    "teamId": 10,
                    "side": "home",
                    "score": 2,
                    "formation": {
                        "lineup": [{"playerId": 101}, {"playerId": 102}, {"playerId": 301}],
                        "substitutions": "null",
                    },
                },
                "20": {
                    "teamId": 20,
                    "side": "away",
                    "score": 1,
                    "formation": {
                        "lineup": [{"playerId": 201}],
                        "substitutions": [{"playerIn": 202, "playerOut": 201, "minute": 63}],
                    },
                },
            },
        }
    ]
    # ZipInfo has a fixed date: with the current time, two identical builds could get different hashes.
    with zipfile.ZipFile(raw / "matches.zip", "w") as zf:
        zf.writestr(zipfile.ZipInfo("matches_Synth.json"), json.dumps(matches_data))

    events_data = [
        # Shot 1: minute 20 (1H), goal vs Keeper A (201)
        {"id": 5001, "matchId": 9001, "teamId": 10, "playerId": 101, "eventId": 3, "subEventId": 35,
         "matchPeriod": "1H", "eventSec": 1150.0, "tags": [{"id": 101}, {"id": 402}, {"id": 1202}]},
        {"id": 5002, "matchId": 9001, "teamId": 20, "playerId": 201, "eventId": 9, "subEventId": 91,
         "matchPeriod": "1H", "eventSec": 1152.0, "tags": [{"id": 101}]},
        # Shot 2: minute 50 (2H), save_inferred vs Keeper A (201)
        {"id": 5003, "matchId": 9001, "teamId": 10, "playerId": 102, "eventId": 3, "subEventId": 35,
         "matchPeriod": "2H", "eventSec": 260.0, "tags": [{"id": 401}, {"id": 1201}]},
        {"id": 5004, "matchId": 9001, "teamId": 20, "playerId": 201, "eventId": 9, "subEventId": 91,
         "matchPeriod": "2H", "eventSec": 262.0, "tags": []},
        # Shot 3: minute 71 (2H, after sub at 63), goal vs Keeper B (202)
        {"id": 5005, "matchId": 9001, "teamId": 10, "playerId": 101, "eventId": 3, "subEventId": 35,
         "matchPeriod": "2H", "eventSec": 1520.0, "tags": [{"id": 101}, {"id": 402}, {"id": 1203}]},
        {"id": 5006, "matchId": 9001, "teamId": 20, "playerId": 202, "eventId": 9, "subEventId": 91,
         "matchPeriod": "2H", "eventSec": 1522.0, "tags": [{"id": 101}]},
        # Shot 4: minute 85 (2H), off_target vs Keeper B (202), lineup only (no save event)
        {"id": 5007, "matchId": 9001, "teamId": 10, "playerId": 102, "eventId": 3, "subEventId": 35,
         "matchPeriod": "2H", "eventSec": 2360.0, "tags": [{"id": 401}, {"id": 1212}]},
    ]
    with zipfile.ZipFile(raw / "e.zip", "w") as zf:
        zf.writestr(zipfile.ZipInfo("events_Synth.json"), json.dumps(events_data))

    schoch_data = [
        {
            "date": "2024-09-01",
            "home": "alpha-fc",
            "away": "beta-fc",
            "GH": 2,
            "GA": 1,
            "incident": {
                "incidents": [
                    {"team": "home", "minute": "20'", "incident_type": "Penalty Awarded",
                     "player_name": "One T.", "home_score": "1", "away_score": "0"},
                    {"team": "away", "minute": "40'", "incident_type": "Goal",
                     "player_name": "Away Player", "home_score": "1", "away_score": "1"},
                    {"team": "home", "minute": "50'", "incident_type": "Penalty Awarded",
                     "player_name": "Two T."},
                    {"team": "away", "minute": "63'", "incident_type": "Substitution",
                     "player_out": "Keeper A", "player_in": "Keeper B"},
                    {"team": "home", "minute": "71'", "incident_type": "Penalty Awarded",
                     "player_name": "One T.", "home_score": "2", "away_score": "1"},
                    {"team": "home", "minute": "85'", "incident_type": "Penalty Awarded",
                     "player_name": "Two T."},
                ]
            },
        }
    ]
    schoch_path = raw / "synth_2024.json"
    schoch_path.write_text(json.dumps(schoch_data), encoding="utf-8")

    cfg = {
        "competition": "SynthLiga",
        "season": "2024/25",
        "competition_id": 99,
        "season_id": 1,
        "archive": "Synth",
        "timezone": "Europe/Madrid",
        "schoch": "synth_2024.json",
        "sha256": digest(schoch_path),
        "teams": {"alpha-fc": 10, "beta-fc": 20},
        "takers": {"One T.": 101, "Two T.": 102},
        "expected": {"matches": 1, "attempts": 4, "goals": 2},
    }
    cfg_path = base / "synth.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    return cfg_path, raw


class SyntheticE0Tests(unittest.TestCase):
    """Offline synthetic tests requiring zero network and zero cached provider files (I01-I05, P01)."""

    def _build_synthetic_db(self, tmp_path: Path, db_name="synth.sqlite") -> tuple[Path, Path, Path]:
        from pipeline import sources as src_mod
        cfg_path, raw = _write_synthetic_pilot(tmp_path)
        orig_files = dict(src_mod.FILES)
        src_mod.FILES = {
            "e.zip": ("0", "0", digest(raw / "e.zip")),
            "matches.zip": ("0", "0", digest(raw / "matches.zip")),
            "players.json": ("0", "0", digest(raw / "players.json")),
            "tags2name.csv": ("0", "0", digest(raw / "tags2name.csv")),
        }
        try:
            out = tmp_path / db_name
            build([cfg_path], out, raw, offline=True)
            return out, cfg_path, raw
        finally:
            src_mod.FILES = orig_files

    def test_I01_inventory_detects_cache_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty_raw = Path(tmp) / "empty_raw"
            empty_raw.mkdir()
            inv = inventory(ROOT, Path(tmp) / "missing.sqlite", empty_raw)
            self.assertEqual(inv["cache"]["state"], "empty_no_cache")
            self.assertFalse(inv["database"]["exists"])
            self.assertTrue(inv["environment"]["python_ok"])
            self.assertTrue(inv["environment"]["zoneinfo_madrid"])

            # Corrupt one file in partial cache
            (empty_raw / "players.json").write_text("corrupted", encoding="utf-8")
            inv_corrupt = inventory(ROOT, Path(tmp) / "missing.sqlite", empty_raw)
            self.assertEqual(inv_corrupt["cache"]["state"], "corrupted")
            self.assertEqual(len(inv_corrupt["cache"]["corrupted"]), 1)

    def test_I02_backup_and_restore_without_touching_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            db_path, _, _ = self._build_synthetic_db(t)
            orig_sha = digest(db_path)
            bdir = t / "backup"
            binfo = backup_snapshot(db_path, bdir, root=ROOT)
            self.assertEqual(digest(db_path), orig_sha)

            restored = t / "restored/copy.sqlite"
            rinfo = restore_snapshot(bdir, restored, root=ROOT)
            self.assertTrue(rinfo["integrity_ok"])
            self.assertEqual(rinfo["foreign_key_errors"], 0)
            self.assertTrue(rinfo["logical_tables_match"])
            self.assertEqual(rinfo["logical_fingerprint"], binfo["logical_fingerprint"])
            self.assertEqual(digest(db_path), orig_sha)

    def test_I03_synthetic_end_to_end_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path, _, _ = self._build_synthetic_db(Path(tmp))
            with closing(sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)) as db:
                rows = db.execute(
                    "SELECT id, taker_id, keeper_id, keeper_method, outcome FROM penalties ORDER BY id"
                ).fetchall()
            self.assertEqual(rows, [
                (5001, 101, 201, "lineup+event", "goal"),
                (5003, 102, 201, "lineup+event", "save_inferred"),
                (5005, 101, 202, "lineup+event", "goal"),
                (5007, 102, 202, "lineup", "off_target"),
            ])

    def test_I04_logical_diff_detects_swapped_takers_with_same_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            db1, _, _ = self._build_synthetic_db(t, "db1.sqlite")
            db2, _, _ = self._build_synthetic_db(t, "db2.sqlite")
            self.assertFalse(diff_snapshots(db1, db2)["has_differences"])

            # Swap taker_id between 5001 (101) and 5003 (102) keeping totals identical
            with closing(sqlite3.connect(db2)) as db:
                db.execute("UPDATE attempts SET taker_id=102 WHERE id=5001")
                db.execute("UPDATE attempts SET taker_id=101 WHERE id=5003")
                db.commit()

            diff = diff_snapshots(db1, db2)
            self.assertTrue(diff["has_differences"])
            pen_diff = diff["tables"]["penalties"]
            self.assertEqual(pen_diff["old_count"], pen_diff["new_count"])
            self.assertEqual(pen_diff["modified_count"], 2)
            mod_keys = [m["key"] for m in pen_diff["modified"]]
            self.assertEqual(mod_keys, [5001, 5003])
            self.assertIn("taker_id", pen_diff["modified"][0]["changes"])

    def test_I05_corrupted_candidate_and_failed_build_preserve_healthy_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            prod, cfg_path, raw = self._build_synthetic_db(t, "prod.sqlite")
            prod_sha = digest(prod)

            # Corrupt a copy of the ZIP and try building -> fails cleanly, prod unchanged
            (raw / "e.zip").write_bytes(b"corrupted zip bytes")
            from pipeline import sources as src_mod
            orig_files = dict(src_mod.FILES)
            src_mod.FILES = {
                "e.zip": ("0", "0", "f" * 64),
                "matches.zip": ("0", "0", digest(raw / "matches.zip")),
                "players.json": ("0", "0", digest(raw / "players.json")),
                "tags2name.csv": ("0", "0", digest(raw / "tags2name.csv")),
            }
            try:
                with self.assertRaisesRegex(ValueError, "SHA256"):
                    build([cfg_path], prod, raw, offline=True)
            finally:
                src_mod.FILES = orig_files
            self.assertEqual(digest(prod), prod_sha)

            # Invalid candidate DB cannot be promoted over prod
            bad_cand = t / "bad_candidate.sqlite"
            bad_cand.write_bytes(b"not a sqlite database")
            with self.assertRaises(Exception):
                promote_candidate(bad_cand, prod, backup_dir=t / "bak", root=ROOT)
            self.assertEqual(digest(prod), prod_sha)

            # Valid candidate promotes with backup
            good_cand = t / "good_candidate.sqlite"
            with closing(sqlite3.connect(prod)) as s, closing(sqlite3.connect(good_cand)) as d:
                s.backup(d)
            res = promote_candidate(good_cand, prod, backup_dir=t / "bak", root=ROOT)
            self.assertFalse(res["has_differences"])
            self.assertTrue((t / "bak/manifest.json").exists())

    def test_P01_rights_registry_blocks_pending_and_denied_publication(self):
        reg = load_registry()
        self.assertEqual(reg["budget_eur"], 0)
        # Open artifact allowed
        open_eval = evaluate_publication(["e.zip", "matches.zip", "tags2name.csv"])
        self.assertTrue(open_eval["publishable"])
        # Mixed with pending/restricted artifacts blocked (Schoch rows allowed since 2026-12-18)
        mixed_eval = evaluate_publication(["e.zip", "players.json", "spanien_la-liga-2017-2018.json"])
        self.assertFalse(mixed_eval["publishable"])
        blocked_names = {b["artifact"] for b in mixed_eval["blocked"]}
        self.assertEqual(blocked_names, {"players.json"})
        with tempfile.TemporaryDirectory() as tmp:
            reg_pending = load_registry()
            for src in reg_pending["sources"]:
                if src["id"] == "schoch_football_data_6ba5e7e":
                    src["operaciones"]["mostrar_filas"] = "pendiente"
            path = Path(tmp) / "pending.json"
            path.write_text(json.dumps(reg_pending), encoding="utf-8")
            pending_eval = evaluate_publication(["spanien_la-liga-2017-2018.json"], registry_path=path)
            self.assertFalse(pending_eval["publishable"])
        # Unknown artifact blocked
        unknown_eval = evaluate_publication(["unregistered_source.csv"])
        self.assertFalse(unknown_eval["publishable"])
        self.assertEqual(unknown_eval["blocked"][0]["reason"], "sin_registro_de_derechos")


@unittest.skipUnless((RAW / "e.zip").exists() and (RAW / "esp-primera-division.csv").exists(),
                     "Requiere caché local completa en data/raw")
class RealIntegrationE0Tests(unittest.TestCase):
    """Real data integration tests requiring local cache (I01, I02, I06, P01)."""

    def test_I01_real_environment_intact(self):
        inv = inventory(ROOT, REAL_DB, RAW)
        self.assertEqual(inv["cache"]["state"], "intact")
        self.assertEqual(inv["cache"]["expected_count"], 42)
        self.assertEqual(inv["cache"]["present_count"], 42)
        self.assertTrue(inv["database"]["integrity_ok"])
        self.assertEqual(inv["database"]["foreign_key_errors"], 0)
        self.assertEqual(inv["database"]["all_records"], (2820, 2820))

    def test_I06_combined_five_leagues_and_full_spanish_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            cand = t / "combined.sqlite"
            paths = sorted((ROOT / "config").glob("*.json"))
            build(paths, cand, RAW, offline=True, history_path=ROOT / "config/history/spain.json")
            self.assertTrue(validate_candidate(cand)["ok"])

            with closing(sqlite3.connect(f"{cand.as_uri()}?mode=ro", uri=True)) as db:
                self.assertEqual(db.execute("SELECT count(*), count(DISTINCT id) FROM penalties").fetchone(), (541, 541))
                self.assertEqual(db.execute("SELECT count(*), count(DISTINCT event_key) FROM laliga").fetchone(), (2392, 2392))
                self.assertEqual(db.execute("SELECT count(attempt_id) FROM es_observations").fetchone(), (113,))
                self.assertEqual(db.execute("SELECT count(*), count(DISTINCT event_key) FROM all_records").fetchone(), (2820, 2820))
                self.assertEqual(db.execute("SELECT count(*) FROM sources").fetchone(), (34,))
                db_sources = {r[0] for r in db.execute("SELECT filename FROM sources")}

            # Every source in SQLite must have a rights record (OP-00.05)
            reg_artifacts = set(artifact_map(load_registry()).keys())
            self.assertTrue(db_sources <= reg_artifacts, f"Fuentes sin ficha de derechos: {db_sources - reg_artifacts}")

            # Logical diff against the frozen baseline DB must have zero differences (I04 + I06)
            if REAL_DB.exists():
                diff = diff_snapshots(REAL_DB, cand)
                self.assertFalse(diff["has_differences"], f"Diferencias inesperadas: {diff}")
                # Deterministic manifest logical fingerprint matches too
                m_real = build_manifest(REAL_DB, ROOT)
                m_cand = build_manifest(cand, ROOT)
                self.assertEqual(m_real["logical_fingerprint"], m_cand["logical_fingerprint"])

    def test_I02_real_snapshot_backup_and_restore(self):
        if not REAL_DB.exists():
            self.skipTest("No existe data/open-penalty.sqlite")
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            orig_sha = digest(REAL_DB)
            binfo = backup_snapshot(REAL_DB, t / "backup", ROOT)
            rinfo = restore_snapshot(t / "backup", t / "restored.sqlite", ROOT)
            self.assertEqual(digest(REAL_DB), orig_sha)
            self.assertTrue(rinfo["integrity_ok"])
            self.assertEqual(rinfo["logical_fingerprint"], binfo["logical_fingerprint"])


if __name__ == "__main__":
    unittest.main()
