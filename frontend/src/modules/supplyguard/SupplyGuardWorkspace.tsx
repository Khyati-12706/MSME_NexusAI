import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  Loader2,
  Package,
  Plus,
  ShieldAlert,
  Trash2,
  Truck,
} from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { getApiErrorMessage } from "../../services/api";
import {
  createInventory,
  createSupplier,
  deleteInventory,
  fetchInventory,
  fetchShortageAlerts,
  fetchSuppliers,
  generateRecoveryPlan,
  type InventoryItem,
  type RecoveryPlan,
  type ShortageAlert,
  type SupplierItem,
} from "./supplyguardApi";

type TabKey = "overview" | "inventory" | "suppliers" | "recovery";

export function SupplyGuardWorkspace() {
  const { business } = useAuth();
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [alerts, setAlerts] = useState<ShortageAlert[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierItem[]>([]);
  const [plan, setPlan] = useState<RecoveryPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Inventory form
  const [matName, setMatName] = useState("");
  const [matCategory, setMatCategory] = useState("Raw Material");
  const [qty, setQty] = useState("100");
  const [unit, setUnit] = useState("kg");
  const [minStock, setMinStock] = useState("150");
  const [dailyUse, setDailyUse] = useState("25");

  // Supplier form
  const [supName, setSupName] = useState("");
  const [supLocation, setSupLocation] = useState("");
  const [supMaterials, setSupMaterials] = useState("");
  const [supPrice, setSupPrice] = useState("220");
  const [supDays, setSupDays] = useState("4");

  // Recovery form
  const [recMaterial, setRecMaterial] = useState("");
  const [recIssue, setRecIssue] = useState("Supplier delivery delayed by 7 days");
  const [generatingPlan, setGeneratingPlan] = useState(false);

  const loadData = useCallback(async () => {
    if (!business) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [invRes, alertRes, supRes] = await Promise.all([
        fetchInventory(business.id),
        fetchShortageAlerts(business.id),
        fetchSuppliers(business.id),
      ]);
      setItems(invRes.items);
      setAlerts(alertRes.alerts);
      setSuppliers(supRes.suppliers);
      setError(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load SupplyGuard data."));
    } finally {
      setLoading(false);
    }
  }, [business]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (!business) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
        <ShieldAlert className="mx-auto h-8 w-8 text-blue-900" />
        <h2 className="mt-3 text-base font-semibold text-slate-900">
          Business Profile Required
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Register your MSME profile to manage inventory and suppliers in SupplyGuard.
        </p>
        <Link
          to="/business/register"
          className="mt-4 inline-flex rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white"
        >
          Register Business
        </Link>
      </div>
    );
  }

  async function handleAddInventory(e: FormEvent) {
    e.preventDefault();
    if (!business) return;
    try {
      await createInventory({
        business_id: business.id,
        material_name: matName,
        category: matCategory,
        quantity_available: Number(qty),
        unit,
        minimum_stock: Number(minStock),
        daily_consumption: Number(dailyUse),
        reorder_level: Number(minStock),
      });
      setMatName("");
      await loadData();
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to add inventory item."));
    }
  }

  async function handleDeleteInventory(id: string) {
    try {
      await deleteInventory(id);
      await loadData();
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to delete inventory item."));
    }
  }

  async function handleAddSupplier(e: FormEvent) {
    e.preventDefault();
    if (!business) return;
    try {
      await createSupplier({
        business_id: business.id,
        supplier_name: supName,
        contact_info: "",
        location: supLocation,
        materials: supMaterials.split(",").map((s) => s.trim()).filter(Boolean),
        specifications: "",
        price_per_unit: Number(supPrice),
        minimum_order_quantity: 50,
        estimated_delivery_days: Number(supDays),
        is_simulated: true,
      });
      setSupName("");
      setSupLocation("");
      setSupMaterials("");
      await loadData();
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to add supplier."));
    }
  }

  async function handleGeneratePlan(e: FormEvent) {
    e.preventDefault();
    if (!business || !recMaterial.trim()) return;
    setGeneratingPlan(true);
    try {
      const result = await generateRecoveryPlan({
        business_id: business.id,
        material_name: recMaterial.trim(),
        supplier_issue: recIssue.trim(),
      });
      setPlan(result);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to generate recovery plan."));
    } finally {
      setGeneratingPlan(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">SupplyGuard</h1>
          <p className="text-sm text-slate-600">
            Inventory monitoring, shortage detection, supplier risk, and procurement recovery.
          </p>
        </div>
        <StatusBadge variant="live" label="Connected to Backend" />
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ["overview", "Supply Overview"],
            ["inventory", "Inventory Management"],
            ["suppliers", "Supplier Directory"],
            ["recovery", "Recovery Recommendations"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setActiveTab(key)}
            className={`rounded-lg px-3.5 py-2 text-sm font-medium ${
              activeTab === key
                ? "bg-blue-950 text-white"
                : "bg-white text-slate-700 hover:bg-slate-100"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-16 text-sm text-slate-600">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-blue-900" />
          Loading SupplyGuard...
        </div>
      ) : (
        <>
          {activeTab === "overview" && (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-4">
                <div className="rounded-xl border border-slate-200 bg-white p-4">
                  <p className="text-xs text-slate-500">Total Inventory Items</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900">{items.length}</p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4">
                  <p className="text-xs text-slate-500">Low-Stock Materials</p>
                  <p className="mt-1 text-2xl font-bold text-amber-700">
                    {items.filter((i) => i.is_low_stock).length}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4">
                  <p className="text-xs text-slate-500">Critical Shortage Alerts</p>
                  <p className="mt-1 text-2xl font-bold text-rose-700">
                    {alerts.filter((a) => a.urgency === "critical").length}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4">
                  <p className="text-xs text-slate-500">Active Suppliers</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900">{suppliers.length}</p>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-6">
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <AlertTriangle className="h-4 w-4 text-amber-600" />
                  Rule-Based Shortage Alerts
                </h2>
                {alerts.length === 0 ? (
                  <p className="mt-3 text-sm text-slate-500">
                    No shortage alerts detected. Add inventory items to monitor stock levels.
                  </p>
                ) : (
                  <ul className="mt-4 space-y-3">
                    {alerts.map((alert) => (
                      <li
                        key={alert.inventory_item_id}
                        className="rounded-lg border border-slate-200 bg-slate-50 p-4"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-slate-900">
                            {alert.material_name}
                          </span>
                          <StatusBadge
                            variant={alert.urgency === "critical" ? "error" : "demo"}
                            label={`Urgency: ${alert.urgency}`}
                          />
                        </div>
                        <p className="mt-1 text-xs text-slate-600">
                          Remaining: {alert.quantity_available} {alert.unit} • Est. Days:{" "}
                          {alert.days_remaining ?? "N/A"}
                        </p>
                        <ul className="mt-2 list-disc pl-5 text-xs text-slate-700">
                          {alert.reasons.map((r) => (
                            <li key={r}>{r}</li>
                          ))}
                        </ul>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}

          {activeTab === "inventory" && (
            <div className="space-y-6">
              <form
                onSubmit={handleAddInventory}
                className="rounded-xl border border-slate-200 bg-white p-5"
              >
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Package className="h-4 w-4 text-blue-900" />
                  Add Inventory Material
                </h2>
                <div className="mt-3 grid gap-3 sm:grid-cols-6">
                  <input
                    required
                    value={matName}
                    onChange={(e) => setMatName(e.target.value)}
                    placeholder="Material (e.g., Cotton Yarn)"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
                  />
                  <input
                    required
                    value={matCategory}
                    onChange={(e) => setMatCategory(e.target.value)}
                    placeholder="Category"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    required
                    type="number"
                    min="0"
                    value={qty}
                    onChange={(e) => setQty(e.target.value)}
                    placeholder="Qty"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    required
                    type="number"
                    min="0"
                    value={dailyUse}
                    onChange={(e) => setDailyUse(e.target.value)}
                    placeholder="Daily Use"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    required
                    type="number"
                    min="0"
                    value={minStock}
                    onChange={(e) => setMinStock(e.target.value)}
                    placeholder="Min Stock"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div className="mt-3 flex items-center justify-between">
                  <input
                    value={unit}
                    onChange={(e) => setUnit(e.target.value)}
                    placeholder="Unit (kg)"
                    className="w-28 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1.5 rounded-lg bg-blue-950 px-4 py-2 text-xs font-medium text-white hover:bg-blue-900"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add Material
                  </button>
                </div>
              </form>

              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Material</th>
                      <th className="px-4 py-3">Available</th>
                      <th className="px-4 py-3">Daily Use</th>
                      <th className="px-4 py-3">Days Remaining</th>
                      <th className="px-4 py-3">Urgency</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((item) => (
                      <tr key={item.id}>
                        <td className="px-4 py-3 font-medium text-slate-900">
                          {item.material_name}
                          <span className="block text-xs font-normal text-slate-500">
                            {item.category}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          {item.quantity_available} {item.unit}
                        </td>
                        <td className="px-4 py-3">
                          {item.daily_consumption} {item.unit}/day
                        </td>
                        <td className="px-4 py-3 font-semibold">
                          {item.days_remaining !== null ? `${item.days_remaining} days` : "N/A"}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge
                            variant={
                              item.urgency === "critical"
                                ? "error"
                                : item.urgency === "high"
                                ? "demo"
                                : "live"
                            }
                            label={item.urgency}
                          />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => handleDeleteInventory(item.id)}
                            className="text-rose-600 hover:text-rose-800"
                            title="Delete item"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === "suppliers" && (
            <div className="space-y-6">
              <form
                onSubmit={handleAddSupplier}
                className="rounded-xl border border-slate-200 bg-white p-5"
              >
                <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Truck className="h-4 w-4 text-blue-900" />
                  Add Supplier (Simulated / Demo Directory)
                </h2>
                <div className="mt-3 grid gap-3 sm:grid-cols-5">
                  <input
                    required
                    value={supName}
                    onChange={(e) => setSupName(e.target.value)}
                    placeholder="Supplier Name"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    required
                    value={supLocation}
                    onChange={(e) => setSupLocation(e.target.value)}
                    placeholder="Location (e.g., Tiruppur)"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    required
                    value={supMaterials}
                    onChange={(e) => setSupMaterials(e.target.value)}
                    placeholder="Materials (comma separated)"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    required
                    type="number"
                    value={supPrice}
                    onChange={(e) => setSupPrice(e.target.value)}
                    placeholder="Price/unit"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    required
                    type="number"
                    value={supDays}
                    onChange={(e) => setSupDays(e.target.value)}
                    placeholder="Delivery Days"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div className="mt-3 flex justify-end">
                  <button
                    type="submit"
                    className="rounded-lg bg-blue-950 px-4 py-2 text-xs font-medium text-white hover:bg-blue-900"
                  >
                    Add Supplier
                  </button>
                </div>
              </form>

              <div className="grid gap-4 sm:grid-cols-2">
                {suppliers.map((sup) => (
                  <div
                    key={sup.id}
                    className="rounded-xl border border-slate-200 bg-white p-5"
                  >
                    <div className="flex items-center justify-between">
                      <h3 className="font-semibold text-slate-900">{sup.supplier_name}</h3>
                      {sup.is_simulated && (
                        <StatusBadge variant="demo" label="Simulated Demo Data" />
                      )}
                    </div>
                    <p className="mt-1 text-xs text-slate-500">{sup.location}</p>
                    <p className="mt-2 text-xs text-slate-700">
                      Materials: {sup.materials.join(", ") || "—"}
                    </p>
                    <p className="mt-1 text-xs text-slate-600">
                      ₹{sup.price_per_unit}/unit • Est. Delivery: {sup.estimated_delivery_days} days
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "recovery" && (
            <div className="space-y-6">
              <form
                onSubmit={handleGeneratePlan}
                className="rounded-xl border border-slate-200 bg-white p-6"
              >
                <h2 className="text-base font-semibold text-slate-900">
                  Generate Procurement Recovery Plan
                </h2>
                <div className="mt-4 grid gap-3 sm:grid-cols-3">
                  <input
                    required
                    value={recMaterial}
                    onChange={(e) => setRecMaterial(e.target.value)}
                    placeholder="Affected material (e.g., Cotton Yarn)"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    required
                    value={recIssue}
                    onChange={(e) => setRecIssue(e.target.value)}
                    placeholder="Describe supplier delay or shortage"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
                  />
                </div>
                <div className="mt-3 flex justify-end">
                  <button
                    type="submit"
                    disabled={generatingPlan}
                    className="rounded-lg bg-blue-950 px-5 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
                  >
                    {generatingPlan ? "Analyzing..." : "Generate Recovery Plan"}
                  </button>
                </div>
              </form>

              {plan && (
                <div className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-semibold text-slate-900">
                      Recovery Plan: {plan.affected_material}
                    </h3>
                    <StatusBadge
                      variant="live"
                      label={`AI Source: ${plan.ai_source}`}
                    />
                  </div>
                  <p className="text-sm text-slate-700">{plan.ai_summary}</p>
                  <p className="text-sm font-medium text-blue-950">
                    Recommended Action: {plan.recommended_next_action}
                  </p>
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    {plan.technical_equivalence_warning}
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
