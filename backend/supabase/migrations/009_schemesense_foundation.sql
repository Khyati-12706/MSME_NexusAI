-- =============================================================================
-- MSME Nexus AI — SchemeSense Phase 5: Scheme Database & Discovery Fields
-- Depends on: 001_core_schema.sql, 005_tenderpilot_schemesense_schema.sql
-- =============================================================================

ALTER TABLE public.government_schemes
  ADD COLUMN IF NOT EXISTS scheme_code TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS department TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS description TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS target_beneficiaries TEXT[] NOT NULL DEFAULT '{}',
  ADD COLUMN IF NOT EXISTS industry TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS business_size_requirements TEXT[] NOT NULL DEFAULT '{}',
  ADD COLUMN IF NOT EXISTS location_requirements TEXT NOT NULL DEFAULT 'All India',
  ADD COLUMN IF NOT EXISTS state TEXT,
  ADD COLUMN IF NOT EXISTS financial_conditions TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS required_registrations TEXT[] NOT NULL DEFAULT '{}',
  ADD COLUMN IF NOT EXISTS eligibility_conditions JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(eligibility_conditions) = 'array'),
  ADD COLUMN IF NOT EXISTS application_procedure TEXT NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS application_deadline_date DATE,
  ADD COLUMN IF NOT EXISTS official_source_url TEXT,
  ADD COLUMN IF NOT EXISTS last_verified_at DATE,
  ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'unverified'
    CHECK (status IN ('current', 'closed', 'upcoming', 'unverified')),
  ADD COLUMN IF NOT EXISTS source_type TEXT NOT NULL DEFAULT 'curated'
    CHECK (source_type IN ('official', 'curated', 'user_upload', 'unverified'));

CREATE INDEX IF NOT EXISTS idx_government_schemes_business_status_category
  ON public.government_schemes (business_id, status, category);

CREATE INDEX IF NOT EXISTS idx_government_schemes_business_code
  ON public.government_schemes (business_id, scheme_code);
