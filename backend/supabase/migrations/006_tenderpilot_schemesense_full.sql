-- =============================================================================
-- MSME Nexus AI — TenderPilot & SchemeSense Full Schema (Member 3)
-- Target: Supabase PostgreSQL
-- Depends on: 001_core_schema.sql, 005_tenderpilot_schemesense_schema.sql
-- =============================================================================

CREATE TABLE IF NOT EXISTS public.tender_documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tender_id UUID REFERENCES public.tenders(id) ON DELETE CASCADE,
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  storage_path TEXT NOT NULL DEFAULT '',
  file_name TEXT NOT NULL,
  extracted_data JSONB NOT NULL DEFAULT '{}'::jsonb,
  extraction_status TEXT NOT NULL DEFAULT 'completed' CHECK (
    extraction_status IN ('pending', 'completed', 'fallback', 'failed')
  ),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tender_documents_business
  ON public.tender_documents (business_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.tender_matches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tender_id UUID NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  match_score NUMERIC(5, 2) NOT NULL DEFAULT 0,
  eligibility_status TEXT NOT NULL,
  eligibility_gaps JSONB NOT NULL DEFAULT '[]'::jsonb,
  match_explanation TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.bid_checklists (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tender_id UUID NOT NULL REFERENCES public.tenders(id) ON DELETE CASCADE,
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  checklist_items JSONB NOT NULL DEFAULT '[]'::jsonb,
  completion_status TEXT NOT NULL DEFAULT 'in_progress',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tender_id, business_id)
);

CREATE TABLE IF NOT EXISTS public.scheme_matches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scheme_id UUID NOT NULL REFERENCES public.government_schemes(id) ON DELETE CASCADE,
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  match_score NUMERIC(5, 2) NOT NULL DEFAULT 0,
  eligibility_status TEXT NOT NULL,
  missing_information JSONB NOT NULL DEFAULT '[]'::jsonb,
  match_explanation TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.scheme_applications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scheme_id UUID NOT NULL REFERENCES public.government_schemes(id) ON DELETE CASCADE,
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  checklist JSONB NOT NULL DEFAULT '[]'::jsonb,
  application_status TEXT NOT NULL DEFAULT 'not_started',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (scheme_id, business_id)
);

ALTER TABLE public.tender_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tender_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bid_checklists ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scheme_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scheme_applications ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Owners manage tender documents" ON public.tender_documents;
CREATE POLICY "Owners manage tender documents"
  ON public.tender_documents FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners manage tender matches" ON public.tender_matches;
CREATE POLICY "Owners manage tender matches"
  ON public.tender_matches FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners manage bid checklists" ON public.bid_checklists;
CREATE POLICY "Owners manage bid checklists"
  ON public.bid_checklists FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners manage scheme matches" ON public.scheme_matches;
CREATE POLICY "Owners manage scheme matches"
  ON public.scheme_matches FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners manage scheme applications" ON public.scheme_applications;
CREATE POLICY "Owners manage scheme applications"
  ON public.scheme_applications FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));
