-- =============================================================================
-- MSME Nexus AI — MSME Connect Database Schema (Phases 4-6)
-- Target: Supabase PostgreSQL
-- Depends on: 001_core_schema.sql (public.businesses, public.is_business_owner, public.set_updated_at)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Table: public.business_visibility
-- Controls what profile fields a business shares with other MSMEs.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.business_visibility (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL UNIQUE REFERENCES public.businesses(id) ON DELETE CASCADE,
  visibility_setting TEXT NOT NULL DEFAULT 'registered_only' CHECK (
    visibility_setting IN ('public', 'registered_only', 'private')
  ),
  visible_fields TEXT[] NOT NULL DEFAULT ARRAY[
    'business_name', 'industry', 'category', 'location', 'state', 'products', 'services', 'production_capacity'
  ],
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_business_visibility_updated_at ON public.business_visibility;
CREATE TRIGGER trg_business_visibility_updated_at
  BEFORE UPDATE ON public.business_visibility
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

-- -----------------------------------------------------------------------------
-- Table: public.collaboration_requests
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.collaboration_requests (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  creator_business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  opportunity_title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  required_capabilities TEXT[] NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'draft' CHECK (
    status IN ('draft', 'invitations_sent', 'in_progress', 'completed', 'cancelled')
  ),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_collab_requests_creator
  ON public.collaboration_requests (creator_business_id, created_at DESC);

-- -----------------------------------------------------------------------------
-- Table: public.collaboration_invitations
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.collaboration_invitations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  collaboration_request_id UUID NOT NULL REFERENCES public.collaboration_requests(id) ON DELETE CASCADE,
  invited_business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  invitation_status TEXT NOT NULL DEFAULT 'pending' CHECK (
    invitation_status IN ('pending', 'accepted', 'rejected', 'withdrawn')
  ),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (collaboration_request_id, invited_business_id)
);

CREATE INDEX IF NOT EXISTS idx_collab_invitations_invited
  ON public.collaboration_invitations (invited_business_id, invitation_status);

-- -----------------------------------------------------------------------------
-- Table: public.collaboration_workspaces
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.collaboration_workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  collaboration_request_id UUID NOT NULL UNIQUE REFERENCES public.collaboration_requests(id) ON DELETE CASCADE,
  workspace_name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'in_progress' CHECK (
    status IN ('draft', 'invitations_sent', 'in_progress', 'completed', 'cancelled')
  ),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -----------------------------------------------------------------------------
-- Table: public.workspace_members
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.workspace_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID NOT NULL REFERENCES public.collaboration_workspaces(id) ON DELETE CASCADE,
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  role TEXT NOT NULL DEFAULT 'partner',
  status TEXT NOT NULL DEFAULT 'active',
  UNIQUE (workspace_id, business_id)
);

-- -----------------------------------------------------------------------------
-- Table: public.workspace_tasks
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.workspace_tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID NOT NULL REFERENCES public.collaboration_workspaces(id) ON DELETE CASCADE,
  assigned_business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  task_title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending' CHECK (
    status IN ('pending', 'in_progress', 'completed')
  ),
  deadline TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_workspace_tasks_workspace
  ON public.workspace_tasks (workspace_id);

-- -----------------------------------------------------------------------------
-- Row Level Security (RLS)
-- -----------------------------------------------------------------------------
ALTER TABLE public.business_visibility ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.collaboration_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.collaboration_invitations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.collaboration_workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_tasks ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Owners can manage own visibility" ON public.business_visibility;
CREATE POLICY "Owners can manage own visibility"
  ON public.business_visibility FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Authenticated users can read non-private visibility" ON public.business_visibility;
CREATE POLICY "Authenticated users can read non-private visibility"
  ON public.business_visibility FOR SELECT
  TO authenticated
  USING (visibility_setting IN ('public', 'registered_only'));

