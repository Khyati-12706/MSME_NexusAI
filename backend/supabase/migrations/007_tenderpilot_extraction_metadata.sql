-- =============================================================================
-- MSME Nexus AI — TenderPilot structured extraction metadata
-- Depends on: 001_core_schema.sql, 002_future_module_integration.sql,
--             005_tenderpilot_schemesense_schema.sql,
--             006_tenderpilot_discovery_and_documents.sql
-- =============================================================================

ALTER TABLE public.business_documents
  ADD COLUMN IF NOT EXISTS extraction_status TEXT NOT NULL DEFAULT 'not_started'
    CHECK (extraction_status IN ('not_started', 'processing', 'completed', 'failed')),
  ADD COLUMN IF NOT EXISTS extracted_data JSONB
    CHECK (extracted_data IS NULL OR jsonb_typeof(extracted_data) = 'object'),
  ADD COLUMN IF NOT EXISTS extraction_error TEXT;

CREATE INDEX IF NOT EXISTS idx_business_documents_tenderpilot_extraction
  ON public.business_documents (business_id, extraction_status, created_at DESC)
  WHERE module_name = 'tenderpilot';

-- Keep the existing shared document policies intact; grant update access only
-- for TenderPilot-owned metadata rows and continue to enforce business ownership.
DROP POLICY IF EXISTS "TenderPilot owners can update extraction metadata"
  ON public.business_documents;
CREATE POLICY "TenderPilot owners can update extraction metadata"
  ON public.business_documents FOR UPDATE
  USING (
    module_name = 'tenderpilot'
    AND public.is_business_owner(business_id)
  )
  WITH CHECK (
    module_name = 'tenderpilot'
    AND public.is_business_owner(business_id)
  );
