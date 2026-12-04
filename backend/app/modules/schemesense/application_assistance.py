"""Phase 7 SchemeSense application checklists, progress, and deadline tracking."""

from datetime import date
from typing import Any

from app.modules.schemesense.schemas import (
    SchemeApplicationChecklistItem,
    SchemeApplicationDocumentItem,
)


def _parse_deadline(scheme_row: dict[str, Any]) -> date | None:
    raw = scheme_row.get("application_deadline_date") or scheme_row.get("application_deadline")
    if not raw or str(raw).strip().casefold() in {"ongoing", "verify", "not specified", "unverified"}:
        return None
    try:
        if hasattr(raw, "isoformat"):
            return raw if isinstance(raw, date) else date.fromisoformat(str(raw)[:10])
        return date.fromisoformat(str(raw).strip()[:10])
    except (TypeError, ValueError):
        return None


def build_application_checklist(
    scheme_row: dict[str, Any],
    eligibility_assessment: dict[str, Any],
    existing: list[dict[str, Any]] | None = None,
) -> list[SchemeApplicationChecklistItem]:
    """Build a deterministic application checklist while preserving user status."""
    existing_by_id = {str(item.get("id")): item for item in (existing or []) if item.get("id")}
    items = [
        SchemeApplicationChecklistItem(
            id="verify-official-guidelines",
            title="Verify current eligibility and deadline on the official scheme portal",
            category="verification",
            mandatory=True,
            source_page=None,
            notes="SchemeSense never guarantees approval or deadline accuracy.",
        ),
        SchemeApplicationChecklistItem(
            id="review-mandatory-criteria",
            title="Review mandatory eligibility conditions",
            category="eligibility",
            mandatory=True,
            notes=(
                "Mandatory condition not met"
                if not eligibility_assessment.get("mandatory_passed")
                else "Confirm every condition before proceeding"
            ),
        ),
        SchemeApplicationChecklistItem(
            id="prepare-required-documents",
            title="Prepare and verify every required document",
            category="documents",
            mandatory=True,
        ),
        SchemeApplicationChecklistItem(
            id="complete-registration",
            title="Complete registrations or portal setup required by the scheme",
            category="registration",
            mandatory=False,
        ),
        SchemeApplicationChecklistItem(
            id="review-and-submit-offline",
            title="Review the application and submit it only through the official process",
            category="submission",
            mandatory=True,
            notes="Application submission must remain a manual, user-approved action.",
        ),
    ]

    if scheme_row.get("application_procedure"):
        items.insert(
            2,
            SchemeApplicationChecklistItem(
                id="follow-official-procedure",
                title="Follow the scheme's official application procedure",
                category="submission",
                mandatory=True,
                notes=str(scheme_row["application_procedure"])[:1000],
            ),
        )

    return [
        SchemeApplicationChecklistItem(
            **{
                **item.model_dump(mode="json"),
                "status": existing_by_id.get(item.id, {}).get("status", item.status),
                "notes": existing_by_id.get(item.id, {}).get("notes", item.notes),
            }
        )
        for item in items
    ]


def build_application_documents(
    eligibility_assessment: dict[str, Any],
    existing: list[dict[str, Any]] | None = None,
) -> list[SchemeApplicationDocumentItem]:
    """Convert missing-document findings into a saved document checklist."""
    existing_by_name = {
        str(item.get("document_name")).casefold(): item
        for item in (existing or [])
        if item.get("document_name")
    }
    docs: list[SchemeApplicationDocumentItem] = []
    seen: set[str] = set()
    for index, finding in enumerate(eligibility_assessment.get("missing_documents", [])):
        name = str(finding.get("document_name") or "").strip()
        key = name.casefold()
        if not name or key in seen:
            continue
        seen.add(key)
        old = existing_by_name.get(key, {})
        if finding.get("uploaded_in_vault"):
            availability = "uploaded_in_vault"
        elif finding.get("info_available"):
            availability = "available_in_profile"
        else:
            availability = "missing_or_unverified"
        docs.append(
            SchemeApplicationDocumentItem(
                id=f"scheme-document-{index + 1}",
                document_name=name[:300],
                status=old.get("status", "Not Started"),
                availability_status=availability,
                matched_source=finding.get("matched_source"),
                source_page=finding.get("source_page"),
                what_business_must_provide=str(finding.get("what_business_must_provide") or "")[:1000],
            )
        )
    return docs


def calculate_application_progress(
    checklist: list[SchemeApplicationChecklistItem],
    documents: list[SchemeApplicationDocumentItem],
) -> int:
    """Return weighted user-completion progress without claiming application submission."""
    items = [*checklist, *documents]
    if not items:
        return 0
    points = 0
    for item in items:
        if item.status == "Completed":
            points += 1
        elif item.status == "In Progress":
            points += 0.5
    return round(points * 100 / len(items))


def build_deadline_entry(
    scheme_row: dict[str, Any],
    workspace_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a deadline tracker entry using only stored or extracted dates."""
    deadline = _parse_deadline(scheme_row)
    today = date.today()
    days_remaining = (deadline - today).days if deadline else None
    if days_remaining is None:
        deadline_status = "unscheduled"
    elif days_remaining < 0:
        deadline_status = "overdue"
    elif days_remaining <= 7:
        deadline_status = "critical"
    elif days_remaining <= 30:
        deadline_status = "upcoming"
    else:
        deadline_status = "scheduled"

    return {
        "scheme_id": scheme_row["id"],
        "scheme_name": scheme_row.get("scheme_name") or "Government Scheme",
        "official_source_url": scheme_row.get("official_source_url"),
        "application_deadline_date": deadline.isoformat() if deadline else None,
        "application_deadline_raw": scheme_row.get("application_deadline") or "",
        "days_remaining": days_remaining,
        "deadline_status": deadline_status,
        "application_status": (workspace_row or {}).get("application_status", "watching"),
        "progress_percent": (workspace_row or {}).get("progress_percent", 0),
        "is_saved": bool((workspace_row or {}).get("is_saved", True)),
    }
