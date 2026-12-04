# MSME Nexus AI — Shared API Contracts

This document defines the **shared REST API contracts** for the MSME Nexus AI platform so all three developers can build and test independently while staying 100% compatible with the Central AI Orchestrator, shared Supabase PostgreSQL database, and React frontend.

> **Important:** Do not modify shared request/response envelopes without agreement from all three developers.

---

## 1. Global Conventions

### Base URL & Authentication
- Local Backend Base URL: `http://127.0.0.1:8000`
- All authenticated requests require a Supabase JWT Bearer token in the `Authorization` header:
  ```http
  Authorization: Bearer <supabase_access_token>
  ```
- Every module endpoint **must** accept a `business_id` (`UUID`) linking to `public.businesses(id)` and verify ownership using Supabase Row Level Security (`get_supabase_user_client(current_user.access_token)`).

### Standard Module Success Response Envelope
All four specialist module endpoints **must** return this exact top-level structure:

```json
{
  "success": true,
  "module": "supplyguard",
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "result": {},
  "message": "Request processed successfully"
}
```

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `success` | `boolean` | Yes | `true` when the request succeeded |
| `module` | `string` | Yes | `"supplyguard"` \| `"msme_connect"` \| `"tenderpilot"` \| `"schemesense"` |
| `business_id` | `string (UUID)` | Yes | Common `business_id` from `public.businesses` |
| `result` | `object` | Yes | Module-specific structured output payload |
| `message` | `string` | Yes | Human-readable status summary |

### Standard Error Response Format
All endpoints across the platform and all four modules **must** return errors using this format:

```json
{
  "success": false,
  "error_code": "VALIDATION_ERROR",
  "message": "Human-readable explanation of what went wrong.",
  "details": null
}
```

Recommended HTTP status codes:
- `200 OK` — Request processed
- `201 Created` — Resource created
- `400 Bad Request` — Invalid business logic / malformed request
- `401 Unauthorized` — Missing or invalid Bearer JWT
- `404 Not Found` — `business_id` or resource not found (or blocked by RLS)
- `422 Unprocessable Entity` — Pydantic schema validation error
- `502 Bad Gateway` — Upstream LLM provider failure (never fabricate fake AI data)
- `503 Service Unavailable` — Required environment configuration missing

---

## 2. Central Platform Endpoints (Implemented by Lead Developer)

| Endpoint | Method | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `/api/health` | `GET` | Public | Backend service status |
| `/api/health/db` | `GET` | Public | Live Supabase connectivity check |
| `/api/auth/register` | `POST` | Public | Register user via Supabase Auth |
| `/api/auth/login` | `POST` | Public | Login via Supabase Auth |
| `/api/auth/me` | `GET` | Bearer JWT | Get current authenticated user |
| `/api/business/register` | `POST` | Bearer JWT | Create business profile & capabilities |
| `/api/business/me` | `GET` | Bearer JWT | Get current user's primary business |
| `/api/business/profile/{business_id}` | `GET` | Bearer JWT | Get business profile by UUID |
| `/api/business/profile/{business_id}` | `PUT` | Bearer JWT | Update business profile & capabilities |
| `/api/dashboard/overview` | `GET` | Bearer JWT | Dashboard overview & completion score |
| `/api/notifications` | `GET` | Bearer JWT | List business notifications |
| `/api/notifications` | `POST` | Bearer JWT | Create a notification |
| `/api/notifications/{notification_id}/read` | `PATCH` | Bearer JWT | Mark notification as read |
| `/api/orchestrator/execute` | `POST` | Bearer JWT | Central AI Orchestrator routing & execution |
| `/api/orchestrator/providers` | `GET` | Public | Check configured LLM provider status |
| `/api/orchestrator/test-provider` | `POST` | Bearer JWT | Test live LLM provider connectivity |

---

## 3. Module Endpoints (Implemented by Module Teams)

### A. SupplyGuard — `POST /api/supplyguard/analyze`
- **Owner:** Developer 2 (`feature/supplyguard-msme-connect`)
- **Assigned LLM:** Groq (`app.integrations.llm.groq_client.GroqClient`)

