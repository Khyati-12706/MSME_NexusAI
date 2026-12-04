-- =============================================================================
-- MSME Nexus AI — Phase 2: Future Module Integration & Storage Foundation
-- Target: Supabase PostgreSQL + Supabase Storage
--
-- Purpose:
--   1. Provide shared document metadata storage (business_documents) and a
--      private Supabase Storage bucket (msme-documents) for TenderPilot,
--      SchemeSense, SupplyGuard, and MSME Connect.
--   2. Establish the standard foreign-key and RLS conventions for the other
--      two module developers (do NOT implement module tables here).
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Shared Table: public.business_documents
-- Tracks PDFs/files uploaded to Supabase Storage across all modules.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.business_documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  module_name TEXT NOT NULL CHECK (
    module_name IN ('platform', 'supplyguard', 'tenderpilot', 'msme_connect', 'schemesense')
  ),
  document_type TEXT NOT NULL,
  storage_bucket TEXT NOT NULL DEFAULT 'msme-documents',
  storage_path TEXT NOT NULL,
  file_name TEXT NOT NULL,
  mime_type TEXT NOT NULL DEFAULT 'application/pdf',
  file_size_bytes BIGINT,
  uploaded_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_business_documents_business_module
  ON public.business_documents (business_id, module_name, created_at DESC);

ALTER TABLE public.business_documents ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Owners can view their business documents" ON public.business_documents;
CREATE POLICY "Owners can view their business documents"
  ON public.business_documents FOR SELECT
  USING (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can insert their business documents" ON public.business_documents;
CREATE POLICY "Owners can insert their business documents"
  ON public.business_documents FOR INSERT
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can delete their business documents" ON public.business_documents;
CREATE POLICY "Owners can delete their business documents"
  ON public.business_documents FOR DELETE
  USING (public.is_business_owner(business_id));

-- -----------------------------------------------------------------------------
-- Private Storage Bucket: msme-documents
-- Files must be stored under "<business_id>/<module_name>/<filename>" so RLS
-- can enforce ownership by the first path folder segment.
-- -----------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public)
VALUES ('msme-documents', 'msme-documents', FALSE)
ON CONFLICT (id) DO NOTHING;

DROP POLICY IF EXISTS "Owners can read own business storage objects" ON storage.objects;
CREATE POLICY "Owners can read own business storage objects"
  ON storage.objects FOR SELECT
  TO authenticated
  USING (
    bucket_id = 'msme-documents'
    AND (storage.foldername(name))[1] ~ '^[0-9a-fA-F-]{36}$'
    AND public.is_business_owner(((storage.foldername(name))[1])::UUID)
  );

DROP POLICY IF EXISTS "Owners can upload own business storage objects" ON storage.objects;
CREATE POLICY "Owners can upload own business storage objects"
  ON storage.objects FOR INSERT
  TO authenticated
  WITH CHECK (
    bucket_id = 'msme-documents'
    AND (storage.foldername(name))[1] ~ '^[0-9a-fA-F-]{36}$'
    AND public.is_business_owner(((storage.foldername(name))[1])::UUID)
  );

DROP POLICY IF EXISTS "Owners can delete own business storage objects" ON storage.objects;
CREATE POLICY "Owners can delete own business storage objects"
  ON storage.objects FOR DELETE
  TO authenticated
  USING (
    bucket_id = 'msme-documents'
    AND (storage.foldername(name))[1] ~ '^[0-9a-fA-F-]{36}$'
    AND public.is_business_owner(((storage.foldername(name))[1])::UUID)
  );

-- =============================================================================
-- TEMPLATE FOR FUTURE MODULE DEVELOPERS (DO NOT RUN AS-IS)
--
-- Developer A (SupplyGuard + MSME Connect): add 003_supplyguard_msme_connect.sql
-- Developer B (TenderPilot + SchemeSense):  add 004_tenderpilot_schemesense.sql
--
-- Every module table MUST:
--   1. Use UUID primary keys: id UUID PRIMARY KEY DEFAULT gen_random_uuid()
--   2. Reference public.businesses(id) ON DELETE CASCADE via business_id
--   3. Enable Row Level Security: ALTER TABLE public.<table_name> ENABLE ROW LEVEL SECURITY;
--   4. Reuse public.is_business_owner(business_id) in RLS policies
-- =============================================================================

