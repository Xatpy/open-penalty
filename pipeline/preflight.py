"""Reproducible inventory of the complete local corpus, including v2 inputs."""
import csv
import json
from pathlib import Path
from urllib.parse import urlsplit

from . import sources
from .rights import artifact_map, load_registry

ROOT = Path(__file__).resolve().parents[1]


def inputs(root=ROOT):
    files = {name: (sources.FIG + fid, sha) for name, (fid, _, sha) in sources.FILES.items()}
    for country, start in (("spain", 2000), ("england", 2018)):
        cfg = json.loads((root / f"config/history/{country}.json").read_text())
        if [s["year"] for s in cfg["seasons"]] != list(range(start, 2025)):
            raise ValueError(f"Cobertura incompleta: {country}")
        for spec in (cfg["goals"], *cfg["seasons"]):
            add_source(files, spec)
    for path in sorted((root / "config").glob("*.json")):
        add_source(files, json.loads(path.read_text()))
    for league in json.loads((root / "config/history/leagues.json").read_text())["leagues"]:
        for spec in (league["goals"], *league["seasons"]):
            add_source(files, spec)
    if len(files) != 122:
        raise ValueError("Se esperaban 122 fuentes")
    return files


def add_source(files, spec):
    name = spec["schoch"]
    if Path(name).name != name or not name.endswith((".json", ".csv")):
        raise ValueError(name)
    prefix = sources.SCHOCH if name.endswith(".json") else sources.SCHOCH_ROOT + "goals_time/"
    entry = (prefix + name, spec["sha256"])
    if files.setdefault(name, entry) != entry:
        raise ValueError(f"Hash en conflicto: {name}")


def audit_csv(root=ROOT):
    history = root / "config/history"
    artifacts = artifact_map(load_registry(root / "config/rights/sources_rights.json"))
    required = {a for a in artifacts if a.startswith("config/history/") and a.endswith(".csv")}
    actual = {p.relative_to(root).as_posix() for p in history.glob("*.csv")}
    if actual != required:
        raise ValueError(f"CSV ausentes o sin registrar: {actual ^ required}")
    if len(actual) != 43:
        raise ValueError("Se esperaban 43 CSV históricos")
    report = {}
    for rel in sorted(actual):
        path = root / rel
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            rows = list(reader)
            headers = reader.fieldnames or []
        if not rows or len(set(headers)) != len(headers):
            raise ValueError(rel)
        keys, hosts = set(), set()
        for row in rows:
            if None in row or None in row.values():
                raise ValueError(f"Columnas inválidas: {rel}")
            key = row.get("event_key") or row.get("former_id") or row.get("person_id")
            if path.name == "aliases.csv":
                key = tuple(row.values())
            if key and path.name == "outcome_decisions.csv":  # the taker and the outcome of one penalty
                key = key, row["field_name"]
            if not key or key in keys:
                raise ValueError(f"Clave vacía o duplicada: {rel} {key}")
            keys.add(key)
            for col in ("starter_evidence_url", "evidence_url", "url"):
                if col in row:
                    url = urlsplit(row[col])
                    if url.scheme not in ("http", "https") or not url.hostname:
                        raise ValueError(f"Referencia inválida: {rel} {key}")
                    hosts.add(url.hostname)
            if "keeper_person_id" in row and not row["keeper_person_id"]:
                raise ValueError(f"Portero ausente: {key}")
        report[rel] = dict(rows=len(rows), sha256=sources.digest(path), hosts=sorted(hosts),
                           source=artifacts[rel]["id"])
    return report


def prepare_all(root=ROOT, offline=True, raw=None):
    raw = raw or root / "data/raw"
    raw.mkdir(parents=True, exist_ok=True)
    artifacts = artifact_map(load_registry(root / "config/rights/sources_rights.json"))
    report = {"budget_eur": 0, "inputs": {}, "csv": audit_csv(root)}
    for name, (url, sha) in sorted(inputs(root).items()):
        ops = artifacts[name]["operaciones"]
        required = ["guardar", "analizar"]
        if not (raw / name).exists() and not offline:
            required.append("descargar")
        if any(ops[k] != "permitida" for k in required):
            raise PermissionError(name)
        sources.fetch(raw / name, url, sha, offline)
        report["inputs"][name] = dict(url=url, sha256=sha)
    return report


def keeper_documents(games, path, country, season, sample=False):
    """Join evidence by event, never use its keeper to reconstruct a starting XI."""
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    actual = {r["event_key"]: r for r in rows}
    expected = {}
    selected = {int(r["game_idx"]) for r in rows}
    for i, game in enumerate(games):
        if sample and i not in selected:
            continue
        for j, inc in enumerate(game["incident"]["incidents"]):
            if inc.get("incident_type") == "Penalty Awarded":
                key = f"{country}:{season}:{i}:{j}"
                expected[key] = (season, str(i), game["date"], "away" if inc["team"] == "home" else "home")
    if len(actual) != len(rows) or actual.keys() != expected.keys():
        raise ValueError(f"{path.name}: eventos ausentes, extra o duplicados {actual.keys() ^ expected.keys()}")
    for key, r in actual.items():
        fields = ("season", "game_idx", "local_date", "defending_side")
        if tuple(r[c] for c in fields) != expected[key] or not r["keeper_person_id"]:
            raise ValueError(f"{path.name}: evidencia incompatible {key}")
    return rows


def verify_snapshot_inputs(db, root):
    """Refuse a stale v1 snapshot when local sources or identity rules changed."""
    expected = inputs(root)
    recorded = dict(db.execute("SELECT filename,sha256 FROM sources"))
    if len(recorded) != 34 or any(expected.get(n, (None, None))[1] != sha for n, sha in recorded.items()):
        raise ValueError("Fuentes SQLite desactualizadas")
    history = root / "config/history"
    rules = {name: sources.digest(history / name) for name in ("takers.csv", "aliases.csv", "decisions.csv")}
    editions = {sources.digest(p) for p in (root / "config").glob("*.json")}
    if (dict(db.execute("SELECT filename,sha256 FROM identity_inputs")) != rules
            or {r[0] for r in db.execute("SELECT config_sha256 FROM editions")} != editions
            or {r[0] for r in db.execute("SELECT config_sha256 FROM es_seasons")} != {sources.digest(history / "spain.json")}):
        raise ValueError("Configuración SQLite desactualizada. Ejecuta python3 -m pipeline build --offline")
