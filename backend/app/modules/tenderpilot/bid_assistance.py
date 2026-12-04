"""Phase 4 TenderPilot Bid Assistance: checklists, missing docs, outlines, and deadlines."""

from datetime import date, datetime
import re
from typing import Any

from app.modules.tenderpilot.schemas import (
    BidChecklistItem,
    BidDocumentOutline,
    BidOutlineSection,
    ExtractedTender,
    MissingDocumentFinding,
    RequiredDocumentChecklistItem,
)
from app.schemas.business import BusinessProfileData


def _slug_id(prefix: str, index: int, text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")[:32] or "item"
    return f"{prefix}-{index}-{slug}"


def _parse_stored_deadline(tender_row: dict[str, Any]) -> date | None:
    """Return actual stored deadline date without inventing missing dates."""
    raw_date = tender_row.get("submission_deadline_date") or tender_row.get("submission_deadline")
    if not raw_date:
        return None
    if isinstance(raw_date, date):
        return raw_date
    text = str(raw_date).strip()
    if not text or text.lower() in {"not specified", "not published", "ongoing", "tbd"}:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


def build_deadline_entry(tender_row: dict[str, Any], workspace_row: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build deterministic deadline tracker entry using only actual stored dates."""
    deadline_date = _parse_stored_deadline(tender_row)
    today = date.today()
    days_remaining: int | None = None
    urgency: str = "unscheduled"
    if deadline_date is not None:
        days_remaining = (deadline_date - today).days
        if days_remaining < 0:
            urgency = "overdue"
        elif days_remaining <= 7:
            urgency = "due_soon"
        else:
            urgency = "upcoming"

    return {
        "tender_id": tender_row["id"],
        "tender_reference": tender_row.get("tender_reference") or "",
        "title": tender_row.get("title") or "Untitled tender",
        "issuing_authority": tender_row.get("issuing_authority") or "",
        "is_simulated": bool(tender_row.get("is_simulated")),
        "status": tender_row.get("status") or "unknown",
        "submission_deadline_date": deadline_date.isoformat() if deadline_date else None,
        "submission_deadline_raw": tender_row.get("submission_deadline") or "",
        "days_remaining": days_remaining,
        "urgency": urgency,
        "is_saved": bool(workspace_row.get("is_saved")) if workspace_row else False,
        "bid_status": workspace_row.get("bid_status") if workspace_row else None,
    }


def _match_document_availability(
    doc_name: str,
    business: BusinessProfileData,
    uploaded_documents: list[dict[str, Any]],
) -> tuple[str, str | None]:
    """Compare a required document against business profile fields and uploaded documents."""
    normalized = doc_name.casefold()

    if "udyam" in normalized or "msme" in normalized:
        if business.udyam_number and business.udyam_number.strip():
            return "available_in_profile", f"Business profile Udyam No: {business.udyam_number.strip()}"
        for row in uploaded_documents:
            fname = f"{row.get('file_name', '')} {row.get('document_type', '')}".casefold()
            if "udyam" in fname or "msme" in fname:
                return "uploaded_in_vault", f"Uploaded document: {row.get('file_name')}"
        return "missing_or_unverified", None

    if ("incorporation" in normalized or "registration" in normalized) and (
        "gst" not in normalized and "pan" not in normalized
    ):
        for row in uploaded_documents:
            fname = f"{row.get('file_name', '')} {row.get('document_type', '')}".casefold()
            if "incorporation" in fname or "registration" in fname or "certificate" in fname:
                return "uploaded_in_vault", f"Uploaded document: {row.get('file_name')}"
        if business.registration_type:
            return "available_in_profile", (
                f"Registration type recorded ({business.registration_type}); verify certificate copy"
            )

    doc_tokens = [
        token
        for token in re.findall(r"[a-z0-9]+", normalized)
        if len(token) >= 3 and token not in {"certificate", "document", "copy", "proof", "valid", "the", "and", "for"}
    ]
    for row in uploaded_documents:
        haystack = f"{row.get('file_name', '')} {row.get('document_type', '')}".casefold()
        if doc_tokens and any(token in haystack for token in doc_tokens):
            return "uploaded_in_vault", f"Uploaded document: {row.get('file_name')}"

    return "missing_or_unverified", None


def detect_required_and_missing_documents(
    business: BusinessProfileData,
    uploaded_documents: list[dict[str, Any]],
    tender_row: dict[str, Any],
    extracted_tender: ExtractedTender | None,
    existing_checklist: list[dict[str, Any]] | None = None,
) -> tuple[list[RequiredDocumentChecklistItem], list[MissingDocumentFinding]]:
    """Build required document checklist and detect missing/unverified documents."""
    existing_by_name = {
        str(item.get("document_name", "")).casefold(): item
        for item in (existing_checklist or [])
        if isinstance(item, dict)
    }

    candidates: list[tuple[str, int | None, str | None]] = []
    seen: set[str] = set()

    if extracted_tender and extracted_tender.required_documents:
        for req_doc in extracted_tender.required_documents:
            key = req_doc.value.strip().casefold()
            if key and key not in seen:
                seen.add(key)
                candidates.append((req_doc.value.strip(), req_doc.source_page, req_doc.source_quote))

    for raw_doc in tender_row.get("required_documents") or []:
        text = str(raw_doc).strip()
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            candidates.append((text, None, None))

    if extracted_tender and extracted_tender.emd_requirement:
        emd_label = f"EMD / Exemption Proof ({extracted_tender.emd_requirement.value[:80]})"
        if emd_label.casefold() not in seen:
            seen.add(emd_label.casefold())
            candidates.append(
                (
                    emd_label,
                    extracted_tender.emd_requirement.source_page,
                    extracted_tender.emd_requirement.source_quote,
                )
            )

    if extracted_tender and extracted_tender.certifications:
        for cert in extracted_tender.certifications:
            label = f"Certification Proof: {cert.value}"
            if label.casefold() not in seen:
                seen.add(label.casefold())
                candidates.append((label, cert.source_page, cert.source_quote))

    checklist: list[RequiredDocumentChecklistItem] = []
    missing: list[MissingDocumentFinding] = []

    for index, (doc_name, source_page, source_quote) in enumerate(candidates, start=1):
        availability, matched_source = _match_document_availability(
            doc_name, business, uploaded_documents
        )
        previous = existing_by_name.get(doc_name.casefold())
        if previous and previous.get("status") in {
            "Not Started",
            "In Progress",
            "Completed",
            "Needs Verification",
        }:
            item_status = previous["status"]
            notes = str(previous.get("notes") or "")
        else:
            item_status = (
                "Needs Verification"
                if availability in {"available_in_profile", "uploaded_in_vault"}
                else "Not Started"
            )
            notes = ""

        item_id = (
            str(previous.get("id"))
            if previous and previous.get("id")
            else _slug_id("doc", index, doc_name)
        )
        checklist.append(
            RequiredDocumentChecklistItem(
                id=item_id,
                document_name=doc_name,
                status=item_status,
                availability_status=availability,  # type: ignore[arg-type]
                matched_source=matched_source,
                source_page=source_page,
                source_quote=source_quote,
                notes=notes,
            )
        )

        if availability == "missing_or_unverified":
            missing.append(
                MissingDocumentFinding(
                    document_name=doc_name,
                    reason=(
                        "Not detected in your business profile fields or uploaded private document vault."
                    ),
                    source_page=source_page,
                    recommended_action=(
                        "Locate or prepare this document, upload it to your private vault or verify offline, "
                        "and update the checklist status after verification."
                    ),
                )
            )

    return checklist, missing


def build_preparation_checklist(
    tender_row: dict[str, Any],
    extracted_tender: ExtractedTender | None,
    existing_checklist: list[dict[str, Any]] | None = None,
) -> list[BidChecklistItem]:
    """Generate default bid preparation steps while preserving saved user progress."""
    existing_by_id = {
        str(item.get("id")): item
        for item in (existing_checklist or [])
        if isinstance(item, dict) and item.get("id")
    }
    existing_by_title = {
        str(item.get("title", "")).casefold(): item
        for item in (existing_checklist or [])
        if isinstance(item, dict)
    }

    deadline_str = (
        tender_row.get("submission_deadline_date")
        or tender_row.get("submission_deadline")
        or (
            extracted_tender.submission_deadline.isoformat()
            if extracted_tender and extracted_tender.submission_deadline
            else None
        )
    )
    deadline_note = (
        f"Verify submission cutoff against stored deadline ({deadline_str})."
        if deadline_str
        else "No submission deadline is recorded; verify the official tender notice date manually."
    )

    base_steps: list[dict[str, Any]] = [
        {
            "id": "prep-eligibility-verification",
            "title": "Verify all mandatory eligibility criteria and gap items",
            "category": "eligibility",
            "mandatory": True,
            "notes": "Confirm turnover, experience, and registrations against audited records.",
        },
        {
            "id": "prep-document-collection",
            "title": "Collect and verify all required tender documents and certificates",
            "category": "compliance",
            "mandatory": True,
            "notes": "Check validity dates, self-attestation, and seal/signature requirements.",
        },
        {
            "id": "prep-technical-outline",
            "title": "Review and finalize Technical Bid outline & specification compliance",
            "category": "technical",
            "mandatory": True,
            "notes": "Map offered products, machinery, and delivery timelines to tender specs.",
        },
        {
            "id": "prep-commercial-boq",
            "title": "Prepare commercial quote / BOQ pricing and EMD / fee verification",
            "category": "commercial",
            "mandatory": True,
            "notes": (
                f"EMD noted: {extracted_tender.emd_requirement.value}"
                if extracted_tender and extracted_tender.emd_requirement
                else "Verify EMD / tender fee applicability or MSME exemption rules."
            ),
        },
        {
            "id": "prep-admin-enclosures",
            "title": "Review Administrative Cover Letter, declarations, and signatory index",
            "category": "administrative",
            "mandatory": True,
            "notes": "Confirm authorised signatory details before manual portal upload.",
        },
        {
            "id": "prep-manual-submission-review",
            "title": "Complete final pre-submission review and submit manually on official portal",
            "category": "compliance",
            "mandatory": True,
            "notes": f"{deadline_note} MSME Nexus AI never auto-submits bids.",
        },
    ]

    if extracted_tender:
        for idx, req in enumerate(extracted_tender.requirements[:10], start=1):
            if req.mandatory is True:
                base_steps.append(
                    {
                        "id": _slug_id("prep-req", idx, req.label),
                        "title": f"Verify mandatory condition: {req.label}",
                        "category": "eligibility",
                        "mandatory": True,
                        "source_page": req.source_page,
                        "source_quote": req.source_quote,
                        "notes": req.condition[:400],
                    }
                )

    result: list[BidChecklistItem] = []
    for step in base_steps:
        prev = existing_by_id.get(step["id"]) or existing_by_title.get(step["title"].casefold())
        status = (
            prev["status"]
            if prev
            and prev.get("status")
            in {"Not Started", "In Progress", "Completed", "Needs Verification"}
            else "Not Started"
        )
        notes = str(prev.get("notes")) if prev and prev.get("notes") is not None else step.get("notes", "")
        result.append(
            BidChecklistItem(
                id=step["id"],
                title=step["title"],
                category=step["category"],
                status=status,
                mandatory=step.get("mandatory"),
                source_page=step.get("source_page"),
                source_quote=step.get("source_quote"),
                notes=notes,
            )
        )

    # Preserve any custom checklist items added by the user
    known_ids = {item.id for item in result}
    for prev in existing_checklist or []:
        if isinstance(prev, dict) and prev.get("id") and str(prev["id"]) not in known_ids:
            try:
                result.append(BidChecklistItem.model_validate(prev))
            except Exception:
                continue

    return result


def build_technical_outline(
    business: BusinessProfileData,
    tender_row: dict[str, Any],
    extracted_tender: ExtractedTender | None,
    existing_outline: dict[str, Any] | None = None,
) -> BidDocumentOutline:
    """Build a structured, user-reviewed technical bid outline without inventing facts."""
    tender_title = (
        (extracted_tender.tender_title if extracted_tender else None)
        or tender_row.get("title")
        or "Tender Technical Response"
    )
    ref_no = (
        (extracted_tender.reference_number if extracted_tender else None)
        or tender_row.get("tender_reference")
        or "Reference not specified"
    )
    specs = (
        [item.value for item in extracted_tender.product_specifications]
        if extracted_tender
        else []
    )
    tech_reqs = (
        [item.value for item in extracted_tender.technical_requirements]
        if extracted_tender
        else []
    )
    delivery_reqs = (
        [item.value for item in extracted_tender.delivery_requirements]
        if extracted_tender
        else []
    )

    sections = [
        BidOutlineSection(
            heading="1. Scope & Offered Product/Service Alignment",
            guidance="Map your manufactured products and services directly to the tender scope.",
            draft_points=[
                f"Tender: {tender_title} (Ref: {ref_no})",
                (
                    f"Scope summary from tender: {extracted_tender.scope_of_work.value}"
                    if extracted_tender and extracted_tender.scope_of_work
                    else f"Recorded tender summary: {tender_row.get('description') or 'Review official tender scope PDF.'}"
                ),
                (
                    f"Business products: {', '.join(business.capabilities.products)}"
                    if business.capabilities.products
                    else "[ADD PRODUCTS FROM BUSINESS CAPABILITIES]"
                ),
                (
                    f"Business services: {', '.join(business.capabilities.services)}"
                    if business.capabilities.services
                    else "Services: None listed in profile (add if applicable)."
                ),
            ],
            needs_verification=[
                "Confirm exact SKU / specification compliance against every tender line item."
            ],
        ),
        BidOutlineSection(
            heading="2. Technical Specifications & Production Capacity",
            guidance="Document equipment, capacity, and tolerance/quality compliance.",
            draft_points=[
                (
                    f"Stated production capacity: {business.capabilities.production_capacity}"
                    if business.capabilities.production_capacity
                    else "[VERIFY & ENTER PRODUCTION CAPACITY]"
                ),
                (
                    f"Available machinery: {', '.join(business.capabilities.machinery)}"
                    if business.capabilities.machinery
                    else "[ADD KEY MACHINERY & TESTING EQUIPMENT]"
                ),
                *(
                    [f"Tender specification item: {spec}" for spec in specs[:5]]
                    if specs
                    else ["Review technical specifications from the official tender document."]
                ),
                *(
                    [f"Technical requirement: {req}" for req in tech_reqs[:5]]
                    if tech_reqs
                    else []
                ),
            ],
            needs_verification=[
                "Attach datasheets, test reports, or OEM/ISO certificates where required."
            ],
        ),
        BidOutlineSection(
            heading="3. Delivery Schedule & Quality Assurance Plan",
            guidance="Confirm realistic lead times and inspection readiness based on actual capacity.",
            draft_points=[
                f"Operating location: {business.location}, {business.district}, {business.state}",
                *(
                    [f"Tender delivery condition: {item}" for item in delivery_reqs[:4]]
                    if delivery_reqs
                    else ["Delivery schedule: Confirm delivery timeline from official tender notice."]
                ),
            ],
            needs_verification=[
                "Verify raw material lead time and logistics readiness before quoting delivery."
            ],
        ),
    ]

    edited_notes = str((existing_outline or {}).get("edited_notes") or "")
    return BidDocumentOutline(
        outline_type="technical",
        title=f"Technical Bid Outline — {tender_title[:180]}",
        sections=sections,
        edited_notes=edited_notes,
    )


def build_administrative_outline(
    business: BusinessProfileData,
    tender_row: dict[str, Any],
    extracted_tender: ExtractedTender | None,
    required_docs: list[RequiredDocumentChecklistItem],
    existing_outline: dict[str, Any] | None = None,
) -> BidDocumentOutline:
    """Build a structured, user-reviewed administrative bid cover & enclosure outline."""
    tender_title = (
        (extracted_tender.tender_title if extracted_tender else None)
        or tender_row.get("title")
        or "Tender Administrative Submission"
    )
    authority = (
        (extracted_tender.issuing_organisation if extracted_tender else None)
        or tender_row.get("issuing_authority")
        or "[VERIFY ISSUING AUTHORITY]"
    )
    ref_no = (
        (extracted_tender.reference_number if extracted_tender else None)
        or tender_row.get("tender_reference")
        or "[VERIFY TENDER REFERENCE]"
    )

    sections = [
        BidOutlineSection(
            heading="1. Bidder Identification & MSME Details",
            guidance="Verify legal entity name, address, and Udyam registration details.",
            draft_points=[
                f"Legal Business Name: {business.business_name}",
                f"Authorised Contact / Owner: {business.owner_name or '[ADD AUTHORISED SIGNATORY]'}",
                f"Registration Type: {business.registration_type}",
                (
                    f"Udyam Registration Number: {business.udyam_number}"
                    if business.udyam_number
                    else "Udyam Registration Number: [ADD OR VERIFY UDYAM NUMBER]"
                ),
                f"Registered Address / Location: {business.location}, {business.district}, {business.state}",
                f"Email / Phone: {business.email or '[ADD EMAIL]'} / {business.phone or '[ADD PHONE]'}",
            ],
            needs_verification=[
                "Ensure legal name matches GST, PAN, and Udyam certificates exactly."
            ],
        ),
        BidOutlineSection(
            heading="2. Cover Letter & Submission Reference",
            guidance="Address the bid packet cleanly to the procuring authority.",
            draft_points=[
                f"To: {authority}",
                f"Subject: Bid Submission for {tender_title} (Ref: {ref_no})",
                (
                    f"EMD Reference: {extracted_tender.emd_requirement.value}"
                    if extracted_tender and extracted_tender.emd_requirement
                    else "EMD / MSME Exemption: [VERIFY REQUIREMENT IN TENDER PDF]"
                ),
                (
                    f"Tender Fee: {extracted_tender.tender_fee.value}"
                    if extracted_tender and extracted_tender.tender_fee
                    else "Tender Fee: [VERIFY REQUIREMENT IN TENDER PDF]"
                ),
            ],
            needs_verification=[
                "Confirm whether MSME EMD exemption applies to this specific tender."
            ],
        ),
        BidOutlineSection(
            heading="3. Administrative & Compliance Enclosure Index",
            guidance="Verify each required enclosure is signed, stamped, and valid before upload.",
            draft_points=[
                f"{item.document_name} — [{item.availability_status.replace('_', ' ')}]"
                for item in required_docs
            ]
            or ["No explicit required document list extracted; inspect the tender PDF checklist manually."],
            needs_verification=[
                "Review non-blacklisting affidavit, bid validity undertaking, and board resolution/PoA if applicable."
            ],
        ),
    ]

    edited_notes = str((existing_outline or {}).get("edited_notes") or "")
    return BidDocumentOutline(
        outline_type="administrative",
        title=f"Administrative & Compliance Outline — {tender_title[:180]}",
        sections=sections,
        edited_notes=edited_notes,
    )
