"""Audiovisual rights check, double-blind annotation, Cohen's kappa, and ML split leak guard (E7/E8: V01-V05)."""
from collections import Counter, defaultdict
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MEDIA_REGISTRY = ROOT / "config/media/media_registry.json"

MEDIA_OPERATIONS = (
    "consultar_enlace",
    "descargar_copia",
    "anotar_manual",
    "procesar_cv",
    "entrenar_modelo",
    "mostrar_capturas",
    "redistribuir_video",
)

OBSERVABLE_CLASSES = {"left", "center", "right", "stay_center"}
ABSTENTION_CLASSES = {"not_visible", "occluded", "camera_insufficient", "ambiguous", "not_applicable"}


def check_media_permission(media_id: str, operation: str, registry_path: Path = DEFAULT_MEDIA_REGISTRY) -> dict:
    """Enforce per-operation audiovisual permissions before any viewing, CV, training, or export (V01)."""
    if operation not in MEDIA_OPERATIONS:
        raise ValueError(f"Operación audiovisual desconocida: {operation}")
    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    if reg.get("budget_eur", 0) != 0:
        raise ValueError("Presupuesto audiovisual distinto de 0 EUR")
    item = next((m for m in reg.get("media_items", []) if m["media_id"] == media_id), None)
    if item is None:
        return {"allowed": False, "status": "sin_registro", "media_id": media_id, "operation": operation}
    status = item.get("permissions", {}).get(operation, "denegada")
    return {
        "allowed": status == "permitida",
        "status": status,
        "media_id": media_id,
        "operation": operation,
        "license": item.get("license"),
    }


class BlindAnnotationStore:
    """Manage double-blind drafts so annotator B cannot see annotator A's labels before closing (V03)."""

    def __init__(self, store_path: Path):
        self.store_path = store_path
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.store_path.exists():
            self._save({"manual_version": "v1.0", "cases": {}})

    def _load(self) -> dict:
        return json.loads(self.store_path.read_text(encoding="utf-8"))

    def _save(self, data: dict) -> None:
        self.store_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def save_draft(self, case_id: str, annotator_id: str, labels: dict) -> dict:
        data = self._load()
        case = data["cases"].setdefault(case_id, {"closed": False, "drafts": {}, "adjudication": None})
        if case["closed"]:
            raise ValueError(f"El caso {case_id} ya está cerrado")
        case["drafts"][annotator_id] = dict(labels)
        self._save(data)
        return self.get_view_for_annotator(case_id, annotator_id)

    def get_view_for_annotator(self, case_id: str, annotator_id: str) -> dict:
        """Return ONLY this annotator's own draft while case is open (strict blind isolation, V03)."""
        data = self._load()
        case = data["cases"].get(case_id)
        if case is None:
            return {"case_id": case_id, "closed": False, "own_draft": None, "peer_drafts_visible": False}
        if not case["closed"]:
            return {
                "case_id": case_id,
                "closed": False,
                "own_draft": case["drafts"].get(annotator_id),
                "peer_drafts_visible": False,
                "review_tier": "single_pending" if len(case["drafts"]) == 1 else "double_in_progress",
            }
        return {
            "case_id": case_id,
            "closed": True,
            "drafts": case["drafts"],
            "peer_drafts_visible": True,
            "review_tier": "double_reviewed" if len(case["drafts"]) >= 2 else "single_observation_only",
            "adjudication": case["adjudication"],
        }

    def close_case(self, case_id: str, adjudication: dict | None = None) -> dict:
        data = self._load()
        case = data["cases"][case_id]
        case["closed"] = True
        case["adjudication"] = adjudication
        self._save(data)
        return {
            "case_id": case_id,
            "annotators_count": len(case["drafts"]),
            "review_tier": "double_reviewed" if len(case["drafts"]) >= 2 else "single_observation_only",
        }


def compute_inter_annotator_agreement(pairs: list[tuple[str, str]]) -> dict:
    """Compute raw agreement, Cohen's kappa, confusion matrix, and abstention rates (V04)."""
    total = len(pairs)
    if total == 0:
        return {"total_pairs": 0, "observable_pairs": 0, "abstention_pairs": 0, "raw_agreement": None, "cohen_kappa": None}

    observable = []
    abstentions = 0
    for a, b in pairs:
        if a in ABSTENTION_CLASSES or b in ABSTENTION_CLASSES or not a or not b:
            abstentions += 1
        else:
            observable.append((a, b))

    n_obs = len(observable)
    matrix: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    classes = sorted({c for pair in observable for c in pair})
    agree = 0
    for a, b in observable:
        matrix[a][b] += 1
        if a == b:
            agree += 1

    raw_acc = agree / n_obs if n_obs else None
    kappa = None
    kappa_note = None
    if n_obs > 0:
        ca = Counter(a for a, _ in observable)
        cb = Counter(b for _, b in observable)
        p_e = sum((ca[c] / n_obs) * (cb[c] / n_obs) for c in classes)
        if abs(1.0 - p_e) < 1e-12:
            kappa = None
            kappa_note = "kappa_indefinida_por_clase_unica_dominante"
        else:
            kappa = round((raw_acc - p_e) / (1.0 - p_e), 4)

    return {
        "total_pairs": total,
        "observable_pairs": n_obs,
        "abstention_pairs": abstentions,
        "abstention_rate_pct": round(100.0 * abstentions / total, 2),
        "raw_agreement_pct": round(100.0 * raw_acc, 2) if raw_acc is not None else None,
        "cohen_kappa": kappa,
        "kappa_note": kappa_note,
        "classes": classes,
        "confusion_matrix": {k: dict(v) for k, v in sorted(matrix.items())},
    }


def validate_ml_splits(records: list[dict]) -> dict:
    """Verify zero data leakage across train/val/test by fixture_id, execution_id, and broadcast_id (OP-08.01 / V05)."""
    by_fixture: dict[str, set[str]] = defaultdict(set)
    by_execution: dict[str, set[str]] = defaultdict(set)
    by_broadcast: dict[str, set[str]] = defaultdict(set)

    for r in records:
        split = r["split"]
        if r.get("fixture_id"):
            by_fixture[str(r["fixture_id"])].add(split)
        if r.get("execution_id"):
            by_execution[str(r["execution_id"])].add(split)
        if r.get("broadcast_id"):
            by_broadcast[str(r["broadcast_id"])].add(split)

    fixture_leaks = {k: sorted(v) for k, v in by_fixture.items() if len(v) > 1}
    exec_leaks = {k: sorted(v) for k, v in by_execution.items() if len(v) > 1}
    broadcast_leaks = {k: sorted(v) for k, v in by_broadcast.items() if len(v) > 1}

    return {
        "valid": not (fixture_leaks or exec_leaks or broadcast_leaks),
        "fixture_leaks": fixture_leaks,
        "execution_leaks": exec_leaks,
        "broadcast_leaks": broadcast_leaks,
    }
