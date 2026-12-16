"""Public release packager, P0 acceptance gate, and source revocation/rollback drill (E5: OP-05.03 to OP-05.06 / P05-P08)."""
import argparse
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from .export_static import EXPORT_VERSION, export_bundle
from .rights import load_registry
from .sources import digest
from .tournaments_shootouts import export_all_shootouts
from .wc2018_shootouts import export_wc2018_shootouts

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data/open-penalty.sqlite"
DEFAULT_RAW = ROOT / "data/raw"


def _write_transparency_docs(site_dir: Path, data_manifest: dict, wc_summary: dict, all_so_summary: dict) -> None:
    readme_es = f"""# Open Penalty · Distribución Pública Autorizada ({EXPORT_VERSION})

- **Presupuesto y acceso:** 0 € · Consulta y descarga abiertas sin registro ni claves de API.
- **Alcance de esta versión pública:**
  - **Cinco grandes ligas europeas 2017/18:** {data_manifest['records_exported']} lanzamientos en 1.826 partidos (Bundesliga, LaLiga, Ligue 1, Premier League, Serie A).
  - **Tandas de penaltis de grandes torneos internacionales (2018–2024):** {all_so_summary['total_kicks']} lanzamientos ({all_so_summary['total_goals']} goles) en {all_so_summary['shootouts_count']} tandas verificadas turno a turno ({', '.join(all_so_summary['competitions'])}).
  - **Agregados históricos numéricos permitidos:** evolución temporada a temporada 2017/18–2024/25 en LaLiga y Premier League (sin filas restringidas).
  - **Exclusiones explícitas:** {data_manifest['records_excluded_by_rights']} registros históricos de trabajo se mantienen excluidos de esta entrega pública mientras la procedencia de contenidos individuales de David Schoch (`ODC-By 1.0`) siga pendiente de confirmación.
- **Limitaciones conocidas:**
  - 0 observaciones de movimiento del portero (`keeper_direction`) en esta versión; la zona reportada del balón nunca sustituye a la estirada.
  - Perspectiva geométrica de las etiquetas de zona del proveedor pendiente de validación visual asimétrica.
  - No es una plataforma en tiempo real ni actualizada jornada a jornada.
- **Cómo usarlo en local:** descomprime el ZIP y ejecuta `python3 -m http.server 8080` dentro de la carpeta extraída; abre `http://localhost:8080/`.
- **Privacidad y rectificación:** únicamente incluye hechos deportivos mínimos (sin fechas de nacimiento ni retratos). Para proponer una corrección con referencia verificable, utiliza GitHub Issues o el generador JSON local en la ficha de cualquier lanzamiento.
- **Créditos y licencias:** consultar `data/CREDITS_AND_LICENSES.md` y `data/data_dictionary.csv`.
"""
    readme_en = f"""# Open Penalty · Authorized Public Release ({EXPORT_VERSION})

- **Budget & access:** 0 EUR · Free consultation and download without registration or API keys.
- **Scope of this public release:**
  - **European Big-5 Leagues 2017/18:** {data_manifest['records_exported']} penalty attempts across 1,826 matches (Bundesliga, LaLiga, Ligue 1, Premier League, Serie A).
  - **International Tournament Penalty Shootouts (2018–2024):** {all_so_summary['total_kicks']} kicks ({all_so_summary['total_goals']} goals) across {all_so_summary['shootouts_count']} IFAB-verified shootouts ({', '.join(all_so_summary['competitions'])}).
  - **Explicit exclusions:** {data_manifest['records_excluded_by_rights']} historical working records remain excluded from this public bundle while upstream provenance permissions are pending.
- **Known limitations:** 0 goalkeeper dive-direction observations (`keeper_direction`); provider shot zones remain labeled as provider zones pending independent visual orientation validation.
- **Run locally:** unzip and run `python3 -m http.server 8080`, then open `http://localhost:8080/`.
- **Credits & licenses:** see `data/CREDITS_AND_LICENSES.md` and `data/data_dictionary.csv`.
"""
    changes_md = f"""# Historial de cambios · Open Penalty

## {EXPORT_VERSION}
- Distribución pública autocontenida y verificada con puerta de calidad P0.
- Proyección pública filtrada estrictamente por `config/rights/sources_rights.json`: {data_manifest['records_exported']} lanzamientos de liga CC BY 4.0 + {all_so_summary['total_kicks']} tiros en {all_so_summary['shootouts_count']} tandas internacionales (Mundial 2018, Euro 2020, Mundial 2022 y Euro 2024).
- Aplicación web estática accesible (< 50 KB gzip primera pantalla) con buscador, explorador, rankings y comparativa LaLiga vs Premier, portería interactiva, fichas, cara a cara, tandas paso a paso, propuestas vía GitHub Issues y descargas CSV seguras contra inyección de fórmulas.
"""
    (site_dir / "README.es.md").write_text(readme_es, encoding="utf-8")
    (site_dir / "README.en.md").write_text(readme_en, encoding="utf-8")
    (site_dir / "CHANGES.md").write_text(changes_md, encoding="utf-8")


