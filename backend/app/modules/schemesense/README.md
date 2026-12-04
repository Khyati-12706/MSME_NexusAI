# SchemeSense module boundary

This module is mounted by the shared FastAPI application at `/api/schemes` and uses the platform's authenticated user and common business profile. Keep SchemeSense endpoints, schemas, and service logic in this package; do not add login/business-account tables or create another app.

Current integration points are `router.py`, `schemas.py`, and `service.py`. The shared contract is documented in `shared/documentation/API_CONTRACTS.md`. Feature work such as curated scheme data, document extraction, eligibility rules, and application tracking is intentionally deferred beyond Phase 1.
