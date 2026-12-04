-- =============================================================================
-- MSME Nexus AI - SchemeSense Phase 7: Application Assistance
-- Depends on: 001_core_schema.sql, 009_schemesense_foundation.sql,
--             010_schemesense_ai.sql
-- =============================================================================

CREATE TABLE IF NOT EXISTS public.scheme_application_workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  scheme_id UUID NOT NULL REFERENCES public.government_schemes(id) ON DELETE CASCADE,
  document_id UUID REFERENCES public.business_documents(id) ON DELETE SET NULL,
  is_saved BOOLEAN NOT NULL DEFAULT TRUE,
  application_status TEXT NOT NULL DEFAULT 'watching'
    CHECK (application_status IN (
      'watching',
      'preparing',
      'ready_for_review',
      'submitted_offline',
      'archived'
    )),
  application_checklist JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(application_checklist) = 'array'),
  required_documents_checklist JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(required_documents_checklist) = 'array'),
  progress_percent INTEGER NOT NULL DEFAULT 0
    CHECK (progress_percent >= 0 AND progress_percent <= 100),
  target_submission_date DATE,
  notes TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (business_id, scheme_id)
);

CREATE INDEX IF NOT EXISTS idx_scheme_application_workspaces_business_saved
  ON public.scheme_application_workspaces (business_id, is_saved, updated_at DESC);

DROP TRIGGER IF EXISTS trg_scheme_application_workspaces_updated_at
  ON public.scheme_application_workspaces;
CREATE TRIGGER trg_scheme_application_workspaces_updated_at
  BEFORE UPDATE ON public.scheme_application_workspaces
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.scheme_application_workspaces ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Owners can manage scheme application_workspaces"
  ON public.scheme_application_workspaces;
CREATE POLICY "Owners can manage scheme application_workspaces"
  ON public.scheme_application_workspaces FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));