DROP POLICY IF EXISTS "Creators can manage collaboration requests" ON public.collaboration_requests;
CREATE POLICY "Creators can manage collaboration requests"
  ON public.collaboration_requests FOR ALL
  USING (public.is_business_owner(creator_business_id))
  WITH CHECK (public.is_business_owner(creator_business_id));

CREATE OR REPLACE FUNCTION public.is_invited_to_collaboration(req_id UUID)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.collaboration_invitations ci
    WHERE ci.collaboration_request_id = req_id
      AND public.is_business_owner(ci.invited_business_id)
  );
$$;

CREATE OR REPLACE FUNCTION public.is_collaboration_creator(req_id UUID)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.collaboration_requests cr
    WHERE cr.id = req_id
      AND public.is_business_owner(cr.creator_business_id)
  );
$$;

DROP POLICY IF EXISTS "Invited businesses can view collaboration requests" ON public.collaboration_requests;
CREATE POLICY "Invited businesses can view collaboration requests"
  ON public.collaboration_requests FOR SELECT
  USING (public.is_invited_to_collaboration(id));

DROP POLICY IF EXISTS "Participants can view invitations" ON public.collaboration_invitations;
CREATE POLICY "Participants can view invitations"
  ON public.collaboration_invitations FOR SELECT
  USING (
    public.is_business_owner(invited_business_id)
    OR public.is_collaboration_creator(collaboration_request_id)
  );

DROP POLICY IF EXISTS "Creators can send or withdraw invitations" ON public.collaboration_invitations;
CREATE POLICY "Creators can send or withdraw invitations"
  ON public.collaboration_invitations FOR ALL
  USING (public.is_collaboration_creator(collaboration_request_id))
  WITH CHECK (public.is_collaboration_creator(collaboration_request_id));

DROP POLICY IF EXISTS "Invited businesses can respond to invitations" ON public.collaboration_invitations;
CREATE POLICY "Invited businesses can respond to invitations"
  ON public.collaboration_invitations FOR UPDATE
  USING (public.is_business_owner(invited_business_id))
  WITH CHECK (public.is_business_owner(invited_business_id));

CREATE OR REPLACE FUNCTION public.is_workspace_member_by_owner(p_workspace_id UUID)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.workspace_members wm
    WHERE wm.workspace_id = p_workspace_id
      AND public.is_business_owner(wm.business_id)
  );
$$;

REVOKE ALL ON FUNCTION public.is_workspace_member_by_owner(UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_workspace_member_by_owner(UUID) TO authenticated;

DROP POLICY IF EXISTS "Workspace members can access workspace" ON public.collaboration_workspaces;
CREATE POLICY "Workspace members can access workspace"
  ON public.collaboration_workspaces FOR ALL
  USING (public.is_workspace_member_by_owner(id));

DROP POLICY IF EXISTS "Workspace members can view membership" ON public.workspace_members;
CREATE POLICY "Workspace members can view membership"
  ON public.workspace_members FOR SELECT
  TO authenticated
  USING (
    public.is_business_owner(business_id)
    OR public.is_workspace_member_by_owner(workspace_id)
  );

DROP POLICY IF EXISTS "Workspace owners can manage membership" ON public.workspace_members;
CREATE POLICY "Workspace owners can manage membership"
  ON public.workspace_members FOR ALL
  TO authenticated
  USING (public.is_workspace_member_by_owner(workspace_id))
  WITH CHECK (public.is_business_owner(business_id));

DROP POLICY IF EXISTS "Workspace members can manage tasks" ON public.workspace_tasks;
CREATE POLICY "Workspace members can manage tasks"
  ON public.workspace_tasks FOR ALL
  USING (public.is_workspace_member_by_owner(workspace_id))
  WITH CHECK (public.is_workspace_member_by_owner(workspace_id));

-- Enable Supabase Realtime on collaboration_invitations and workspace_tasks
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
    IF NOT EXISTS (
      SELECT 1 FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'collaboration_invitations'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.collaboration_invitations;
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'workspace_tasks'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.workspace_tasks;
    END IF;
  END IF;
END
$$;
