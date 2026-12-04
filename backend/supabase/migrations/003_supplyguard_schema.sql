-- =============================================================================
-- MSME Nexus AI — SupplyGuard Database Schema (Phase 2)
-- Target: Supabase PostgreSQL
-- Depends on: 001_core_schema.sql (public.businesses, public.is_business_owner, public.set_updated_at)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Table: public.inventory_items
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.inventory_items (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  material_name TEXT NOT NULL,
  category TEXT NOT NULL,
  quantity_available NUMERIC(14, 2) NOT NULL CHECK (quantity_available >= 0),
  unit TEXT NOT NULL DEFAULT 'kg',
  minimum_stock NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (minimum_stock >= 0),
  daily_consumption NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (daily_consumption >= 0),
  reorder_level NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (reorder_level >= 0),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_inventory_items_updated_at ON public.inventory_items;
CREATE TRIGGER trg_inventory_items_updated_at
  BEFORE UPDATE ON public.inventory_items
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

CREATE INDEX IF NOT EXISTS idx_inventory_items_business_id
  ON public.inventory_items (business_id);

CREATE INDEX IF NOT EXISTS idx_inventory_items_material_category
  ON public.inventory_items (business_id, category, material_name);

-- -----------------------------------------------------------------------------
-- Table: public.suppliers
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.suppliers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  supplier_name TEXT NOT NULL,
  contact_info TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL,
  materials TEXT[] NOT NULL DEFAULT '{}',
  specifications TEXT NOT NULL DEFAULT '',
  price_per_unit NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (price_per_unit >= 0),
  minimum_order_quantity NUMERIC(14, 2) NOT NULL DEFAULT 1 CHECK (minimum_order_quantity >= 0),
  estimated_delivery_days INTEGER NOT NULL DEFAULT 7 CHECK (estimated_delivery_days >= 0),
  availability_status TEXT NOT NULL DEFAULT 'available',
  is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_suppliers_business_id
  ON public.suppliers (business_id);

CREATE INDEX IF NOT EXISTS idx_suppliers_location
  ON public.suppliers (business_id, location);

-- -----------------------------------------------------------------------------
-- Table: public.supplier_performance
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.supplier_performance (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  supplier_id UUID NOT NULL UNIQUE REFERENCES public.suppliers(id) ON DELETE CASCADE,
  delivery_reliability NUMERIC(5, 2) NOT NULL DEFAULT 0 CHECK (delivery_reliability >= 0 AND delivery_reliability <= 100),
  quality_score NUMERIC(5, 2) NOT NULL DEFAULT 0 CHECK (quality_score >= 0 AND quality_score <= 100),
  price_stability NUMERIC(5, 2) NOT NULL DEFAULT 0 CHECK (price_stability >= 0 AND price_stability <= 100),
  response_score NUMERIC(5, 2) NOT NULL DEFAULT 0 CHECK (response_score >= 0 AND response_score <= 100),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_supplier_performance_updated_at ON public.supplier_performance;
CREATE TRIGGER trg_supplier_performance_updated_at
  BEFORE UPDATE ON public.supplier_performance
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

-- -----------------------------------------------------------------------------
-- Table: public.procurement_alerts
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.procurement_alerts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  business_id UUID NOT NULL REFERENCES public.businesses(id) ON DELETE CASCADE,
  inventory_item_id UUID REFERENCES public.inventory_items(id) ON DELETE CASCADE,
  alert_type TEXT NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('critical', 'high', 'medium', 'low')),
  description TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_procurement_alerts_business_created
  ON public.procurement_alerts (business_id, created_at DESC);

-- -----------------------------------------------------------------------------
-- Row Level Security (RLS)
-- -----------------------------------------------------------------------------
ALTER TABLE public.inventory_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.suppliers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.supplier_performance ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.procurement_alerts ENABLE ROW LEVEL SECURITY;

-- Policies: public.inventory_items
DROP POLICY IF EXISTS "Owners can manage inventory items" ON public.inventory_items;
CREATE POLICY "Owners can manage inventory items"
  ON public.inventory_items FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

-- Policies: public.suppliers
DROP POLICY IF EXISTS "Owners can manage suppliers" ON public.suppliers;
CREATE POLICY "Owners can manage suppliers"
  ON public.suppliers FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

-- Policies: public.supplier_performance
DROP POLICY IF EXISTS "Owners can manage supplier performance" ON public.supplier_performance;
CREATE POLICY "Owners can manage supplier performance"
  ON public.supplier_performance FOR ALL
  USING (
    EXISTS (
      SELECT 1 FROM public.suppliers s
      WHERE s.id = supplier_id
        AND public.is_business_owner(s.business_id)
    )
  )
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM public.suppliers s
      WHERE s.id = supplier_id
        AND public.is_business_owner(s.business_id)
    )
  );

-- Policies: public.procurement_alerts
DROP POLICY IF EXISTS "Owners can manage procurement alerts" ON public.procurement_alerts;
CREATE POLICY "Owners can manage procurement alerts"
  ON public.procurement_alerts FOR ALL
  USING (public.is_business_owner(business_id))
  WITH CHECK (public.is_business_owner(business_id));

-- Enable Supabase Realtime on procurement_alerts
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
    IF NOT EXISTS (
      SELECT 1
      FROM pg_publication_tables
      WHERE pubname = 'supabase_realtime'
        AND schemaname = 'public'
        AND tablename = 'procurement_alerts'
    ) THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.procurement_alerts;
    END IF;
  END IF;
END
$$;
