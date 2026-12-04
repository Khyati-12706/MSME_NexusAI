# Supabase Setup Instructions

This folder contains SQL migrations for the **MSME Nexus AI** Supabase PostgreSQL database, Row Level Security (RLS) policies, Realtime configuration, and Supabase Storage setup.

## 1. Create a Supabase Project

1. Sign in at https://supabase.com and create a new project (e.g., `msme-nexus-ai`).
2. Save the database password securely.

## 2. Run SQL Migrations

Open your Supabase project dashboard -> **SQL Editor** -> **New Query**, and run the migration scripts in order:

1. `backend/supabase/migrations/001_core_schema.sql`
   - Creates `public.users`, `public.businesses`, `public.business_capabilities`, `public.notifications`, and `public.ai_execution_logs`.
   - Adds UUID primary keys, foreign keys, indexes, `auth.users` sync trigger, `is_business_owner(uuid)` helper, RLS policies, and Realtime publication on `notifications`.
2. `backend/supabase/migrations/002_future_module_integration.sql`
   - Creates `public.business_documents` and the private `msme-documents` Supabase Storage bucket with owner-scoped storage RLS policies.
3. `backend/supabase/migrations/003_supplyguard_schema.sql`
4. `backend/supabase/migrations/004_msme_connect_schema.sql`
5. `backend/supabase/migrations/005_tenderpilot_schemesense_schema.sql`
6. `backend/supabase/migrations/006_tenderpilot_discovery_and_documents.sql`
   - Adds TenderPilot discovery metadata, filter indexes, and an optional tender link to the shared private document metadata table.
7. `backend/supabase/migrations/007_tenderpilot_extraction_metadata.sql`
   - Adds owner-scoped extraction status, validated structured JSON metadata, and failure status for TenderPilot document extraction.

Apply every migration once, in numeric order. Migrations 006-007 reuse the existing private `msme-documents` bucket; uploaded tender PDFs are stored under `<business_id>/tenderpilot/` and are never exposed using public URLs. Apply migration 007 before using the TenderPilot extraction endpoint.

## 3. Configure Backend Environment Variables

In your Supabase project dashboard -> **Project Settings** -> **API**:

1. Copy **Project URL** -> `SUPABASE_URL`
2. Copy **anon public** key -> `SUPABASE_ANON_KEY`
3. Copy **service_role** key -> `SUPABASE_SERVICE_ROLE_KEY`

Paste these values into `backend/.env` (never commit `.env` to Git, and never place `SUPABASE_SERVICE_ROLE_KEY` in `frontend/.env` or frontend code).

## 4. Verify Connection from FastAPI

Start the backend server and visit or query:

- `GET http://127.0.0.1:8000/api/health` (`supabase_configured` should become `true`)
- `GET http://127.0.0.1:8000/api/health/db` (should return `"status": "connected"` and `"reachable": true`)

