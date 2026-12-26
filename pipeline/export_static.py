"""Static partitioned export for local demo and rights-filtered public release (E3/E5: OP-03.04, OP-05.01, OP-05.02 / P01-P04)."""
import argparse
import csv
import fcntl
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from .canonical import build_canonical_v2
from .dictionary import HEADER, PUBLIC_ATTEMPT_COLUMNS, dictionary_rows
from .metrics import compute_metrics, export_filtered_csv
from .rights import EVENTS, SPORT, allowed, artifact_map, load_registry
from .match_keepers import load_match_keepers
from .preflight import prepare_all
from .public import ADDED_METHODS, COMMENTARY_PENALTIES, FIELD_SOURCES, FOOTY_PENALTIES, public_attempts, public_history_attempts, without_withdrawn_keepers, without_withdrawn_zones
from .recent import INITIAL, PENALTIES
from .sources import digest
from .zones import ZONE_SOURCES, load_zones

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data/open-penalty.sqlite"
EXPORT_VERSION = "2026.12.26-v11"

MISS_BIAS_PCT = 90.0
# First season whose commentary covers 95% of the matches or more: from there the misses that Schoch does not
# log come from config/history/commentary_penalties.csv. Before, it covers a part and the season stays flagged.
COMMENTARY_FROM = {"LaLiga": "2008/09", "Premier League": "2008/09", "Bundesliga": "2007/08",
                   "Serie A": "2011/12", "Ligue 1": "2011/12"}
# The same with config/history/penalties_11footy.csv: from there 11footy has 95% or more of the matches, of the
# goals and of the misses that the base does log (figures in plan/ESTADO.md, session 26).
FOOTY_FROM = {"LaLiga": "2006/07", "Premier League": "2003/04", "Bundesliga": "2006/07",
              "Serie A": "2006/07", "Ligue 1": "2006/07"}


def flag_underrecorded_misses(aggregates):
    """Per competition, misses are reliable from the first season after which no season exceeds
    MISS_BIAS_PCT conversion. Earlier seasons are flagged: the source logged (almost) only scored
    penalties there, so their conversion is not comparable. Returns {(competition, season): bool}."""
    flags = {}
    by_comp = defaultdict(list)
    for a in aggregates:
        by_comp[a["competition"]].append(a)
    for comp, items in by_comp.items():
        items.sort(key=lambda a: a["season"])
        reliable_from = len(items)
        for i in range(len(items) - 1, -1, -1):
            if items[i]["conversion_pct"] is not None and items[i]["conversion_pct"] > MISS_BIAS_PCT:
                break
            reliable_from = i
        for i, a in enumerate(items):
            flags[(comp, a["season"])] = i < reliable_from
    return flags


def _model_key(db_path: Path, root: Path) -> str:
    """Everything the v2 model is built from: the base, the configuration (it pins the hash of each raw file) and the code."""
    code = Path(__file__).resolve().parent
    files = [db_path, *sorted(p for p in (root / "config").rglob("*") if p.is_file()),
             *sorted(p for p in code.rglob("*") if p.suffix in (".py", ".sql"))]
    lines = [str(root.resolve())] + [f"{p.resolve()} {digest(p)}" for p in files]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def _cached_model(cache: Path, db_path: Path, root: Path, staged: Path) -> None:
    """Copy the v2 model to staged. Only the first process to ask builds it; the others wait for it."""
    cache.mkdir(parents=True, exist_ok=True)
    model = cache / f"{_model_key(db_path, root)}.sqlite"
    with (cache / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if model.is_file():
            prepare_all(root)  # the raw files are still checked every time
        else:
            _build_model(db_path, staged, root)
            partial = model.with_suffix(".partial")
            shutil.copyfile(staged, partial)
            partial.replace(model)
            return
    shutil.copyfile(model, staged)


def _build_model(db_path: Path, staged: Path, root: Path) -> None:
    with closing(sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)) as src, closing(sqlite3.connect(staged)) as dst:
        src.backup(dst)
        build_canonical_v2(dst, root=root)