#### Request Body
```json
{
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "analysis_type": "supplier_risk",
  "raw_material": "Stainless Steel 316 Rods",
  "current_stock_days": 6,
  "supplier_name": "Metro Metals Pvt Ltd",
  "reported_delay_days": 10,
  "query": "My supplier is delaying raw material delivery. Find another supplier.",
  "constraints": {
    "preferred_states": ["Maharashtra", "Gujarat"],
    "max_lead_time_days": 7
  }
}
```

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `business_id` | `UUID` | Yes | Business profile ID |
| `analysis_type` | `string` | Yes | `"inventory_check"` \| `"supplier_risk"` \| `"alternative_suppliers"` \| `"procurement_plan"` |
| `raw_material` | `string` | No | Material under review |
| `current_stock_days` | `integer` | No | Days of inventory remaining |
| `supplier_name` | `string` | No | Existing supplier experiencing issues |
| `reported_delay_days` | `integer` | No | Delay duration in days |
| `query` | `string` | Yes | Natural-language request or orchestrator prompt |
| `constraints` | `object` | No | Location, budget, or lead-time preferences |

#### Response (`result` object)
```json
{
  "success": true,
  "module": "supplyguard",
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "result": {
    "risk_level": "high",
    "risk_summary": "6 days of stock remaining against a 10-day delay creates a 4-day stockout gap.",
    "inventory_status": {
      "material": "Stainless Steel 316 Rods",
      "days_remaining": 6,
      "recommended_reorder_quantity": "2.5 Tons"
    },
    "alternative_suppliers": [
      {
        "supplier_name": "Western Alloys Co.",
        "location": "Pune, Maharashtra",
        "estimated_lead_time_days": 4,
        "match_reason": "Supplies SS 316 rods within target state and lead time."
      }
    ],
    "recommended_actions": [
      "Request interim buffer stock quote from Western Alloys Co.",
      "Do not issue purchase order without authorized approval."
    ],
    "model_provider": "groq"
  },
  "message": "Request processed successfully"
}
```

---

### B. MSME Connect — `POST /api/msme/match`
- **Owner:** Developer 2 (`feature/supplyguard-msme-connect`)
- **Assigned LLM:** Groq (`app.integrations.llm.groq_client.GroqClient`)

#### Request Body
```json
{
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "match_type": "collaboration",
  "query": "Find precision surface-treatment partners in Pune or Nashik.",
  "filters": {
    "state": "Maharashtra",
    "category": "Manufacturing",
    "required_capabilities": ["Surface Heat Treatment", "Anodizing"]
  },
  "limit": 5
}
```

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `business_id` | `UUID` | Yes | Requesting business UUID |
| `match_type` | `string` | Yes | `"supplier"` \| `"buyer"` \| `"collaboration"` |
| `query` | `string` | Yes | Collaboration requirement description |
| `filters` | `object` | No | Optional state, category, and capability filters |
| `limit` | `integer` | No | Max matches to return (default `5`) |

#### Response (`result` object)
```json
{
  "success": true,
  "module": "msme_connect",
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "result": {
    "matches": [
      {
        "partner_business_id": "9f1c2e78-1111-4444-8888-222233334444",
        "business_name": "Sahyadri Heat Treaters LLP",
        "location": "Bhosari MIDC, Pune, Maharashtra",
        "match_score": 0.89,
        "matching_capabilities": ["Surface Heat Treatment"],
        "collaboration_reason": "Complements CNC shaft production with nearby heat treatment capacity."
      }
    ],
    "total_matches": 1,
    "model_provider": "groq"
  },
  "message": "Request processed successfully"
}
```

---

### C. TenderPilot — `POST /api/tenders/analyze`
- **Owner:** Developer 3 (`feature/tenderpilot-schemesense`)
- **Assigned LLM:** Google Gemini (`app.integrations.llm.gemini_client.GeminiClient`)

