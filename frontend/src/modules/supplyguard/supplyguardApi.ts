import { apiClient } from "../../services/api";

export interface InventoryItem {
  id: string;
  business_id: string;
  material_name: string;
  category: string;
  quantity_available: number;
  unit: string;
  minimum_stock: number;
  daily_consumption: number;
  reorder_level: number;
  days_remaining: number | null;
  urgency: "critical" | "high" | "medium" | "low";
  is_low_stock: boolean;
}

export interface SupplierItem {
  id: string;
  business_id: string;
  supplier_name: string;
  contact_info: string;
  location: string;
  materials: string[];
  specifications: string;
  price_per_unit: number;
  minimum_order_quantity: number;
  estimated_delivery_days: number;
  availability_status: string;
  is_simulated: boolean;
}

export interface ShortageAlert {
  inventory_item_id: string;
  material_name: string;
  urgency: "critical" | "high" | "medium" | "low";
  reasons: string[];
  quantity_available: number;
  unit: string;
  days_remaining: number | null;
  has_active_supplier: boolean;
}

export interface RecoveryPlan {
  affected_material: string;
  remaining_inventory: string;
  estimated_days_before_stockout: number | null;
  current_supplier_issue: string;
  alternative_suppliers: Array<{
    supplier_id: string;
    supplier_name: string;
    location: string;
    price_per_unit: number;
    estimated_delivery_days: number;
    reliability_score: number;
    is_simulated: boolean;
  }>;
  estimated_procurement_cost: number | null;
  expected_delivery: string;
  recommended_next_action: string;
  ai_summary: string;
  ai_source: string;
  approval_required: boolean;
  technical_equivalence_warning: string;
}

export async function fetchInventory(businessId: string, search?: string) {
  const res = await apiClient.get("/api/supplyguard/inventory", {
    params: { business_id: businessId, search: search || undefined },
  });
  return res.data.result as {
    items: InventoryItem[];
    total: number;
    low_stock_count: number;
  };
}

export async function createInventory(payload: {
  business_id: string;
  material_name: string;
  category: string;
  quantity_available: number;
  unit: string;
  minimum_stock: number;
  daily_consumption: number;
  reorder_level: number;
}) {
  const res = await apiClient.post("/api/supplyguard/inventory", payload);
  return res.data.result.item as InventoryItem;
}

export async function deleteInventory(itemId: string) {
  await apiClient.delete(`/api/supplyguard/inventory/${itemId}`);
}

export async function fetchShortageAlerts(businessId: string) {
  const res = await apiClient.get("/api/supplyguard/alerts", {
    params: { business_id: businessId },
  });
  return res.data.result as {
    alerts: ShortageAlert[];
    total_alerts: number;
    critical_count: number;
  };
}

export async function fetchSuppliers(businessId: string, material?: string) {
  const res = await apiClient.get("/api/supplyguard/suppliers", {
    params: { business_id: businessId, material: material || undefined },
  });
  return res.data.result as { suppliers: SupplierItem[]; total: number };
}

export async function createSupplier(payload: {
  business_id: string;
  supplier_name: string;
  contact_info: string;
  location: string;
  materials: string[];
  specifications: string;
  price_per_unit: number;
  minimum_order_quantity: number;
  estimated_delivery_days: number;
  is_simulated: boolean;
}) {
  const res = await apiClient.post("/api/supplyguard/suppliers", payload);
  return res.data.result.supplier as SupplierItem;
}

export async function generateRecoveryPlan(payload: {
  business_id: string;
  material_name: string;
  supplier_issue: string;
}) {
  const res = await apiClient.post("/api/supplyguard/recommendations", payload);
  return res.data.result as RecoveryPlan;
}
