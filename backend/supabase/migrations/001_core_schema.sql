-- =============================================================================
-- MSME Nexus AI — Phase 2: Core Database Schema & Row Level Security
-- Target: Supabase PostgreSQL
-- =============================================================================

-- 1. Extensions
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 2. Shared trigger function to automatically update updated_at timestamps
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$;

-- -----------------------------------------------------------------------------
-- Table: public.users
-- Mirrors Supabase Auth users (auth.users) without storing any passwords.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.users (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email TEXT NOT NULL UNIQUE,
  full_name TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_users_updated_at ON public.users;
CREATE TRIGGER trg_users_updated_at
  BEFORE UPDATE ON public.users
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

-- Automatically sync newly registered Supabase Auth users into public.users
CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  INSERT INTO public.users (id, email, full_name)
  VALUES (
    NEW.id,
    COALESCE(NEW.email, ''),
    COALESCE(NEW.raw_user_meta_data ->> 'full_name', '')
  )
  ON CONFLICT (id) DO UPDATE
    SET email = EXCLUDED.email,
        full_name = CASE
          WHEN EXCLUDED.full_name <> '' THEN EXCLUDED.full_name
          ELSE public.users.full_name
        END;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW
  EXECUTE FUNCTION public.handle_new_auth_user();

-- -----------------------------------------------------------------------------
-- Table: public.businesses
-- Central business profile shared across all four MSME Nexus AI modules.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.businesses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  business_name TEXT NOT NULL,
  owner_name TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  registration_type TEXT NOT NULL,
  udyam_number TEXT,
  industry TEXT NOT NULL,
  category TEXT NOT NULL,
  business_size TEXT NOT NULL,
  location TEXT NOT NULL,
  state TEXT NOT NULL,
  district TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_businesses_updated_at ON public.businesses;
CREATE TRIGGER trg_businesses_updated_at
  BEFORE UPDATE ON public.businesses
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

-- -----------------------------------------------------------------------------
-- Table: public.business_capabilities
-- Manufacturing, service, capacity, machinery, and raw material profile.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.business_capabilities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL UNIQUE REFERENCES public.businesses(id) ON DELETE CASCADE,
  products TEXT[] NOT NULL DEFAULT '{}',
  services TEXT[] NOT NULL DEFAULT '{}',
  production_capacity TEXT NOT NULL DEFAULT '',
  machinery TEXT[] NOT NULL DEFAULT '{}',
  raw_materials TEXT[] NOT NULL DEFAULT '{}',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_business_capabilities_updated_at ON public.business_capabilities;
CREATE TRIGGER trg_business_capabilities_updated_at
  BEFORE UPDATE ON public.business_capabilities
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

-- -----------------------------------------------------------------------------
-- Table: public.notifications
-- Platform-wide and module-specific alerts for each business.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  message TEXT NOT NULL,
  notification_type TEXT NOT NULL DEFAULT 'info',
  source_module TEXT NOT NULL DEFAULT 'platform',
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -----------------------------------------------------------------------------
-- Table: public.ai_execution_logs
-- Audit log for multi-LLM orchestrator and module AI executions.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.ai_execution_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  task_type TEXT NOT NULL,
  model_provider TEXT NOT NULL,
  model_name TEXT NOT NULL,
  execution_status TEXT NOT NULL,
  module_name TEXT,
  latency_ms INTEGER,
  error_message TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -----------------------------------------------------------------------------
-- Indexes for query performance
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_businesses_owner_id
  ON public.businesses (owner_id);

CREATE INDEX IF NOT EXISTS idx_businesses_industry_state
  ON public.businesses (industry, state);

CREATE INDEX IF NOT EXISTS idx_business_capabilities_business_id
  ON public.business_capabilities (business_id);

CREATE INDEX IF NOT EXISTS idx_notifications_business_created
  ON public.notifications (business_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_notifications_unread
  ON public.notifications (business_id, is_read)
  WHERE is_read = FALSE;

CREATE INDEX IF NOT EXISTS idx_ai_execution_logs_business_created
  ON public.ai_execution_logs (business_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_ai_execution_logs_provider_status
  ON public.ai_execution_logs (model_provider, execution_status);

-- -----------------------------------------------------------------------------
-- Helper function for RLS ownership verification
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.is_business_owner(target_business_id UUID)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.businesses b
    WHERE b.id = target_business_id
      AND b.owner_id = auth.uid()
  );
$$;

-- -----------------------------------------------------------------------------
-- Row Level Security (RLS)
-- -----------------------------------------------------------------------------
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.businesses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.business_capabilities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_execution_logs ENABLE ROW LEVEL SECURITY;

-- Policies: public.users
DROP POLICY IF EXISTS "Users can view own profile" ON public.users;
CREATE POLICY "Users can view own profile"
  ON public.users FOR SELECT
  USING (auth.uid() = id);

DROP POLICY IF EXISTS "Users can insert own profile" ON public.users;
CREATE POLICY "Users can insert own profile"
  ON public.users FOR INSERT
  WITH CHECK (auth.uid() = id);

DROP POLICY IF EXISTS "Users can update own profile" ON public.users;
CREATE POLICY "Users can update own profile"
  ON public.users FOR UPDATE
  USING (auth.uid() = id)
  WITH CHECK (auth.uid() = id);

-- Policies: public.businesses
DROP POLICY IF EXISTS "Owners can view their businesses" ON public.businesses;
CREATE POLICY "Owners can view their businesses"
  ON public.businesses FOR SELECT
  USING (auth.uid() = owner_id);

DROP POLICY IF EXISTS "Owners can create their businesses" ON public.businesses;
CREATE POLICY "Owners can create their businesses"
  ON public.businesses FOR INSERT
  WITH CHECK (auth.uid() = owner_id);

DROP POLICY IF EXISTS "Owners can update their businesses" ON public.businesses;
CREATE POLICY "Owners can update their businesses"
  ON public.businesses FOR UPDATE
  USING (auth.uid() = owner_id)
  WITH CHECK (auth.uid() = owner_id);

DROP POLICY IF EXISTS "Owners can delete their businesses" ON public.businesses;
CREATE POLICY "Owners can delete their businesses"
  ON public.businesses FOR DELETE
  USING (auth.uid() = owner_id);

-- Policies: public.business_capabilities
DROP POLICY IF EXISTS "Owners can view their business capabilities" ON public.business_capabilities;
CREATE POLICY "Owners can view their business capabilities"
  ON public.business_capabilities FOR SELECT
  USING (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can create their business capabilities" ON public.business_capabilities;
CREATE POLICY "Owners can create their business capabilities"
  ON public.business_capabilities FOR INSERT
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can update their business capabilities" ON public.business_capabilities;
CREATE POLICY "Owners can update their business capabilities"
  ON public.business_capabilities FOR UPDATE
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can delete their business capabilities" ON public.business_capabilities;
CREATE POLICY "Owners can delete their business capabilities"
  ON public.business_capabilities FOR DELETE
  USING (public.is_business_owner(business_id));

-- Policies: public.notifications
DROP POLICY IF EXISTS "Owners can view their business notifications" ON public.notifications;
CREATE POLICY "Owners can view their business notifications"
  ON public.notifications FOR SELECT
  USING (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can create their business notifications" ON public.notifications;
CREATE POLICY "Owners can create their business notifications"
  ON public.notifications FOR INSERT
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can update their business notifications" ON public.notifications;
CREATE POLICY "Owners can update their business notifications"
  ON public.notifications FOR UPDATE
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can delete their business notifications" ON public.notifications;
CREATE POLICY "Owners can delete their business notifications"
  ON public.notifications FOR DELETE
  USING (public.is_business_owner(business_id));

-- Policies: public.ai_execution_logs
DROP POLICY IF EXISTS "Owners can view their AI execution logs" ON public.ai_execution_logs;
CREATE POLICY "Owners can view their AI execution logs"
  ON public.ai_execution_logs FOR SELECT
  USING (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Owners can insert their AI execution logs" ON public.ai_execution_logs;
CREATE POLICY "Owners can insert their AI execution logs"
  ON public.ai_execution_logs FOR INSERT
  WITH CHECK (public.is_business_owner(business_id));

-- -----------------------------------------------------------------------------
-- Enable Supabase Realtime for notifications (if publication exists)
-- -----------------------------------------------------------------------------
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
    IF NOT EXISTS (
      SELECT 1
      FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime'
        AND schemaname = 'public'
        AND tablename = 'notifications'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.notifications;
    END IF;
  END IF;
END
$$;

