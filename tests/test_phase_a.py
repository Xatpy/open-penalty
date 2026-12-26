"""Regression cases for clean checkout, provenance and publishing failures."""
import contextlib
import csv
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from pipeline import canonical, sources
from pipeline.__main__ import main
from pipeline.keeper_pilot import evaluate_holdout
from pipeline.preflight import ROOT, audit_csv, inputs, keeper_documents
from pipeline.public import COMMENTARY_PENALTIES, FIELD_SOURCES, SCHOCH_ID
from pipeline.dictionary import PUBLIC_ATTEMPT_COLUMNS
from pipeline.tournament_penalties import STATSBOMB_CSV
from pipeline.zones import SHOOTOUT_ZONES
from pipeline.release import LEAGUE_ROWS, OPTIONAL_SOURCES, SCHOCH_ROWS, build_public_release, check_collections, restore_release, run_p0_gate
from pipeline.rights import (CURATED, LEAGUE, SPORT, allowed, artifact_map,
                             load_registry, require_release_policy)
from pipeline.sources import digest


class CleanCheckout(unittest.TestCase):
    def test_build_never_replaces_a_database_by_accident(self):
        with tempfile.TemporaryDirectory() as tmp, patch("pipeline.preflight.prepare_all") as prepare:
            output = Path(tmp) / "open-penalty.sqlite"
            output.write_bytes(b"keep")
            for arguments in ([], ["build", "--offline", "--output", str(output)]):
                with self.subTest(arguments=arguments), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    main(arguments)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                canonical.main(["--db", str(canonical.DEFAULT_DB)])
            self.assertEqual(output.read_bytes(), b"keep")
            prepare.assert_not_called()

    def test_a_busy_server_is_asked_again(self):
        def busy(code):
            return urllib.error.HTTPError("https://example.org", code, "", None, None)
        with patch("pipeline.sources.time.sleep") as sleep, patch("urllib.request.urlopen") as server:
            server.side_effect = [busy(503), busy(429), "ok"]
            self.assertEqual(sources.open_url("https://example.org"), "ok")
            self.assertEqual(sleep.call_count, 2)
            for codes in ([404], [503] * 5):  # a missing file is final; so is a server that never recovers
                server.side_effect = [busy(c) for c in codes]
                with self.assertRaises(urllib.error.HTTPError):
                    sources.open_url("https://example.org")

    def test_inventory(self):
        self.assertEqual(len(inputs()), 122)
        self.assertEqual(len(audit_csv()), 46)

    def test_the_licences_page_names_every_source(self):
        page = (ROOT / "LICENCIAS.md").read_text(encoding="utf-8")
        registry = load_registry(ROOT / "config/rights/sources_rights.json")
        self.assertEqual([s["id"] for s in registry["sources"] if f"| `{s['id']}` |" not in page], [])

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
    def test_every_added_source_can_be_withdrawn(self):
        """The site is still published, with less: no row, zone, goalkeeper nor aggregate of what was withdrawn."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, sources_out in (("all", (*OPTIONAL_SOURCES, SHOOTOUT_ZONES, STATSBOMB_CSV)), ("one", (COMMENTARY_PENALTIES,))):
                registry = load_registry()
                mapping = artifact_map(registry)
                for artifact in sources_out:
                    mapping[artifact]["operaciones"].update(dict.fromkeys(("mostrar_filas", "reexportar", "mostrar_agregados"), "denegada"))
                path = folder / f"{name}.json"
                path.write_text(json.dumps(registry))
                build_public_release(out_site_dir=folder / name, out_zip_path=folder / f"{name}.zip", registry_path=path)
                with (folder / name / "data/attempts.csv").open(encoding="utf-8", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                manifest = json.loads((folder / name / "data/manifest.json").read_text())
                counted = sum(r["outcome"] not in ("pass", "annulled_retake", "unknown") for r in rows)
                self.assertEqual(len(rows), {"all": SCHOCH_ROWS, "one": LEAGUE_ROWS - 297}[name])
                self.assertEqual(sum(a["direct_valid"] for a in manifest["historical_aggregates"]), counted)
                self.assertEqual(manifest["records_excluded_by_rights"], LEAGUE_ROWS - len(rows))
                for file in (folder / name / "data").rglob("*.json"):
                    if file.name != "manifest.json":
                        text = file.read_text(encoding="utf-8")
                        self.assertEqual([s for s in sources_out if f'"{s}"' in text], [], file.name)
            with (folder / "all/data/shootouts_all.csv").open(encoding="utf-8", newline="") as stream:
                self.assertEqual(sum(bool(r["provider_side"]) for r in csv.DictReader(stream)), 76)
            with (folder / "all/data/tournament_penalties.csv").open(encoding="utf-8", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 41)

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
            # The contract says what is wrong, and follows the registry it is given.
            (site / "data/secret.csv").unlink()
            meta = json.loads((site / "release_checksums.json").read_text())
            manifest = json.loads((site / "data/manifest.json").read_text())
            self.assertEqual(check_collections(site, manifest, meta), [])
            other = load_registry()
            next(s for s in other["sources"] if s["id"] == SCHOCH_ID)["artefactos"] = ["otro.json"]
            registry = folder / "other.json"
            registry.write_text(json.dumps(other))
            self.assertIn("filas históricas sin evidencia de su base: 10946",
                          "\n".join(check_collections(site, manifest, meta, registry)))
            lines = (site / "data/attempts.csv").read_text(encoding="utf-8").splitlines(keepends=True)
            (site / "data/attempts.csv").write_text("".join(lines[:-1]), encoding="utf-8")
            self.assertIn("filas en attempts.csv: 12040, se esperaba 12041", check_collections(site, manifest, meta))
