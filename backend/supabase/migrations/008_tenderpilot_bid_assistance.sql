-- =============================================================================
-- MSME Nexus AI — TenderPilot Phase 4: Bid Assistance & Extraction Fallback
-- Depends on: 001_core_schema.sql, 002_future_module_integration.sql,
--             005_tenderpilot_schemesense_schema.sql,
--             006_tenderpilot_discovery_and_documents.sql,
--             007_tenderpilot_extraction_metadata.sql
-- =============================================================================

-- 1. Allow 'fallback' extraction_status in business_documents when Gemini falls back locally
DO $$
DECLARE
  constraint_name TEXT;
BEGIN
  SELECT c.conname INTO constraint_name
  FROM pg_constraint c
  JOIN pg_class t ON c.conrelid = t.oid
  JOIN pg_namespace n ON t.relnamespace = n.oid
  WHERE n.nspname = 'public'
    AND t.relname = 'business_documents'
    AND c.contype = 'c'
    AND pg_get_constraintdef(c.oid) ILIKE '%extraction_status%';

  IF constraint_name IS NOT NULL THEN
    EXECUTE format('ALTER TABLE public.business_documents DROP CONSTRAINT %I', constraint_name);
  END IF;
END $$;

ALTER TABLE public.business_documents
  ADD CONSTRAINT business_documents_extraction_status_check
  CHECK (extraction_status IN ('not_started', 'processing', 'completed', 'fallback', 'failed'));

-- 2. Phase 4 Table: public.tender_bid_workspaces
-- Persists saved tenders, bid preparation checklists, required document statuses,
-- missing document findings, and user-reviewed technical/administrative outlines.
CREATE TABLE IF NOT EXISTS public.tender_bid_workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  tender_id UUID NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
  document_id UUID REFERENCES public.business_documents(id) ON DELETE SET NULL,
  is_saved BOOLEAN NOT NULL DEFAULT TRUE,
  bid_status TEXT NOT NULL DEFAULT 'preparing'
    CHECK (bid_status IN ('watching', 'preparing', 'ready_for_review', 'submitted_offline', 'archived')),
  preparation_checklist JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(preparation_checklist) = 'array'),
  required_documents_checklist JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(required_documents_checklist) = 'array'),
  missing_documents JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(missing_documents) = 'array'),
  technical_outline JSONB NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(technical_outline) = 'object'),
  administrative_outline JSONB NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(administrative_outline) = 'object'),
  notes TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (business_id, tender_id)
);

CREATE INDEX IF NOT EXISTS idx_tender_bid_workspaces_business_saved
  ON public.tender_bid_workspaces (business_id, is_saved, updated_at DESC);

DROP TRIGGER IF EXISTS trg_tender_bid_workspaces_updated_at ON public.tender_bid_workspaces;
CREATE TRIGGER trg_tender_bid_workspaces_updated_at
  BEFORE UPDATE ON public.tender_bid_workspaces
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.tender_bid_workspaces ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Owners can manage tender bid workspaces"
  ON public.tender_bid_workspaces;
CREATE POLICY "Owners can manage tender bid workspaces"
  ON public.tender_bid_workspaces FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));
