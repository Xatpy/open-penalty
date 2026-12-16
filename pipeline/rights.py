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
    if data.get("budget_eur", 0) != 0:
        raise ValueError(f"Presupuesto no cero detectado: {data.get('budget_eur')}")
    seen_ids = set()
    for entry in data.get("sources", []):
        sid = entry["id"]
        if sid in seen_ids:
            raise ValueError(f"Fuente duplicada en registro de derechos: {sid}")
        seen_ids.add(sid)
        if not entry.get("acceso_gratuito") or entry.get("coste_eur", 0) != 0:
            raise ValueError(f"Fuente con coste no permitido: {sid}")
        ops = entry.get("operaciones", {})
        for op in REQUIRED_OPERATIONS:
            status = ops.get(op)
            if status not in VALID_STATUSES:
                raise ValueError(f"Estado inválido para {sid}.{op}: {status}")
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
        "publishable": len(blocked) == 0,
        "required_operations": list(required_ops),
        "allowed_count": len(allowed),
        "blocked_count": len(blocked),
        "allowed": allowed,
        "blocked": blocked,
    }
