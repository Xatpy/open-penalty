"""Audit, manifest, backup/restore, logical diff, and controlled promotion (E0)."""
import argparse
import hashlib
import json
import platform
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from zoneinfo import available_timezones

from .sources import digest

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data/open-penalty.sqlite"
DEFAULT_RAW = ROOT / "data/raw"
SCHEMA_VERSION = "v1"

# Logical tables/views compared by stable primary key for deterministic diffs (I04).
LOGICAL_TABLES = (
    ("sources", ("filename",)),
    ("editions", ("id",)),
    ("teams", ("id",)),
    ("players", ("id",)),
    ("matches", ("id",)),
    ("zones", ("tag",)),
    ("attempts", ("id",)),
    ("evidence", ("attempt_id",)),
    ("adjudications", ("attempt_id",)),
    ("es_seasons", ("season",)),
    ("es_fixtures", ("season", "game_idx")),
    ("es_observations", ("season", "game_idx", "incident_idx")),
    ("identity_inputs", ("filename",)),
    ("es_people", ("person_id",)),
    ("es_attributions", ("season", "game_idx", "incident_idx")),
    ("penalties", ("id",)),
    ("laliga", ("event_key",)),
    ("all_records", ("event_key",)),
)


def _open_ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def tree_hashes(root: Path, rel_dirs=("pipeline", "config")) -> dict[str, str]:
    result = {}
    for rel in rel_dirs:
        base = root / rel
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith("."):
                result[p.relative_to(root).as_posix()] = digest(p)
    return result


