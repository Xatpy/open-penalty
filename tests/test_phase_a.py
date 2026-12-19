"""Regression cases for clean checkout, provenance and publishing failures."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.keeper_pilot import evaluate_holdout
from pipeline.preflight import ROOT, audit_csv, inputs, keeper_documents
from pipeline.public import FIELD_SOURCES
from pipeline.export_static import PUBLIC_ATTEMPT_COLUMNS
from pipeline.release import build_public_release, restore_release, run_p0_gate
from pipeline.rights import (CURATED, LEAGUE, SPORT, allowed, artifact_map,
                             load_registry, require_release_policy)
from pipeline.sources import digest


class CleanCheckout(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(inputs()), 122)
        self.assertEqual(len(audit_csv()), 22)
        self.assertEqual(set(PUBLIC_ATTEMPT_COLUMNS), FIELD_SOURCES.keys())

    def test_revoke_each_dependency(self):
        for name in (*LEAGUE, CURATED):
            with self.subTest(name=name):
                registry = load_registry()
                source = artifact_map(registry)[name.split("#")[0]]
                source["operaciones"]["mostrar_filas"] = "denegada"
                with self.assertRaises(PermissionError):
                    require_release_policy(registry)

    def test_projection_is_minimal_and_raw_is_blocked(self):
        mapping = artifact_map(load_registry())
        self.assertTrue(allowed(mapping, [SPORT]))
        self.assertFalse(allowed(mapping, ["players.json"]))
        self.assertTrue(allowed(mapping, ["config/history/outcome_decisions.csv"]))  # decision 2026-12-18
        self.assertFalse(allowed(mapping, ["config/history/outcome_decisions.csv"], ("uso_comercial",)))
        self.assertFalse(allowed(mapping, ["unregistered.csv"]))
        self.assertFalse(allowed(mapping, []))
        mapping["players.json"]["proyecciones"]["sport_v1"]["campos"].append("birthDate")
        self.assertFalse(allowed(mapping, [SPORT]))

    def test_invalid_budget_or_duplicate_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            for change in ({"budget_eur": 1}, {"sources": []}, {"sources": load_registry()["sources"] * 2}):
                path.write_text(json.dumps(load_registry() | change))
                with self.assertRaises(ValueError):
                    load_registry(path)

    def test_independent_wrong_keeper_is_detected(self):
        predictions = [{"event_key": "p1", "keeper_id": "wrong", "status": "inferred_intervals",
                        "input_sources": ["lineup", "substitutions"]}]
        reference = [{"event_key": "p1", "keeper_id": "right", "source": "external_report"}]
        report = evaluate_holdout(predictions, reference)
        self.assertEqual(report["incorrect"], 1)
        self.assertEqual(report["accuracy_on_evaluable_assigned_pct"], 0)
        self.assertIsNone(evaluate_holdout(predictions, [])["accuracy_on_evaluable_assigned_pct"])
        reference[0]["source"] = "lineup"
        with self.assertRaises(ValueError):
            evaluate_holdout(predictions, reference)

    def test_documents_must_match_incidents(self):
        games = [{"date": "2024-01-01", "incident": {"incidents": [
            {"incident_type": "Penalty Awarded", "team": "home"}]}}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "keepers.csv"
            header = "event_key,game_idx,season,local_date,defending_side,keeper_person_id\n"
            valid = "en:2023/24:0:0,0,2023/24,2024-01-01,away,K1\n"
            path.write_text(header + valid)
            self.assertEqual(len(keeper_documents(games, path, "en", "2023/24")), 1)
            for bad in ("", valid * 2, valid.replace("away", "home"), valid.replace("K1", "")):
                path.write_text(header + bad)
                with self.assertRaises(ValueError):
                    keeper_documents(games, path, "en", "2023/24")

    def test_revoked_matches_never_overwrite_an_existing_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            site, archive = folder / "site", folder / "archive.zip"
            site.mkdir()
            (site / "old").write_text("ok")
            archive.write_bytes(b"old")
            registry = load_registry()
            artifact_map(registry)["matches.zip"]["operaciones"]["reexportar"] = "denegada"
            path = folder / "registry.json"
            path.write_text(json.dumps(registry))
            with self.assertRaises(PermissionError):
                build_public_release(out_site_dir=site, out_zip_path=archive, registry_path=path)
            self.assertEqual(archive.read_bytes(), b"old")
            self.assertEqual((site / "old").read_text(), "ok")


@unittest.skipUnless((ROOT / "data/open-penalty.sqlite").exists(), "Requiere snapshot")
class Distribution(unittest.TestCase):
    def test_real_gate_rollback_and_shootouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            site, archive = folder / "site", folder / "archive.zip"
            result = build_public_release(out_site_dir=site, out_zip_path=archive)
            trusted = result["zip_sha256"]
            restore_release(archive, folder / "restored", trusted)
            self.assertTrue(run_p0_gate(folder / "restored")["passed"])
            with self.assertRaises(ValueError):
                restore_release(archive, site, "bad")
            with (site / "data/shootouts_all.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len({r["event_key"] for r in rows}), 1054)
            self.assertTrue(all(r["shootout_id"] for r in rows))
            self.assertEqual(len({r["shootout_id"] for r in rows}), 108)
            old = digest(site / "release_checksums.json")
            with patch("pipeline.release.run_p0_gate", return_value={"passed": False}):
                with self.assertRaises(ValueError):
                    build_public_release(out_site_dir=site, out_zip_path=archive)
            self.assertEqual(digest(archive), trusted)
            self.assertEqual(digest(site / "release_checksums.json"), old)
            (site / "data/secret.csv").write_text("restricted")
            self.assertFalse(run_p0_gate(site)["passed"])
