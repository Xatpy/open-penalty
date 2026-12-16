"""Local versioned correction proposal workflow without automatic publication (E4: OP-04.04, OP-04.05 / R01, R02)."""
import hashlib
import html
import json
from pathlib import Path

VALID_STATES = (
    "recibida",
    "duplicada",
    "necesita_evidencia",
    "en_revision",
    "aceptada",
    "rechazada",
    "publicada",
    "reabierta",
)


def _proposal_fingerprint(event_key: str, dataset_version: str, field_name: str, proposed_value: str) -> str:
    payload = f"{event_key}|{dataset_version}|{field_name}|{proposed_value}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def sanitize_untrusted_text(text: str) -> str:
    """Escape HTML/script content from untrusted external submissions (R01)."""
    return html.escape(str(text or "").strip(), quote=True)


def create_proposal(
    store_path: Path,
    event_key: str,
    dataset_version: str,
    field_name: str,
    current_value: str | None,
    proposed_value: str,
    evidence_url: str,
    explanation: str,
) -> dict:
    """Create a local correction proposal file, detecting duplicates and escaping untrusted content (R01)."""
    if not evidence_url.startswith(("https://", "http://")):
        raise ValueError("La referencia de evidencia debe ser una URL http(s) válida")

    store_path.parent.mkdir(parents=True, exist_ok=True)
    proposals = json.loads(store_path.read_text(encoding="utf-8")) if store_path.exists() else []

    fp = _proposal_fingerprint(event_key, dataset_version, field_name, proposed_value)
    duplicate_of = next((p["proposal_id"] for p in proposals if p["fingerprint"] == fp), None)

    proposal_id = f"CORR-{len(proposals) + 1:05d}"
    entry = {
        "proposal_id": proposal_id,
        "fingerprint": fp,
        "event_key": sanitize_untrusted_text(event_key),
        "dataset_version": sanitize_untrusted_text(dataset_version),
        "field_name": sanitize_untrusted_text(field_name),
        "current_value": sanitize_untrusted_text(current_value) if current_value is not None else None,
        "proposed_value": sanitize_untrusted_text(proposed_value),
        "evidence_url": evidence_url.strip(),
        "explanation": sanitize_untrusted_text(explanation),
        "state": "duplicada" if duplicate_of else "recibida",
        "duplicate_of": duplicate_of,
        "history": [
            {"state": "duplicada" if duplicate_of else "recibida", "note": "Propuesta local registrada sin publicación automática."}
        ],
    }
    proposals.append(entry)
    store_path.write_text(json.dumps(proposals, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry


def transition_proposal(store_path: Path, proposal_id: str, new_state: str, note: str, reviewer: str = "revisor") -> dict:
    """Transition proposal state keeping full immutable audit history (accept, reject, reopen, R02)."""
    if new_state not in VALID_STATES:
        raise ValueError(f"Estado inválido: {new_state}")
    proposals = json.loads(store_path.read_text(encoding="utf-8"))
    target = next((p for p in proposals if p["proposal_id"] == proposal_id), None)
    if target is None:
        raise KeyError(f"Propuesta no encontrada: {proposal_id}")
    target["state"] = new_state
    target["history"].append({
        "state": new_state,
        "reviewer": sanitize_untrusted_text(reviewer),
        "note": sanitize_untrusted_text(note),
    })
    store_path.write_text(json.dumps(proposals, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target
