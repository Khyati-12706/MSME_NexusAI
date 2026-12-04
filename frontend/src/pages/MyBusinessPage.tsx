import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Building2, CheckCircle2, Loader2 } from "lucide-react";
import { Link } from "react-router-dom";
import {
  BusinessFormFields,
  toBusinessPayload,
  type BusinessFormState,
} from "../components/BusinessFormFields";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";
import { getApiErrorMessage } from "../services/api";
import { updateBusinessProfile } from "../services/businessService";
import type { BusinessProfile } from "../types";

function businessToFormState(biz: BusinessProfile): BusinessFormState {
  return {
    business_name: biz.business_name,
    owner_name: biz.owner_name,
    email: biz.email,
    phone: biz.phone,
    registration_type: biz.registration_type,
    udyam_number: biz.udyam_number || "",
    industry: biz.industry,
    category: biz.category,
    business_size: biz.business_size,
    location: biz.location,
    state: biz.state,
    district: biz.district,
    products_text: biz.capabilities.products.join(", "),
    services_text: biz.capabilities.services.join(", "),
    production_capacity: biz.capabilities.production_capacity,
    machinery_text: biz.capabilities.machinery.join(", "),
    raw_materials_text: biz.capabilities.raw_materials.join(", "),
    description: biz.description,
  };
}

export function MyBusinessPage() {
  const { business, refreshBusiness, setBusiness } = useAuth();
  const [form, setForm] = useState<BusinessFormState | null>(
    business ? businessToFormState(business) : null
  );
  const [loading, setLoading] = useState(!business);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedMessage, setSavedMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    refreshBusiness()
      .then((latest) => {
        if (active && latest) {
          setForm(businessToFormState(latest));
        }
      })
      .catch((err) => {
        if (active) {
          setError(getApiErrorMessage(err, "Unable to fetch business profile."));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [refreshBusiness]);

  function handleFieldChange(field: keyof BusinessFormState, value: string) {
    setForm((prev) => (prev ? { ...prev, [field]: value } : prev));
  }

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    if (!business || !form) return;

    setSaving(true);
    setError(null);
    setSavedMessage(null);

    try {
      const updated = await updateBusinessProfile(
        business.id,
        toBusinessPayload(form)
      );
      setBusiness(updated);
      setForm(businessToFormState(updated));
      setSavedMessage("Business profile updated successfully.");
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to update business profile."));
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 text-sm text-slate-600">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-blue-900" />
        Loading business profile...
      </div>
    );
  }

  if (!business || !form) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-lg bg-blue-950 text-white">
          <Building2 className="h-6 w-6" />
        </div>
        <h1 className="mt-4 text-lg font-semibold text-slate-900">
          No Business Registered Yet
        </h1>
        <p className="mx-auto mt-1 max-w-md text-sm text-slate-600">
          Create your MSME profile once to share capabilities, location, and
          manufacturing details across all four modules.
        </p>
        <Link
          to="/business/register"
          className="mt-6 inline-flex items-center rounded-lg bg-blue-950 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-900"
        >
          Register Business Profile
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-semibold text-slate-900">
              My Business Profile
            </h1>
            <StatusBadge
              variant="live"
              label={`${business.completion_percentage}% Complete`}
            />
          </div>
          <p className="mt-1 text-xs font-mono text-slate-500">
            Shared business_id: {business.id}
          </p>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {savedMessage && (
        <div className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{savedMessage}</span>
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6">
        <BusinessFormFields form={form} onChange={handleFieldChange} />

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-6 py-2.5 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
          >
            {saving && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>{saving ? "Saving Changes..." : "Save Profile Changes"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}

