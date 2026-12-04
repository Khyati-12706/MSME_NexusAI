-- =============================================================================
-- MSME Nexus AI — TenderPilot discovery fields and private PDF metadata
-- Depends on: 001_core_schema.sql, 002_future_module_integration.sql,
--             005_tenderpilot_schemesense_schema.sql
-- =============================================================================

ALTER TABLE public.tenders
  ADD COLUMN IF NOT EXISTS department TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS location TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS state TEXT,
  ADD COLUMN IF NOT EXISTS industry TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS estimated_value NUMERIC(16, 2)
    CHECK (estimated_value IS NULL OR estimated_value >= 0),
  ADD COLUMN IF NOT EXISTS publication_date DATE,
  ADD COLUMN IF NOT EXISTS submission_deadline_date DATE,
  ADD COLUMN IF NOT EXISTS source_url TEXT,
  ADD COLUMN IF NOT EXISTS source_type TEXT NOT NULL DEFAULT 'unverified'
    CHECK (source_type IN ('official', 'demo', 'user_upload', 'unverified')),
  ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'unknown'
    CHECK (status IN ('open', 'closed', 'cancelled', 'unknown')),
  ADD COLUMN IF NOT EXISTS description TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_tenders_business_status_deadline
  ON public.tenders (business_id, status, submission_deadline_date);

CREATE INDEX IF NOT EXISTS idx_tenders_business_industry_state
  ON public.tenders (business_id, industry, state);

-- Reuse the shared private msme-documents bucket and business_documents table.
-- Migration 002 already applies owner-scoped RLS to that table and bucket paths.
ALTER TABLE public.business_documents
  ADD COLUMN IF NOT EXISTS tender_id UUID
    REFERENCES public.tenders(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_business_documents_tender_id
  ON public.business_documents (tender_id)
  WHERE tender_id IS NOT NULL;