def _ensure_v2_connection(db_path: Path, tmp_dir: Path, root: Path) -> sqlite3.Connection:
    """Open db_path; if v2 tables don't exist yet, materialize them in a temporary copy without altering source.

    With OPEN_PENALTY_MODEL_CACHE=folder, that copy comes from a model shared by every process of a check run.
    Publishing never sets it: a release always builds its own model.
    """
    ro = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    has_v2 = ro.execute(
        "SELECT count(*) FROM sqlite_master WHERE type='view' AND name='v2_attempts_view'"
    ).fetchone()[0] > 0
    if has_v2:
        return ro
    ro.close()
    staged = tmp_dir / "v2_staged.sqlite"
    cache = os.environ.get("OPEN_PENALTY_MODEL_CACHE")
    if cache:
        _cached_model(Path(cache), db_path, root, staged)
    else:
        _build_model(db_path, staged, root)
    return sqlite3.connect(staged)


def export_bundle(
    db_path: Path,
    out_dir: Path,
    mode: str = "demo-local",
    root: Path = ROOT,
    registry_path: Path | None = None,
) -> dict:
    """Export partitioned static JSON + CSV + manifest + dictionary for 'demo-local' or 'public-release'."""
    if mode not in ("demo-local", "public-release"):
        raise ValueError(f"Modo inválido: {mode}")
    reg_path = registry_path or (root / "config/rights/sources_rights.json")
    registry = load_registry(reg_path)

    mapping = artifact_map(registry)
    if mode == "public-release" and out_dir.exists() and any(out_dir.iterdir()):
        raise FileExistsError("La exportación pública requiere una carpeta vacía")
    out_dir.mkdir(parents=True, exist_ok=True)
    parts_dir = out_dir / "editions"
    parts_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        with closing(_ensure_v2_connection(db_path, Path(tmp), root)) as db:
            db.row_factory = sqlite3.Row
            all_rows = [dict(r) for r in db.execute(
                "SELECT * FROM v2_attempts_view ORDER BY local_date, fixture_id, period, base_minute, added_minute, ordinal, event_key"
            )]
            # Retired person ids (merged records) so old links keep resolving
            former_ids: dict[str, list[str]] = defaultdict(list)
            for fr in db.execute(
                "SELECT person_id, external_id FROM v2_person_external_ids "
                "WHERE source_system='open_penalty_former_id' ORDER BY external_id"
            ):
                former_ids[fr["person_id"]].append(fr["external_id"])
            display_names = {d["person_id"]: d["display_name"] for d in db.execute(
                "SELECT person_id, display_name FROM v2_people")}
            if mode == "public-release" and not allowed(mapping, [PENALTIES]):  # the full names it gave go away with it
                initials = dict(db.execute("SELECT person_id, external_id FROM v2_person_external_ids WHERE source_system=?", (INITIAL,)))
                display_names |= initials
                for r in all_rows:
                    for role in ("taker", "keeper"):
                        if r[f"{role}_person_id"] in initials:
                            r[role] = initials[r[f"{role}_person_id"]]

            # Fetch field observations per execution for provenance cards & rights filtering
            obs_by_exec: dict[str, list[dict]] = defaultdict(list)
            for ob in db.execute(
                "SELECT execution_id, field_name, source_id, raw_value, normalized_value, perspective, method, evidence_url, status "
                "FROM v2_field_observations WHERE status='active' ORDER BY observation_id"
            ):
                obs_by_exec[ob["execution_id"]].append(dict(ob))

            reviews_by_exec: dict[str, list[dict]] = defaultdict(list)
            for rv in db.execute(
                "SELECT execution_id, severity, category, reason, status FROM v2_review_items WHERE status IN ('open','reopened')"
            ):
                reviews_by_exec[rv["execution_id"]].append(dict(rv))

            fixtures_rows = [dict(r) for r in db.execute("""
                SELECT f.fixture_id, c.name AS competition, ed.edition_id, ed.season, f.local_date,
                       ht.canonical_name AS home, at.canonical_name AS away,
                       f.home_goals, f.away_goals, f.status, f.has_events, f.score_complete, f.correction_url
                FROM v2_fixtures f
                JOIN v2_editions ed ON ed.edition_id=f.edition_id
                JOIN v2_competitions c ON c.competition_id=ed.competition_id
                JOIN v2_teams ht ON ht.team_id=f.home_team_id
                JOIN v2_teams at ON at.team_id=f.away_team_id
                ORDER BY f.local_date, f.fixture_id
            """)]

            # Filter rows according to mode (strict positive allowlist for public-release, P01/P02)
            selected_rows = []
            total_rows = len(all_rows)
            if mode == "public-release":
                all_rows, obs_by_exec = without_withdrawn_zones(all_rows, obs_by_exec, mapping, load_zones(root))
                all_rows, obs_by_exec = without_withdrawn_keepers(all_rows, obs_by_exec, mapping, load_match_keepers(root))
                selected_rows = public_attempts(db, obs_by_exec, mapping, PUBLIC_ATTEMPT_COLUMNS)
                selected_rows += public_history_attempts(all_rows, obs_by_exec, mapping, PUBLIC_ATTEMPT_COLUMNS)
                order = {r["execution_id"]: i for i, r in enumerate(all_rows)}
                selected_rows.sort(key=lambda r: order[r["execution_id"]])
            else:
                for r in all_rows:
                    eid = r["execution_id"]
                    obs_list = obs_by_exec.get(eid, [])
                    demo_row = dict(r)
                    demo_row["evidence"] = [
                        {
                            "field": o["field_name"],
                            "source_id": o["source_id"],
                            "raw_value": o["raw_value"],
                            "method": o["method"],
                            "perspective": o["perspective"],
                            "url": o["evidence_url"],
                        }
                        for o in obs_list
                    ]
                    demo_row["reviews"] = reviews_by_exec.get(eid, [])
                    selected_rows.append(demo_row)

            excluded_by_rights = total_rows - len(selected_rows)

            # Filter fixtures to match selected editions (no leaking restricted fixtures in public-release)
            allowed_editions = {(r["competition"], r["season"]) for r in selected_rows}
            selected_fixtures = [
                f for f in fixtures_rows
                if (f["competition"], f["season"]) in allowed_editions
            ]

            # Build strictly numeric season-level aggregates for editions where mostrar_agregados is permitted (zero row/PII strings, P01/P02 safe)
            agg_by_ed: dict[tuple[str, str], dict] = {}
            blocked_editions = set()
            for r in all_rows:
                eid = r["execution_id"]
                obs_list = obs_by_exec.get(eid, [])
                out_sources = [o["source_id"] for o in obs_list if o["field_name"] == "outcome"]
                if mode == "public-release":
                    deps = [o["source_id"] for o in obs_list if o["field_name"] in ("outcome", "keeper")]
                    if r["season"] == "2017/18":
                        deps.extend(EVENTS)
                    if not out_sources or not allowed(mapping, deps, ("mostrar_agregados",)):
                        blocked_editions.add((r["competition"], r["season"]))
                        continue
                if r.get("is_valid") == 0 or r.get("outcome") in ("pass", "annulled_retake", "unknown"):  # as everywhere: no known result, no denominator
                    continue
                key = (r["competition"], r["season"])
                a = agg_by_ed.setdefault(key, {
                    "competition": r["competition"],
                    "season": r["season"],
                    "direct_valid": 0,
                    "goals": 0,
                    "saves_confirmed": 0,
                    "saves_inferred": 0,
                    "woodwork": 0,
                    "off_target": 0,
                    "not_scored_unclassified": 0,
                    "with_keeper": 0,
                })
                a["direct_valid"] += 1
                out = r.get("outcome")
                if out in ("goal", "goal_inferred"):
                    a["goals"] += 1
                elif out == "save_confirmed":
                    a["saves_confirmed"] += 1
                elif out == "save_inferred":
                    a["saves_inferred"] += 1
                elif out == "woodwork":
                    a["woodwork"] += 1
                elif out == "off_target":
                    a["off_target"] += 1
                elif out in ("not_scored", "not_scored_inferred"):
                    a["not_scored_unclassified"] += 1
                if r.get("keeper_person_id"):
                    a["with_keeper"] += 1
            logged = defaultdict(lambda: [0, 0])  # goals and shots that the base logs
            for r in all_rows:
                if r.get("is_valid") and r["outcome"] not in ("pass", "annulled_retake") and r["outcome_method"] not in ADDED_METHODS:
                    logged[r["competition"], r["season"]][0] += r["outcome"] in ("goal", "goal_inferred")
                    logged[r["competition"], r["season"]][1] += 1
            historical_aggregates = []
            for a in sorted(agg_by_ed.values(), key=lambda x: (x["competition"], x["season"])):
                if (a["competition"], a["season"]) in blocked_editions:
                    continue
                n = a["direct_valid"]
                a["conversion_pct"] = round(100.0 * a["goals"] / n, 1) if n else None
                historical_aggregates.append(a)
            miss_flags = flag_underrecorded_misses([
                {**a, "conversion_pct": 100.0 * logged[a["competition"], a["season"]][0] / n if (n := logged[a["competition"], a["season"]][1]) else None}
                for a in historical_aggregates])
            complete_from = FOOTY_FROM if allowed(mapping, [FOOTY_PENALTIES]) else COMMENTARY_FROM if allowed(
                mapping, [COMMENTARY_PENALTIES, *(s for s, how in ZONE_SOURCES.items() if how == "match_commentary")]) else {}
            for a in historical_aggregates:  # seasons that the added penalties complete
                if a["season"] >= complete_from.get(a["competition"], "9") and (a["conversion_pct"] or 100) <= MISS_BIAS_PCT:
                    miss_flags[a["competition"], a["season"]] = False
            for a in historical_aggregates:
                a["misses_underrecorded"] = miss_flags[(a["competition"], a["season"])]

    for r in selected_rows:
        r["misses_underrecorded"] = int(miss_flags.get((r["competition"], r["season"]), False))

    # Partition attempts by edition_id (so profiles and explorer load only needed partitions)
    by_edition: dict[str, list[dict]] = defaultdict(list)
    for r in selected_rows:
        ed_key = f"{r['competition'].lower().replace(' ', '-')}_{r['season'].replace('/', '-')}"
        by_edition[ed_key].append(r)

    edition_files = {}
    for ed_key, ed_rows in sorted(by_edition.items()):
        p = parts_dir / f"{ed_key}.json"
        p.write_text(json.dumps(ed_rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        edition_files[ed_key] = {
            "path": f"editions/{ed_key}.json",
            "competition": ed_rows[0]["competition"],
            "season": ed_rows[0]["season"],
            "records": len(ed_rows),
            "with_keeper": sum(1 for x in ed_rows if x.get("keeper_person_id")),
            "with_zone": sum(1 for x in ed_rows if x.get("provider_side")),
            "sha256": digest(p),
            "bytes": p.stat().st_size,
        }

    # Build lightweight search indexes for people & clubs
    people_idx: dict[str, dict] = {}
    # Every row carries the name of the person's record. Only when a source is withdrawn may the
    # Wyscout 2017/18 rows fall back to its short name; the index then uses the most frequent one.
    names_seen: dict[str, Counter] = defaultdict(Counter)
    for r in selected_rows:
        ed_key = f"{r['competition'].lower().replace(' ', '-')}_{r['season'].replace('/', '-')}"
        tpid = r.get("taker_person_id")
        if tpid:
            p = people_idx.setdefault(tpid, {
                "person_id": tpid,
                "name": r["taker"],
                "roles": set(),
                "clubs": set(),
                "seasons": set(),
                "editions": set(),
                "taker_records": 0,
                "keeper_records": 0,
            })
            names_seen[tpid][r["taker"]] += 1
            p["roles"].add("taker")
            p["clubs"].add(r["team"])
            p["seasons"].add(r["season"])
            p["editions"].add(ed_key)
            p["taker_records"] += 1

        kpid = r.get("keeper_person_id")
        if kpid:
            p = people_idx.setdefault(kpid, {
                "person_id": kpid,
                "name": r["keeper"],
                "roles": set(),
                "clubs": set(),
                "seasons": set(),
                "editions": set(),
                "taker_records": 0,
                "keeper_records": 0,
            })
            names_seen[kpid][r["keeper"]] += 1
            p["roles"].add("keeper")
            p["clubs"].add(r["defending_team"])
            p["seasons"].add(r["season"])
            p["editions"].add(ed_key)
            p["keeper_records"] += 1

    for pid, p in people_idx.items():
        seen = names_seen[pid]
        p["name"] = (display_names.get(pid) if display_names.get(pid) in seen
                     else max(seen.items(), key=lambda kv: (kv[1], kv[0]))[0])
    people_list = [
        {
            "person_id": p["person_id"],
            "name": p["name"],
            "roles": sorted(p["roles"]),
            "clubs": sorted(p["clubs"]),
            "seasons": sorted(p["seasons"]),
            "editions": sorted(p["editions"]),
            "taker_records": p["taker_records"],
            "keeper_records": p["keeper_records"],
            **({"former_ids": former_ids[p["person_id"]]} if former_ids.get(p["person_id"]) else {}),
        }
        for p in sorted(people_idx.values(), key=lambda x: (-(x["taker_records"] + x["keeper_records"]), x["name"], x["person_id"]))
    ]
    people_path = out_dir / "people_index.json"
    people_path.write_text(json.dumps(people_list, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Clubs & coverage summary
    cov_by_ed: dict[tuple[str, str], dict] = {}
    for f in selected_fixtures:
        k = (f["competition"], f["season"])
        c = cov_by_ed.setdefault(k, {
            "competition": f["competition"],
            "season": f["season"],
            "matches_total": 0,
            "matches_with_events": 0,
            "matches_score_complete": 0,
            "attempts": 0,
            "goals_including_inferred": 0,
            "with_keeper": 0,
            "with_zone": 0,
            "with_keeper_direction": 0,
        })
        c["matches_total"] += 1
        c["matches_with_events"] += int(f["has_events"])
        c["matches_score_complete"] += int(f["score_complete"])
    for r in selected_rows:
        k = (r["competition"], r["season"])
        c = cov_by_ed.setdefault(k, {
            "competition": r["competition"],
            "season": r["season"],
            "matches_total": 0,
            "matches_with_events": 0,
            "matches_score_complete": 0,
            "attempts": 0,
            "goals_including_inferred": 0,
            "with_keeper": 0,
            "with_zone": 0,
            "with_keeper_direction": 0,
        })
        c["attempts"] += 1
        if r["outcome"] in ("goal", "goal_inferred"):
            c["goals_including_inferred"] += 1
        if r.get("keeper_person_id"):
            c["with_keeper"] += 1
        if r.get("provider_side"):
            c["with_zone"] += 1
        if r.get("keeper_direction"):
            c["with_keeper_direction"] += 1

    for k, c in cov_by_ed.items():
        c["misses_underrecorded"] = miss_flags.get(k, False)
    coverage_list = sorted(cov_by_ed.values(), key=lambda x: (x["competition"], x["season"]))
    cov_json_path = out_dir / "coverage.json"
    cov_json_path.write_text(json.dumps(coverage_list, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    cov_csv_path = out_dir / "coverage.csv"
    cov_cols = [
        "competition", "season", "matches_total", "matches_with_events", "matches_score_complete",
        "attempts", "goals_including_inferred", "with_keeper", "with_zone", "with_keeper_direction",
        "misses_underrecorded",
    ]
    cov_csv_path.write_text(export_filtered_csv(coverage_list, cov_cols, spreadsheet_safe=True), encoding="utf-8")

    # Full flat attempts.csv (UTF-8, spreadsheet formula safe, P03)
    attempts_csv_path = out_dir / "attempts.csv"
    attempts_csv_path.write_text(
        export_filtered_csv(selected_rows, PUBLIC_ATTEMPT_COLUMNS, spreadsheet_safe=True),
        encoding="utf-8",
    )

    # Data dictionary CSV (OP-05.02 / P04)
    dict_path = out_dir / "data_dictionary.csv"
    with dict_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(dictionary_rows())

    # Credits & licenses markdown (OP-05.02 / P04)
    credits_lines = [
        f"# Open Penalty · Créditos y licencias ({mode})",
        "",
        f"Versión: `{EXPORT_VERSION}` · Presupuesto de adquisición/servicio: `0 €`",
        "",
    ]
    if mode == "demo-local":
        credits_lines.append("> **Aviso:** Paquete de **demostración local**. Incluye registros de trabajo pendientes de autorización para redistribución masiva (p. ej. David Schoch `ODC-By 1.0` sujeto a confirmación de procedencia previa). **No publicar en Internet sin generar `public-release`.**")
    else:
        credits_lines.append("> **Proyección pública autorizada:** Incluye únicamente registros y evidencias cuyos artefactos cuentan con permiso explícito de publicación y reexportación en `config/rights/sources_rights.json`. Se han excluido automáticamente los registros dependientes de fuentes restringidas o pendientes.")
    credits_lines.append("")
    for src in registry["sources"]:
        ops = src["operaciones"]
        if mode == "public-release" and not allowed(mapping, src["artefactos"]):
            if "players.json" in src["artefactos"] and allowed(mapping, [SPORT]):
                credits_lines.append("- Jugadores, proyección deportiva mínima (ID, nombre corto y rol derivado).")
            elif ops["mostrar_agregados"] == "permitida":
                credits_lines.append("- Solo agregados de temporada, sin registros individuales.")
            else:
                continue
        credits_lines.append(f"- **{src['titular']}** (`{src['id']}`, versión `{src['version']}`): {src['atribucion']} · URL: {src['url']}")
    credits_lines.append("Cambios sobre [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): selección, normalización, cruces, correcciones e inferencias. Las demás fuentes conservan sus condiciones.")
    credits_path = out_dir / "CREDITS_AND_LICENSES.md"
    credits_path.write_text("\n".join(credits_lines) + "\n", encoding="utf-8")

    # Overall aggregate metrics summary (computed strictly over selected_rows -> never leaks excluded rows, P02!)
    overall_metrics = compute_metrics(selected_rows, include_inferred=True, use_provider_side_as_ball_side=True)

    # Final manifest with SHA-256 of every generated file (P04)
    manifest = {
        "version": EXPORT_VERSION,
        "mode": mode,
        "budget_eur": 0,
        "records_exported": len(selected_rows),
        "records_excluded_by_rights": excluded_by_rights,
        "people_count": len(people_list),
        "editions_count": len(edition_files),
        "overall_metrics": overall_metrics,
        "historical_aggregates": historical_aggregates,
        "public_field_sources": FIELD_SOURCES if mode == "public-release" else {},
        "editions": edition_files,
        "files": {
            "people_index.json": {"sha256": digest(people_path), "bytes": people_path.stat().st_size},
            "coverage.json": {"sha256": digest(cov_json_path), "bytes": cov_json_path.stat().st_size},
            "coverage.csv": {"sha256": digest(cov_csv_path), "bytes": cov_csv_path.stat().st_size},
            "attempts.csv": {"sha256": digest(attempts_csv_path), "bytes": attempts_csv_path.stat().st_size},
            "data_dictionary.csv": {"sha256": digest(dict_path), "bytes": dict_path.stat().st_size},
            "CREDITS_AND_LICENSES.md": {"sha256": digest(credits_path), "bytes": credits_path.stat().st_size},
        },
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Exportar paquete estático (demo local o proyección pública autorizada)")
    parser.add_argument("--mode", choices=("demo-local", "public-release"), default="demo-local")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out = args.out or (ROOT / ("web/data/demo" if args.mode == "demo-local" else "dist/public-v1"))
    if args.mode == "public-release":
        # Use the same gate as the full site, including both shootout collections.
        from .release import build_public_release, _promote
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            t = Path(tmp)
            result = build_public_release(args.db, out_site_dir=t / "site", out_zip_path=t / "candidate.zip")
            m = json.loads((t / "site/data/manifest.json").read_text())
            so_summary = {"shootouts_count": result["all_shootouts_count"], "total_kicks": result["all_shootout_kicks"],
                          "tournament_penalties": result["tournament_penalty_kicks"]}
            _promote(t / "site/data", out)
    else:
        from .photos import export_photos
        from .tournaments_shootouts import export_all_shootouts
        from .tournament_penalties import export_tournament_penalties
        if out.resolve().is_relative_to((ROOT / "dist").resolve()):
            parser.error("La demostración local debe quedar fuera de dist/")
        m = export_bundle(args.db, out, mode=args.mode, root=ROOT)
        so_summary = export_all_shootouts(out, raw_dir=ROOT / "data/raw")
        tp_summary = export_tournament_penalties(out, raw_dir=ROOT / "data/raw")
        so_summary["tournament_penalties"] = tp_summary["total_kicks"]
        if (out / "photos").is_dir():
            shutil.rmtree(out / "photos")
        export_photos(out, ROOT)
    print(json.dumps({
        "mode": m["mode"],
        "out": str(out),
        "records_exported": m["records_exported"],
        "records_excluded_by_rights": m["records_excluded_by_rights"],
        "people_count": m["people_count"],
        "editions_count": m["editions_count"],
        "shootouts_count": so_summary["shootouts_count"],
        "shootout_kicks": so_summary["total_kicks"],
        "tournament_penalties": so_summary["tournament_penalties"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
