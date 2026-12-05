import { useCallback, useEffect, useState } from "react";
import { Landmark, Loader2 } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { apiClient, getApiErrorMessage } from "../../services/api";

interface CuratedScheme {
  id: string;
  scheme_name: string;
  department: string;
  category: string;
  description: string;
  benefits: string;
  official_source_url: string;
  status: string;
}

interface SchemeEligibility {
  match_score: number;
  eligibility_status: string;
  missing_documents: Array<{
    required_document: string;
    uploaded_status: string;
    verification_status: string;
    next_action: string;
  }>;
  disclaimer: string;
}

export function SchemeSenseWorkspace() {
  const { business } = useAuth();
  const [schemes, setSchemes] = useState<CuratedScheme[]>([]);
  const [search, setSearch] = useState("");
  const [eligibility, setEligibility] = useState<SchemeEligibility | null>(null);
  const [selectedName, setSelectedName] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSchemes = useCallback(async () => {
    if (!business) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await apiClient.get("/api/schemes", {
        params: { business_id: business.id, search: search || undefined },
      });
      setSchemes(res.data.result.schemes as CuratedScheme[]);
      setError(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load schemes."));
    } finally {
      setLoading(false);
    }
  }, [business, search]);

  useEffect(() => {
    void loadSchemes();
  }, [loadSchemes]);

  if (!business) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
        <Landmark className="mx-auto h-8 w-8 text-blue-900" />
        <h2 className="mt-3 text-base font-semibold text-slate-900">
          Business Profile Required
        </h2>
        <Link
          to="/business/register"
          className="mt-4 inline-flex rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white"
        >
          Register Business
        </Link>
      </div>
    );
  }

  async function handleCheckEligibility(scheme: CuratedScheme) {
    if (!business) return;
    setError(null);
    try {
      const res = await apiClient.get(`/api/schemes/${scheme.id}/eligibility`, {
        params: { business_id: business.id },
      });
      setEligibility(res.data.result as SchemeEligibility);
      setSelectedName(scheme.scheme_name);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to check scheme eligibility."));
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">SchemeSense</h1>
          <p className="text-sm text-slate-600">
            Verified government scheme discovery, eligibility scoring, and missing document checks.
          </p>
        </div>
        <StatusBadge variant="live" label="Connected to Backend" />
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      <input
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search schemes by name, category, or benefit..."
        className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
      />

      {loading ? (
        <div className="flex items-center justify-center py-12 text-sm text-slate-600">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-blue-900" />
          Loading schemes...
        </div>
      ) : (
        <div className="space-y-4">
          {schemes.map((s) => (
            <div
              key={s.id}
              className="rounded-xl border border-slate-200 bg-white p-5"
            >
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="font-semibold text-slate-900">{s.scheme_name}</h2>
                    <StatusBadge variant="live" label={s.status} />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    {s.department} • {s.category}
                  </p>
                  <p className="mt-2 text-sm text-slate-700">{s.benefits}</p>
                </div>
                <button
                  type="button"
                  onClick={() => handleCheckEligibility(s)}
                  className="shrink-0 rounded-lg bg-blue-950 px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-900"
                >
                  Check Eligibility
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {eligibility && (
        <div className="space-y-3 rounded-xl border border-blue-200 bg-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-slate-900">
              {selectedName}
            </h3>
            <div className="flex gap-2">
              <StatusBadge
                variant="live"
                label={`Score: ${eligibility.match_score}/100`}
              />
              <StatusBadge variant="demo" label={eligibility.eligibility_status} />
            </div>
          </div>
          <ul className="space-y-1.5 text-sm text-slate-700">
            {eligibility.missing_documents.map((doc) => (
              <li key={doc.required_document}>
                <strong>{doc.required_document}:</strong> {doc.next_action}
              </li>
            ))}
          </ul>
          <p className="text-xs text-slate-500">{eligibility.disclaimer}</p>
        </div>
      )}
    </div>
  );
}
