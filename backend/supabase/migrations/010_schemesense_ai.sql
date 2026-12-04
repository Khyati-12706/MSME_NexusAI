-- =============================================================================
-- MSME Nexus AI — SchemeSense Phase 6: Document Extraction & Eligibility Matching
-- Depends on: 001_core_schema.sql, 002_future_module_integration.sql,
--             005_tenderpilot_schemesense_schema.sql,
--             008_tenderpilot_bid_assistance.sql, 009_schemesense_foundation.sql
-- =============================================================================

-- 1. Link SchemeSense documents to government_schemes and allow owner metadata updates
ALTER TABLE public.business_documents
  ADD COLUMN IF NOT EXISTS scheme_id UUID
    REFERENCES public.government_schemes(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_business_documents_scheme_id
  ON public.business_documents (scheme_id)
  WHERE scheme_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_business_documents_schemesense_extraction
  ON public.business_documents (business_id, extraction_status, created_at DESC)
  WHERE module_name = 'schemesense';

DROP POLICY IF EXISTS "SchemeSense owners can update extraction metadata"
  ON public.business_documents;
CREATE POLICY "SchemeSense owners can update extraction metadata"
  ON public.business_documents FOR UPDATE
  USING (
    module_name = 'schemesense'
    AND public.is_business_owner(business_id)
  )
  WITH CHECK (
    module_name = 'schemesense'
    AND public.is_business_owner(business_id)
  );

-- 2. Phase 6 Table: public.scheme_matches
-- Stores deterministic 0-100 recommendation scores, mandatory eligibility separation,
-- missing information, and missing document checks per business and scheme.
CREATE TABLE IF NOT EXISTS public.scheme_matches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scheme_id UUID NOT NULL REFERENCES public.government_schemes(id) ON DELETE CASCADE,
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  match_score INTEGER NOT NULL DEFAULT 0 CHECK (match_score >= 0 AND match_score <= 100),
  score_coverage INTEGER NOT NULL DEFAULT 0 CHECK (score_coverage >= 0 AND score_coverage <= 100),
  eligibility_status TEXT NOT NULL DEFAULT 'insufficient_information'
    CHECK (
      eligibility_status IN (
        'potentially_eligible',
        'potentially_eligible_verification_required',
        'eligibility_gap_identified',
        'insufficient_information',
        'appears_ineligible_based_on_stated_conditions'
      )
    ),
  factors JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(factors) = 'array'),
  criteria JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(criteria) = 'array'),
  missing_information JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(missing_information) = 'array'),
  missing_documents JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(missing_documents) = 'array'),
  recommendation_reasons TEXT[] NOT NULL DEFAULT '{}',
  match_explanation TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (business_id, scheme_id)
);

CREATE INDEX IF NOT EXISTS idx_scheme_matches_business_score
  ON public.scheme_matches (business_id, match_score DESC, updated_at DESC);

DROP TRIGGER IF EXISTS trg_scheme_matches_updated_at ON public.scheme_matches;
CREATE TRIGGER trg_scheme_matches_updated_at
  BEFORE UPDATE ON public.scheme_matches
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.scheme_matches ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Owners can manage scheme matches"
  ON public.scheme_matches;
CREATE POLICY "Owners can manage scheme matches"
  ON public.scheme_matches FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));
