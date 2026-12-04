-- =============================================================================
-- MSME Nexus AI — TenderPilot & SchemeSense Database Schema
-- Target: Supabase PostgreSQL
-- Depends on: 001_core_schema.sql (public.businesses, public.is_business_owner)
-- =============================================================================

CREATE TABLE IF NOT EXISTS public.tenders (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  tender_reference TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL,
  issuing_authority TEXT NOT NULL DEFAULT '',
  submission_deadline TEXT NOT NULL DEFAULT '',
  eligible BOOLEAN NOT NULL DEFAULT FALSE,
  confidence TEXT NOT NULL DEFAULT 'medium',
  matched_criteria TEXT[] NOT NULL DEFAULT '{}',
  gaps TEXT[] NOT NULL DEFAULT '{}',
  required_documents TEXT[] NOT NULL DEFAULT '{}',
  is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tenders_business_created
  ON public.tenders (business_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.government_schemes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  scheme_name TEXT NOT NULL,
  authority TEXT NOT NULL DEFAULT '',
  eligibility_status TEXT NOT NULL DEFAULT 'likely_eligible',
  benefits_summary TEXT NOT NULL DEFAULT '',
  application_deadline TEXT NOT NULL DEFAULT 'Ongoing',
  document_checklist TEXT[] NOT NULL DEFAULT '{}',
  is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_government_schemes_business_created
  ON public.government_schemes (business_id, created_at DESC);

ALTER TABLE public.tenders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.government_schemes ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Owners can manage tenders" ON public.tenders;
CREATE POLICY "Owners can manage tenders"
  ON public.tenders FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can manage government schemes" ON public.government_schemes;
CREATE POLICY "Owners can manage government schemes"
  ON public.government_schemes FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));