def table_logical_digest(db: sqlite3.Connection, table: str, key_cols: tuple[str, ...]) -> dict:
    order_by = ", ".join(f'"{c}"' for c in key_cols)
    cur = db.execute(f'SELECT * FROM "{table}" ORDER BY {order_by}')
    cols = [d[0] for d in cur.description]
    h = hashlib.sha256()
    h.update(json.dumps(cols, ensure_ascii=False).encode("utf-8"))
    count = 0
    for row in cur:
        count += 1
        h.update(b"\n")
        h.update(json.dumps(list(row), ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return {"rows": count, "columns": cols, "sha256": h.hexdigest()}


def build_manifest(db_path: Path, root: Path = ROOT) -> dict:
    """Build a deterministic manifest (no wall-clock timestamps inside the hashable payload)."""
    with closing(_open_ro(db_path)) as db:
        integrity = db.execute("PRAGMA integrity_check").fetchall()
        fk_errors = db.execute("PRAGMA foreign_key_check").fetchall()
        existing_objects = {
            r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
            )
        }
        tables = {}
        for name, keys in LOGICAL_TABLES:
            if name in existing_objects:
                tables[name] = table_logical_digest(db, name, keys)
        sources_rows = [
            {"filename": r[0], "license": r[1], "sha256": r[2]}
            for r in db.execute("SELECT filename, license, sha256 FROM sources ORDER BY filename")
        ] if "sources" in existing_objects else []
        identity_rows = [
            {"filename": r[0], "sha256": r[1]}
            for r in db.execute("SELECT filename, sha256 FROM identity_inputs ORDER BY filename")
        ] if "identity_inputs" in existing_objects else []

    payload = {
        "schema_version": SCHEMA_VERSION,
        "code_and_config_sha256": tree_hashes(root),
        "sources": sources_rows,
        "identity_inputs": identity_rows,
        "integrity_ok": integrity == [("ok",)],
        "foreign_key_errors": len(fk_errors),
        "tables": tables,
    }
    logical_fingerprint = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {
        "logical_fingerprint": logical_fingerprint,
        "sqlite_file_sha256": digest(db_path),
        "sqlite_file_bytes": db_path.stat().st_size,
        "environment": {
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "platform": platform.platform(),
            "zoneinfo_madrid": "Europe/Madrid" in available_timezones(),
        },
        **payload,
    }


def inventory(root: Path = ROOT, db_path: Path = DEFAULT_DB, raw_dir: Path = DEFAULT_RAW) -> dict:
    """Inspect repository, Python/SQLite environment, cache state, and snapshot health (I01)."""
    config_files = sorted((root / "config").glob("*.json")) if (root / "config").exists() else []
    history_cfg = root / "config/history/spain.json"
    expected_raw: dict[str, str] = {}

    from . import sources as src_mod
    for fname, (_, _, sha) in src_mod.FILES.items():
        expected_raw[fname] = sha
    for cfg_path in config_files:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        expected_raw[cfg["schoch"]] = cfg["sha256"]
    for history_path in (history_cfg, root / "config/history/england.json"):
        if not history_path.exists():
            continue
        hcfg = json.loads(history_path.read_text(encoding="utf-8"))
        expected_raw[hcfg["goals"]["schoch"]] = hcfg["goals"]["sha256"]
        for s in hcfg["seasons"]:
            expected_raw[s["schoch"]] = s["sha256"]

    present, missing, corrupted, extra = [], [], [], []
    if raw_dir.exists():
        raw_names = {p.name for p in raw_dir.iterdir() if p.is_file()}
        extra = sorted(raw_names - set(expected_raw))
    for fname, sha in sorted(expected_raw.items()):
        p = raw_dir / fname
        if not p.exists():
            missing.append(fname)
        elif digest(p) != sha:
            corrupted.append({"filename": fname, "expected": sha, "actual": digest(p)})
        else:
            present.append(fname)

    if not missing and not corrupted:
        cache_state = "intact"
    elif not present and not corrupted:
        cache_state = "empty_no_cache"
    elif corrupted:
        cache_state = "corrupted"
    else:
        cache_state = "partial_missing_sources"

    db_info = {"exists": db_path.exists()}
    if db_path.exists():
        with closing(_open_ro(db_path)) as db:
            db_info.update({
                "bytes": db_path.stat().st_size,
                "sha256": digest(db_path),
                "integrity_ok": db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
                "foreign_key_errors": len(db.execute("PRAGMA foreign_key_check").fetchall()),
                "all_records": db.execute("SELECT count(*), count(DISTINCT event_key) FROM all_records").fetchone(),
                "laliga": db.execute(
                    "SELECT count(*), count(person_id), count(DISTINCT person_id), count(keeper_id), count(keeper_direction) FROM laliga"
                ).fetchone(),
                "penalties": db.execute("SELECT count(*), count(DISTINCT id) FROM penalties").fetchone(),
                "sources_count": db.execute("SELECT count(*) FROM sources").fetchone()[0],
            })

    return {
        "root": str(root.resolve()),
        "git_present": (root / ".git").exists(),
        "environment": {
            "python": platform.python_version(),
            "python_ok": sys.version_info >= (3, 11),
            "sqlite": sqlite3.sqlite_version,
            "platform": platform.platform(),
            "zoneinfo_madrid": "Europe/Madrid" in available_timezones(),
        },
        "cache": {
            "state": cache_state,
            "expected_count": len(expected_raw),
            "present_count": len(present),
            "missing": missing,
            "corrupted": corrupted,
            "extra": extra,
        },
        "config_editions": [p.name for p in config_files],
        "history_config_present": history_cfg.exists(),
        "database": db_info,
    }


def backup_snapshot(db_path: Path, backup_dir: Path, root: Path = ROOT) -> dict:
    """Create a consistent SQLite backup plus deterministic manifest without altering the source (I02)."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    dest_db = backup_dir / db_path.name
    with closing(_open_ro(db_path)) as src, closing(sqlite3.connect(dest_db)) as dst:
        src.backup(dst)
    manifest = build_manifest(dest_db, root=root)
    manifest_path = backup_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"db": str(dest_db), "manifest": str(manifest_path), "logical_fingerprint": manifest["logical_fingerprint"]}


def restore_snapshot(backup_dir: Path, target_db: Path, root: Path = ROOT) -> dict:
    """Restore a backed-up snapshot to target_db and verify integrity and logical fingerprint (I02)."""
    manifest_path = backup_dir / "manifest.json"
    expected = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidates = [p for p in backup_dir.glob("*.sqlite") if p.is_file()]
    if len(candidates) != 1:
        raise ValueError(f"Se esperaba exactamente un archivo .sqlite en {backup_dir}, encontrados: {candidates}")
    src_db = candidates[0]
    if digest(src_db) != expected["sqlite_file_sha256"]:
        raise ValueError(f"SHA-256 corrupto en copia de seguridad: {src_db}")

    target_db.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target_db.parent) as tmp:
        staged = Path(tmp) / target_db.name
        with closing(_open_ro(src_db)) as src, closing(sqlite3.connect(staged)) as dst:
            src.backup(dst)
        actual = build_manifest(staged, root=root)
        if not actual["integrity_ok"] or actual["foreign_key_errors"] != 0:
            raise ValueError("La copia restaurada falló integridad o claves foráneas")
        if actual["tables"] != expected["tables"]:
            raise ValueError("El contenido lógico restaurado no coincide con el manifiesto")
        staged.replace(target_db)
    return {
        "restored_to": str(target_db),
        "integrity_ok": actual["integrity_ok"],
        "foreign_key_errors": actual["foreign_key_errors"],
        "logical_tables_match": True,
        "logical_fingerprint": actual["logical_fingerprint"],
    }


def _load_keyed_rows(db: sqlite3.Connection, table: str, key_cols: tuple[str, ...]) -> tuple[list[str], dict[tuple, dict]]:
    order_by = ", ".join(f'"{c}"' for c in key_cols)
    cur = db.execute(f'SELECT * FROM "{table}" ORDER BY {order_by}')
    cols = [d[0] for d in cur.description]
    key_idx = [cols.index(k) for k in key_cols]
    rows = {}
    for raw in cur:
        key = tuple(raw[i] for i in key_idx)
        rows[key] = dict(zip(cols, raw))
    return cols, rows


def diff_snapshots(old_db: Path, new_db: Path, tables=LOGICAL_TABLES) -> dict:
    """Compare two SQLite snapshots by stable primary key and column (I04)."""
    report = {"old": str(old_db), "new": str(new_db), "has_differences": False, "tables": {}}
    with closing(_open_ro(old_db)) as db_old, closing(_open_ro(new_db)) as db_new:
        old_objs = {r[0] for r in db_old.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        new_objs = {r[0] for r in db_new.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        for table, key_cols in tables:
            if table not in old_objs and table not in new_objs:
                continue
            if table not in old_objs or table not in new_objs:
                report["has_differences"] = True
                report["tables"][table] = {
                    "status": "added_table" if table not in old_objs else "removed_table"
                }
                continue
            old_cols, old_rows = _load_keyed_rows(db_old, table, key_cols)
            new_cols, new_rows = _load_keyed_rows(db_new, table, key_cols)
            old_keys = set(old_rows)
            new_keys = set(new_rows)
            added = sorted(new_keys - old_keys)
            removed = sorted(old_keys - new_keys)
            modified = []
            common_cols = [c for c in old_cols if c in new_cols]
            for k in sorted(old_keys & new_keys):
                r_old, r_new = old_rows[k], new_rows[k]
                changes = {
                    c: {"old": r_old[c], "new": r_new[c]}
                    for c in common_cols
                    if r_old[c] != r_new[c]
                }
                if changes:
                    key_repr = k[0] if len(k) == 1 else list(k)
                    modified.append({"key": key_repr, "changes": changes})
            col_diff = old_cols != new_cols
            if added or removed or modified or col_diff:
                report["has_differences"] = True
                report["tables"][table] = {
                    "old_count": len(old_rows),
                    "new_count": len(new_rows),
                    "columns_changed": col_diff,
                    "added_count": len(added),
                    "removed_count": len(removed),
                    "modified_count": len(modified),
                    "added_keys": [k[0] if len(k) == 1 else list(k) for k in added[:50]],
                    "removed_keys": [k[0] if len(k) == 1 else list(k) for k in removed[:50]],
                    "modified": modified[:100],
                }
    return report


def validate_candidate(candidate_db: Path) -> dict:
    """Run structural integrity and uniqueness checks on a candidate SQLite snapshot."""
    with closing(_open_ro(candidate_db)) as db:
        integrity = db.execute("PRAGMA integrity_check").fetchall()
        fk = db.execute("PRAGMA foreign_key_check").fetchall()
        errors = []
        if integrity != [("ok",)]:
            errors.append(f"integrity_check failed: {integrity}")
        if fk:
            errors.append(f"foreign_key_check failed: {len(fk)} violations")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        if "all_records" in tables:
            total, distinct = db.execute("SELECT count(*), count(DISTINCT event_key) FROM all_records").fetchone()
            if total != distinct:
                errors.append(f"duplicate event_key in all_records: {total} vs {distinct}")
        if "penalties" in tables:
            pt, pd = db.execute("SELECT count(*), count(DISTINCT id) FROM penalties").fetchone()
            if pt != pd:
                errors.append(f"duplicate id in penalties: {pt} vs {pd}")
        return {"ok": not errors, "errors": errors}


def promote_candidate(candidate_db: Path, target_db: Path, backup_dir: Path | None = None, root: Path = ROOT) -> dict:
    """Validate candidate, optionally back up current target, and atomically promote (I05)."""
    validation = validate_candidate(candidate_db)
    if not validation["ok"]:
        raise ValueError(f"Candidato inválido: {validation['errors']}")

    backup_info = None
    diff_info = None
    if target_db.exists():
        diff_info = diff_snapshots(target_db, candidate_db)
        if backup_dir is not None:
            backup_info = backup_snapshot(target_db, backup_dir, root=root)

    target_db.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target_db.parent) as tmp:
        staged = Path(tmp) / target_db.name
        with closing(_open_ro(candidate_db)) as src, closing(sqlite3.connect(staged)) as dst:
            src.backup(dst)
        post = validate_candidate(staged)
        if not post["ok"]:
            raise ValueError(f"Error tras staging: {post['errors']}")
        staged.replace(target_db)

    return {
        "promoted": str(target_db),
        "backup": backup_info,
        "has_differences": diff_info["has_differences"] if diff_info else None,
        "tables_changed": sorted(diff_info["tables"].keys()) if diff_info else [],
    }


def main():
    parser = argparse.ArgumentParser(description="Auditoría, manifiesto, respaldo y comparación de Open Penalty")
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Inventariar entorno, caché, configuración y base SQLite")
    p_doc.add_argument("--db", type=Path, default=DEFAULT_DB)
    p_doc.add_argument("--raw", type=Path, default=DEFAULT_RAW)

    p_man = sub.add_parser("manifest", help="Generar manifiesto determinista de la instantánea")
    p_man.add_argument("--db", type=Path, default=DEFAULT_DB)
    p_man.add_argument("--out", type=Path, default=None)

    p_bak = sub.add_parser("backup", help="Crear copia coherente de SQLite y manifiesto")
    p_bak.add_argument("dest", type=Path)
    p_bak.add_argument("--db", type=Path, default=DEFAULT_DB)

    p_res = sub.add_parser("restore", help="Restaurar y verificar una copia en un archivo destino")
    p_res.add_argument("backup_dir", type=Path)
    p_res.add_argument("target_db", type=Path)

    p_diff = sub.add_parser("diff", help="Comparar contenido lógico entre dos instantáneas SQLite")
    p_diff.add_argument("old_db", type=Path)
    p_diff.add_argument("new_db", type=Path)

    p_val = sub.add_parser("validate", help="Validar integridad estructural de una instantánea candidata")
    p_val.add_argument("candidate_db", type=Path)

    p_pro = sub.add_parser("promote", help="Promocionar instantánea candidata validada con respaldo previo")
    p_pro.add_argument("candidate_db", type=Path)
    p_pro.add_argument("--target", type=Path, default=DEFAULT_DB)
    p_pro.add_argument("--backup-dir", type=Path, default=None)

    args = parser.parse_args()
    if args.command == "doctor":
        out = inventory(ROOT, args.db, args.raw)
    elif args.command == "manifest":
        out = build_manifest(args.db, ROOT)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif args.command == "backup":
        out = backup_snapshot(args.db, args.dest, ROOT)
    elif args.command == "restore":
        out = restore_snapshot(args.backup_dir, args.target_db, ROOT)
    elif args.command == "diff":
        out = diff_snapshots(args.old_db, args.new_db)
    elif args.command == "validate":
        out = validate_candidate(args.candidate_db)
        if not out["ok"]:
            print(json.dumps(out, indent=2, ensure_ascii=False))
            sys.exit(1)
    elif args.command == "promote":
        out = promote_candidate(args.candidate_db, args.target, args.backup_dir, ROOT)
    else:
        raise ValueError(args.command)

    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
