"""Rights, license, and zero-cost enforcement registry (OP-00.05 / P01)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config/rights/sources_rights.json"
REQUIRED_OPERATIONS = (
    "descargar",
    "guardar",
    "analizar",
    "mostrar_agregados",
    "mostrar_filas",
    "reexportar",
    "uso_comercial",
    "video",
    "entrenamiento",
)
VALID_STATUSES = {"permitida", "denegada", "pendiente"}


def load_registry(path: Path = DEFAULT_REGISTRY) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if type(data.get("budget_eur")) is not int or data["budget_eur"] != 0:
        raise ValueError(f"Presupuesto no cero detectado: {data.get('budget_eur')}")
    if not data.get("sources"):
        raise ValueError("Registro vacío")
    seen_ids = set()
    for entry in data.get("sources", []):
        sid = entry["id"]
        if sid in seen_ids:
            raise ValueError(f"Fuente duplicada en registro de derechos: {sid}")
        seen_ids.add(sid)
        if entry.get("acceso_gratuito") is not True or entry.get("coste_eur") != 0:
            raise ValueError(f"Fuente con coste no permitido: {sid}")
        ops = entry.get("operaciones", {})
        for op in REQUIRED_OPERATIONS:
            status = ops.get(op)
            if status not in VALID_STATUSES:
                raise ValueError(f"Estado inválido para {sid}.{op}: {status}")
        if not entry.get("artefactos") or not entry.get("atribucion") or not entry.get("url"):
            raise ValueError(f"Registro incompleto: {sid}")
    artifact_map(data)
    return data


def artifact_map(registry: dict) -> dict[str, dict]:
    mapping = {}
    for entry in registry.get("sources", []):
        for art in entry.get("artefactos", []):
            if art in mapping:
                raise ValueError(f"Artefacto duplicado en registro de derechos: {art}")
            mapping[art] = entry
    return mapping


def evaluate_publication(artifacts: list[str], required_ops=("mostrar_filas", "reexportar"),
                         registry_path: Path = DEFAULT_REGISTRY) -> dict:
    """Check whether all required operations are explicitly 'permitida' for every artifact (P01).

    Any missing artifact, 'pendiente', or 'denegada' blocks publication.
    """
    registry = load_registry(registry_path)
    by_artifact = artifact_map(registry)
    allowed = []
    blocked = []
    for art in sorted(set(artifacts)):
        entry = by_artifact.get(art)
        if entry is None:
            blocked.append({"artifact": art, "reason": "sin_registro_de_derechos"})
            continue
        denied_or_pending = {
            op: entry["operaciones"].get(op, "pendiente")
            for op in required_ops
            if entry["operaciones"].get(op) != "permitida"
        }
        if denied_or_pending:
            blocked.append({
                "artifact": art,
                "source_id": entry["id"],
                "blocked_operations": denied_or_pending,
            })
        else:
            allowed.append({"artifact": art, "source_id": entry["id"]})
    return {
        "publishable": bool(allowed) and not blocked,
        "required_operations": list(required_ops),
        "allowed_count": len(allowed),
        "blocked_count": len(blocked),
        "allowed": allowed,
        "blocked": blocked,
    }


SPORT = "players.json#sport_v1"
EVENTS = ("e.zip", "matches.zip", "tags2name.csv", SPORT)
CURATED = "config/shootouts/tournaments_2020_2024.json"
CURATED_HISTORY = "config/shootouts/historical_lists.json"
LEAGUE = (*EVENTS, "config/identity_links", "config/pilot_adjudications")
ROW_OPS = ("mostrar_filas", "reexportar")


def allowed(mapping, dependencies, operations=ROW_OPS):
    """Only the fixed sports projection can use the separate players exception."""
    if not dependencies or not operations:
        return False
    for name in dependencies:
        src = mapping.get("players.json" if name == SPORT else name)
        if not src:
            return False
        ops = src["operaciones"]
        if any(ops[k] != "permitida" for k in ("guardar", "analizar")):
            return False
        for op in operations:
            status = ops.get(op)
            if name == SPORT and op in ROW_OPS and status != "denegada":
                projection = src.get("proyecciones", {}).get("sport_v1", {})
                if projection.get("campos") != ["wyId", "shortName", "role.code2"]:
                    return False
                status = projection.get(op)
            if status != "permitida":
                return False
    return True


def require_release_policy(registry):
    mapping = artifact_map(registry)
    for dependency in (*LEAGUE, CURATED, CURATED_HISTORY):
        if not allowed(mapping, [dependency]):
            raise PermissionError(f"Publicación bloqueada: {dependency}")
    for src in registry["sources"]:
        if src["id"] in {"schoch_football_data_6ba5e7e", "historical_documentary_evidence"}:
            if not allowed(mapping, src["artefactos"], ("mostrar_agregados",)):
                raise PermissionError(f"Agregados bloqueados: {src['id']}")
    return mapping


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    args = parser.parse_args()
    reg = load_registry(args.registry)
    require_release_policy(reg)
    print(f"Registro válido · {len(reg['sources'])} fuentes · 0 €")