#### Request Body
```json
{
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "action": "analyze",
  "query": "Find and evaluate CNC component tenders suitable for my business.",
  "tender_reference": "GEM/2026/B/123456",
  "document_id": null,
  "tender_text": null
}
```

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `business_id` | `UUID` | Yes | Business profile UUID |
| `action` | `string` | Yes | `"discover"` \| `"extract"` \| `"analyze"` \| `"bid_checklist"` |
| `query` | `string` | Yes | User prompt or search criteria |
| `tender_reference` | `string` | No | Optional GeM / eProcure tender ID |
| `document_id` | `UUID` | No | Optional UUID from `public.business_documents` (Supabase Storage) |
| `tender_text` | `string` | No | Optional extracted text if provided directly |

#### Response (`result` object)
```json
{
  "success": true,
  "module": "tenderpilot",
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "result": {
    "tender_summary": {
      "tender_id": "GEM/2026/B/123456",
      "title": "Not specified",
      "issuing_authority": "Not specified",
      "submission_deadline": "Not specified"
    },
    "eligibility_assessment": {
      "eligible": false,
      "status": "insufficient_business_information",
      "confidence": "not_assessed",
      "matched_criteria": [],
      "gaps": []
    },
    "required_documents": [],
    "model_provider": "gemini"
  },
  "message": "Request processed successfully"
}
```

#### Phase 3 extraction and matching

`POST /api/tenders/extract` accepts an authenticated business ID and exactly one source: an owned `document_id` for a previously uploaded private tender PDF, or `tender_text` (50–15,000 characters). Stored PDFs are resolved through the owner-scoped `business_documents` row and downloaded from the private Storage bucket; clients cannot submit a storage path. Gemini returns structured fields that are validated by Pydantic and retain source page/quote evidence where available. Missing source facts remain null/empty. The original PDF is retained if Gemini fails. Apply migration 007 before extracting documents.

`POST /api/tenders/match` accepts `business_id` and a validated `tender` object in the same extraction schema. Matching and eligibility checks use deterministic Python rules; hard mandatory failures are reported separately from the 0–100 relevance score, and unknown business information never counts as a pass. Responses include `match_score`, `score_coverage`, factor explanations, criterion assessments, source citations, and a non-guarantee disclaimer. The result is informational only and must be checked against the official tender.

---

### D. SchemeSense — `POST /api/schemes/match`
- **Owner:** Developer 3 (`feature/tenderpilot-schemesense`)
- **Assigned LLM:** Google Gemini (`app.integrations.llm.gemini_client.GeminiClient`)

#### Request Body
```json
{
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "query": "Which central and Maharashtra schemes support CNC machinery upgrades?",
  "scheme_focus": ["technology_upgrade", "credit_guarantee"],
  "document_id": null
}
```

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `business_id` | `UUID` | Yes | Business profile UUID |
| `query` | `string` | Yes | Scheme discovery or eligibility question |
| `scheme_focus` | `string[]` | No | Optional category filters |
| `document_id` | `UUID` | No | Optional UUID from `public.business_documents` |

#### Response (`result` object)
```json
{
  "success": true,
  "module": "schemesense",
  "business_id": "550e8400-e29b-41d4-a716-446655440000",
  "result": {
    "matched_schemes": [
      {
        "scheme_name": "CGTMSE Credit Guarantee Scheme",
        "authority": "Ministry of MSME & SIDBI",
        "eligibility_status": "likely_eligible",
        "benefits_summary": "Collateral-free credit guarantee coverage for micro and small enterprises.",
        "application_deadline": "Ongoing",
        "document_checklist": [
          "Udyam Registration Certificate",
          "Business Project Report",
          "Bank KYC & Sanction Request"
        ]
      }
    ],
    "total_matched": 1,
    "model_provider": "gemini"
  },
  "message": "Request processed successfully"
}
```

---

## 4. Integrating Completed Modules with the Central Orchestrator

Once Developer 2 or Developer 3 finishes a module endpoint:
1. Mount the module router in `backend/app/main.py` under `/api`.
2. Update `MODULE_REGISTRY` in `backend/app/agents/orchestrator.py` (set `connected=True` and dispatch the request with `business_id` and `user_query`).
3. Log all LLM calls via `app.integrations.llm.factory.log_ai_execution` into `public.ai_execution_logs`.
4. Never perform external tender submissions, procurement purchases, or legal/financial commitments without explicit authorized user approval.