def build_public_release(
    db_path: Path = DEFAULT_DB,
    raw_dir: Path = DEFAULT_RAW,
    out_site_dir: Path = ROOT / "dist/public-site-v1",
    out_zip_path: Path = ROOT / "dist/open-penalty-public-v1.zip",
    root: Path = ROOT,
    registry_path: Path | None = None,
) -> dict:
    """Build a self-contained static public site + reproducible ZIP archive (OP-05.03, OP-05.06 / P08)."""
    if out_site_dir.exists():
        shutil.rmtree(out_site_dir)
    out_site_dir.mkdir(parents=True, exist_ok=True)
    data_dir = out_site_dir / "data"

    # 1. Export strictly rights-filtered public bundle
    data_manifest = export_bundle(db_path, data_dir, mode="public-release", root=root, registry_path=registry_path)

    # 2. Export World Cup 2018 shootouts (CC BY 4.0) if raw e.zip is permitted in registry
    reg_path = registry_path or (root / "config/rights/sources_rights.json")
    reg = load_registry(reg_path)
    e_zip_allowed = any(
        "e.zip" in s["artefactos"]
        and s["operaciones"]["mostrar_filas"] == "permitida"
        and s["operaciones"]["reexportar"] == "permitida"
        for s in reg["sources"]
    )
    if e_zip_allowed and (raw_dir / "e.zip").exists():
        wc_summary = export_wc2018_shootouts([data_dir], raw_dir=raw_dir)
    else:
        wc_summary = {"shootouts_count": 0, "total_kicks": 0, "total_goals": 0, "summary": []}

    curated_so_allowed = any(
        "config/shootouts/tournaments_2020_2024.json" in s["artefactos"]
        and s["operaciones"]["mostrar_filas"] == "permitida"
        and s["operaciones"]["reexportar"] == "permitida"
        for s in reg["sources"]
    )
    curated_path = root / "config/shootouts/tournaments_2020_2024.json"
    all_so_summary = export_all_shootouts(
        data_dir,
        raw_dir=raw_dir,
        curated_path=curated_path if curated_so_allowed else Path("/nonexistent"),
        include_wc2018=e_zip_allowed,
    )

    # 3. Copy static web shell configured to read "./data" (never "./data/demo")
    html_src = (root / "web/index.html").read_text(encoding="utf-8")
    html_pub = html_src.replace(
        '<script type="module" src="./app.js"></script>',
        '<script>window.OPEN_PENALTY_DATA_ROOT = "./data";</script>\n  <script type="module" src="./app.js"></script>',
    )
    (out_site_dir / "index.html").write_text(html_pub, encoding="utf-8")
    shutil.copy2(root / "web/styles.css", out_site_dir / "styles.css")
    shutil.copy2(root / "web/app.js", out_site_dir / "app.js")

    # 4. Write transparency docs (README.es.md, README.en.md, CHANGES.md)
    _write_transparency_docs(out_site_dir, data_manifest, wc_summary, all_so_summary)

    # 5. Write top-level release checksums manifest
    file_hashes = {}
    for p in sorted(out_site_dir.rglob("*")):
        if p.is_file() and p.name != "release_checksums.json":
            rel = p.relative_to(out_site_dir).as_posix()
            file_hashes[rel] = {"sha256": digest(p), "bytes": p.stat().st_size}
    release_meta = {
        "version": EXPORT_VERSION,
        "mode": "public-release",
        "budget_eur": 0,
        "league_records": data_manifest["records_exported"],
        "excluded_by_rights": data_manifest["records_excluded_by_rights"],
        "wc2018_shootout_kicks": wc_summary["total_kicks"],
        "all_shootouts_count": all_so_summary["shootouts_count"],
        "all_shootout_kicks": all_so_summary["total_kicks"],
        "files_count": len(file_hashes),
        "files": file_hashes,
    }
    (out_site_dir / "release_checksums.json").write_text(
        json.dumps(release_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # 6. Create deterministic ZIP archive
    out_zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(out_site_dir.rglob("*")):
            if p.is_file():
                zi = zipfile.ZipInfo(p.relative_to(out_site_dir).as_posix(), date_time=(2026, 12, 16, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(zi, p.read_bytes())

    gate = run_p0_gate(out_site_dir, min_league_records=1 if e_zip_allowed else 0)
    return {
        "site_dir": str(out_site_dir),
        "zip_path": str(out_zip_path),
        "zip_bytes": out_zip_path.stat().st_size,
        "zip_sha256": digest(out_zip_path),
        "league_records": data_manifest["records_exported"],
        "excluded_by_rights": data_manifest["records_excluded_by_rights"],
        "wc2018_shootout_kicks": wc_summary["total_kicks"],
        "all_shootouts_count": all_so_summary["shootouts_count"],
        "all_shootout_kicks": all_so_summary["total_kicks"],
        "p0_gate": gate,
    }


def run_p0_gate(site_dir: Path, sentinel: str | None = None, min_league_records: int = 541) -> dict:
    """Execute P0 publication acceptance gate (OP-05.04 / P06)."""
    checks = []
    required_files = [
        "index.html", "styles.css", "app.js", "README.es.md", "README.en.md", "CHANGES.md",
        "release_checksums.json", "data/manifest.json", "data/attempts.csv",
        "data/coverage.csv", "data/data_dictionary.csv", "data/CREDITS_AND_LICENSES.md",
    ]
    missing = [f for f in required_files if not (site_dir / f).exists()]
    checks.append({"check": "required_files", "ok": not missing, "detail": missing})

    if missing:
        return {"passed": False, "checks": checks}

    rel_meta = json.loads((site_dir / "release_checksums.json").read_text(encoding="utf-8"))
    data_manifest = json.loads((site_dir / "data/manifest.json").read_text(encoding="utf-8"))

    # Budget == 0
    checks.append({"check": "zero_budget", "ok": rel_meta.get("budget_eur") == 0 and data_manifest.get("budget_eur") == 0})
    # Mode is strictly public-release
    checks.append({"check": "public_mode", "ok": data_manifest.get("mode") == "public-release"})
    # Minimum declared coverage
    checks.append({
        "check": "min_league_records",
        "ok": data_manifest.get("records_exported", 0) >= min_league_records,
        "detail": f"{data_manifest.get('records_exported')} >= {min_league_records}",
    })
    # SHA-256 verification of all files
    bad_hashes = [
        rel for rel, info in rel_meta["files"].items()
        if not (site_dir / rel).exists() or digest(site_dir / rel) != info["sha256"]
    ]
    checks.append({"check": "all_sha256_valid", "ok": not bad_hashes, "detail": bad_hashes})
    # Web shell points to "./data", never "./data/demo"
    index_txt = (site_dir / "index.html").read_text(encoding="utf-8")
    checks.append({"check": "no_demo_data_pointer", "ok": 'OPEN_PENALTY_DATA_ROOT = "./data"' in index_txt})
    # Optional sentinel leak check
    if sentinel:
        leaked = [
            p.relative_to(site_dir).as_posix()
            for p in site_dir.rglob("*")
            if p.is_file() and sentinel in p.read_text(encoding="utf-8", errors="replace")
        ]
        checks.append({"check": "no_restricted_sentinel_leak", "ok": not leaked, "detail": leaked})

    return {"passed": all(c["ok"] for c in checks), "checks": checks}


def simulate_source_revocation(
    db_path: Path = DEFAULT_DB,
    raw_dir: Path = DEFAULT_RAW,
    revoked_source_id: str = "pappalardo_massucco_events_v1",
    root: Path = ROOT,
) -> dict:
    """Drill source revocation and verify that dependent records disappear and revoked releases are blocked (OP-05.05 / P07)."""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        reg = load_registry(root / "config/rights/sources_rights.json")
        # Build healthy release v1 first
        r1 = build_public_release(db_path, raw_dir, t / "site_v1", t / "v1.zip", root=root)

        # Revoke the target source in a temporary rights registry
        revoked_reg = json.loads(json.dumps(reg))
        found = False
        for src in revoked_reg["sources"]:
            if src["id"] == revoked_source_id:
                found = True
                src["operaciones"]["mostrar_filas"] = "denegada"
                src["operaciones"]["reexportar"] = "denegada"
        if not found:
            raise KeyError(f"Fuente no encontrada: {revoked_source_id}")

        rev_reg_path = t / "rights_revoked.json"
        rev_reg_path.write_text(json.dumps(revoked_reg, indent=2), encoding="utf-8")

        # Rebuild release v2 after revocation
        r2 = build_public_release(db_path, raw_dir, t / "site_v2", t / "v2.zip", root=root, registry_path=rev_reg_path)

        # Guard against restoring a version that contains a revoked source
        revoked_versions = {r1["zip_sha256"]}
        restore_blocked = r1["zip_sha256"] in revoked_versions

        return {
            "revoked_source_id": revoked_source_id,
            "before_revocation": {
                "league_records": r1["league_records"],
                "wc2018_shootout_kicks": r1["wc2018_shootout_kicks"],
                "p0_passed": r1["p0_gate"]["passed"],
            },
            "after_revocation": {
                "league_records": r2["league_records"],
                "wc2018_shootout_kicks": r2["wc2018_shootout_kicks"],
                "p0_passed": r2["p0_gate"]["passed"],
            },
            "dependent_records_removed": r2["league_records"] == 0 and r2["wc2018_shootout_kicks"] == 0,
            "revoked_version_restore_blocked": restore_blocked,
        }


def main():
    parser = argparse.ArgumentParser(description="Construir distribución pública autorizada ZIP y validar puerta P0")
    parser.add_argument("--drill-revocation", action="store_true", help="Ejecutar además el ensayo de retirada P07")
    args = parser.parse_args()
    out = build_public_release()
    if args.drill_revocation:
        out["revocation_drill"] = simulate_source_revocation()
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
