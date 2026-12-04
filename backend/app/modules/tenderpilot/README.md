# TenderPilot module boundary

This module is mounted by the shared FastAPI application at `/api/tenders` and uses the platform's authenticated user and common business profile. Keep TenderPilot endpoints, schemas, and service logic in this package; do not add login/business-account tables or create another app.

Current endpoints include business-scoped tender listing/filtering, tender details, clearly labelled synthetic demo import, private PDF upload, validated Gemini extraction, and deterministic eligibility matching. Extraction accepts an owned uploaded `document_id` or supplied tender text. The PDF stays in the shared private `msme-documents` bucket; only its structured, validated extraction is saved to `business_documents.extracted_data`.

Demo records have `DEMO-` references, `is_simulated=true`, no claimed source URL, no value, and no deadline. They must not be presented as live government opportunities. Apply migrations 001–007 in order; migration 007 is required for extraction status and structured data persistence. Eligibility is informational only: missing profile facts remain unknown, and the score cannot override a failed mandatory criterion. The shared API envelope and authentication/business ownership rules are documented in `shared/documentation/API_CONTRACTS.md`.
