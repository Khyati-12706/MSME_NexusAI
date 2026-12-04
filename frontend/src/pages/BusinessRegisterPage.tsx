import { useState, type FormEvent } from "react";
import { AlertCircle, Building2, Loader2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import {
  BusinessFormFields,
  toBusinessPayload,
  type BusinessFormState,
} from "../components/BusinessFormFields";
import { useAuth } from "../hooks/useAuth";
import { getApiErrorMessage } from "../services/api";
import { registerBusiness } from "../services/businessService";

export function BusinessRegisterPage() {
  const { user, setBusiness } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState<BusinessFormState>({
    business_name: "",
    owner_name: user?.full_name || "",
    email: user?.email || "",
    phone: "",
    registration_type: "Private Limited",
    udyam_number: "",
    industry: "",
    category: "Manufacturing",
    business_size: "Small",
    location: "",
    state: "",
    district: "",
    products_text: "",
    services_text: "",
    production_capacity: "",
    machinery_text: "",
    raw_materials_text: "",
    description: "",
  });

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function handleFieldChange(field: keyof BusinessFormState, value: string) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      const created = await registerBusiness(toBusinessPayload(form));
      setBusiness(created);
      navigate("/dashboard");
    } catch (err) {
      setError(
        getApiErrorMessage(err, "Failed to register business profile.")
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-4xl">
        <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-950 text-white">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-semibold text-slate-900">
                Business Profile Registration
              </h1>
              <p className="text-sm text-slate-600">
                Step 2 of 2: Complete your MSME profile shared across all AI modules.
              </p>
            </div>
          </div>

          <Link
            to="/dashboard"
            className="text-sm font-medium text-blue-900 hover:underline"
          >
            Skip to Dashboard for now
          </Link>
        </div>

        {error && (
          <div className="mb-6 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          <BusinessFormFields form={form} onChange={handleFieldChange} />

          <div className="flex items-center justify-end gap-3">
            <Link
              to="/dashboard"
              className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </Link>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-6 py-2.5 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>
                {submitting
                  ? "Saving Business Profile..."
                  : "Complete Business Registration"}
              </span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

