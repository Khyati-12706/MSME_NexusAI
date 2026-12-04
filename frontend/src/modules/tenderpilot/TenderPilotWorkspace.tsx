import { useState, type FormEvent } from "react";
import { FileSearch, Loader2 } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { apiClient, getApiErrorMessage } from "../../services/api";

interface TenderResult {
  tender_summary: {
    tender_id: string;
    title: string;
    issuing_authority: string;
    submission_deadline: string;
  };
  eligibility_assessment: {
    eligible: boolean;
    confidence: string;
    matched_criteria: string[];
    gaps: string[];
  };
  required_documents: string[];
  ai_source: string;
}

export function TenderPilotWorkspace() {
  const { business } = useAuth();
  const [query, setQuery] = useState("");
  const [tenderRef, setTenderRef] = useState("");
  const [tenderText, setTenderText] = useState("");
  const [result, setResult] = useState<TenderResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!business) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
        <FileSearch className="mx-auto h-8 w-8 text-blue-900" />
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

  async function handleAnalyze(e: FormEvent) {
    e.preventDefault();
    if (!business || !query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.post("/api/tenders/analyze", {
        business_id: business.id,
        action: "analyze",
        query: query.trim(),
        tender_reference: tenderRef.trim() || null,
        tender_text: tenderText.trim() || null,
      });
      setResult(res.data.result as TenderResult);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to analyze tender."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">TenderPilot</h1>
          <p className="text-sm text-slate-600">
            Government tender extraction, eligibility assessment, and bid checklists (Gemini).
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
        onSubmit={handleAnalyze}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-6"
      >
        <div className="grid gap-3 sm:grid-cols-3">
          <input
            required
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g., Evaluate eligibility for CNC flange supply tender"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
          />
          <input
            value={tenderRef}
            onChange={(e) => setTenderRef(e.target.value)}
            placeholder="Tender Ref (optional, e.g., GEM/2026/B/123)"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <textarea
          rows={3}
          value={tenderText}
          onChange={(e) => setTenderText(e.target.value)}
          placeholder="Paste tender eligibility text or requirements (optional)..."
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-5 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>{loading ? "Analyzing..." : "Analyze Tender"}</span>
          </button>
        </div>
      </form>

      {result && (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">
              {result.tender_summary.title}
            </h2>
            <StatusBadge
              variant={result.eligibility_assessment.eligible ? "live" : "demo"}
              label={
                result.eligibility_assessment.eligible
                  ? "Likely Eligible"
                  : "Review Gaps"
              }
            />
          </div>
          <p className="text-xs text-slate-500">
            Ref: {result.tender_summary.tender_id} • Authority:{" "}
            {result.tender_summary.issuing_authority} • Source: {result.ai_source}
          </p>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <h3 className="text-xs font-semibold uppercase text-slate-500">
                Matched Criteria
              </h3>
              <ul className="mt-2 list-disc pl-5 text-sm text-slate-700">
                {result.eligibility_assessment.matched_criteria.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase text-slate-500">
                Required Documents
              </h3>
              <ul className="mt-2 list-disc pl-5 text-sm text-slate-700">
                {result.required_documents.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
