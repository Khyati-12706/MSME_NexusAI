import { useState, type FormEvent } from "react";
import { Landmark, Loader2 } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { apiClient, getApiErrorMessage } from "../../services/api";

interface MatchedScheme {
  scheme_name: string;
  authority: string;
  eligibility_status: string;
  benefits_summary: string;
  application_deadline: string;
  document_checklist: string[];
}

export function SchemeSenseWorkspace() {
  const { business } = useAuth();
  const [query, setQuery] = useState("");
  const [schemes, setSchemes] = useState<MatchedScheme[]>([]);
  const [aiSource, setAiSource] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  async function handleMatch(e: FormEvent) {
    e.preventDefault();
    if (!business || !query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.post("/api/schemes/match", {
        business_id: business.id,
        query: query.trim(),
      });
      setSchemes(res.data.result.matched_schemes as MatchedScheme[]);
      setAiSource(String(res.data.result.ai_source || ""));
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to match government schemes."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">SchemeSense</h1>
          <p className="text-sm text-slate-600">
            Government scheme discovery, eligibility assessment, and document checklists (Gemini).
          </p>
        </div>
        <StatusBadge variant="live" label="Connected to Backend" />
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      <form
        onSubmit={handleMatch}
        className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-6 sm:flex-row"
      >
        <input
          required
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g., Which central and state schemes support machinery upgrades?"
          className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-950 px-5 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{loading ? "Matching..." : "Find Schemes"}</span>
        </button>
      </form>

      {schemes.length > 0 && (
        <div className="space-y-4">
          <p className="text-xs text-slate-500">
            Matched {schemes.length} scheme(s) • Source: {aiSource}
          </p>
          {schemes.map((s) => (
            <div
              key={s.scheme_name}
              className="rounded-xl border border-slate-200 bg-white p-6"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  {s.scheme_name}
                </h2>
                <StatusBadge variant="live" label={s.eligibility_status} />
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {s.authority} • Deadline: {s.application_deadline}
              </p>
              <p className="mt-2 text-sm text-slate-700">{s.benefits_summary}</p>
              <div className="mt-3">
                <h3 className="text-xs font-semibold uppercase text-slate-500">
                  Document Checklist
                </h3>
                <ul className="mt-1 list-disc pl-5 text-xs text-slate-700">
                  {s.document_checklist.map((doc) => (
                    <li key={doc}>{doc}</li>
                  ))}
                </ul>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
