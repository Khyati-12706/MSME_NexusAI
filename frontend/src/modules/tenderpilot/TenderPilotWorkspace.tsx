import { useCallback, useEffect, useState, type FormEvent } from "react";
import { FileSearch, Loader2, Upload } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { apiClient, getApiErrorMessage } from "../../services/api";

interface CuratedTender {
  id: string;
  tender_reference: string;
  title: string;
  organisation: string;
  industry: string;
  location: string;
  estimated_value?: string;
  submission_deadline: string;
  source_url: string;
  is_simulated?: boolean;
}

interface EligibilityResult {
  match_score: number;
  eligibility_status: string;
  gap_report: Array<{
    requirement: string;
    tender_condition: string;
    business_profile: string;
    status: string;
    recommended_action: string;
  }>;
}

type TabKey = "discover" | "upload" | "eligibility";

export function TenderPilotWorkspace() {
  const { business } = useAuth();
  const [tab, setTab] = useState<TabKey>("discover");
  const [tenders, setTenders] = useState<CuratedTender[]>([]);
  const [search, setSearch] = useState("");
  const [eligibility, setEligibility] = useState<EligibilityResult | null>(null);
  const [selectedTitle, setSelectedTitle] = useState("");
  const [uploadResult, setUploadResult] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTenders = useCallback(async () => {
    if (!business) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await apiClient.get("/api/tenders", {
        params: { business_id: business.id, search: search || undefined },
      });
      setTenders(res.data.result.tenders as CuratedTender[]);
      setError(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load tenders."));
    } finally {
      setLoading(false);
    }
  }, [business, search]);

  useEffect(() => {
    void loadTenders();
  }, [loadTenders]);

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

  async function handleCheckEligibility(tender: CuratedTender) {
    if (!business) return;
    setError(null);
    try {
      const res = await apiClient.get(`/api/tenders/${tender.id}/eligibility`, {
        params: { business_id: business.id },
      });
      setEligibility(res.data.result as EligibilityResult);
      setSelectedTitle(tender.title);
      setTab("eligibility");
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to evaluate tender eligibility."));
    }
  }

  async function handlePdfUpload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!business) return;
    const input = e.currentTarget.elements.namedItem("pdf") as HTMLInputElement;
    const file = input?.files?.[0];
    if (!file) return;

    const formData = new FormData();
    formData.append("business_id", business.id);
    formData.append("file", file);

    setError(null);
    try {
      const res = await apiClient.post("/api/tenders/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setUploadResult(
        `Extracted ${res.data.result.file_name} (${res.data.result.file_size_bytes} bytes).`
      );
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to upload tender PDF."));
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">TenderPilot</h1>
          <p className="text-sm text-slate-600">
            Government tender discovery, PDF extraction, deterministic eligibility & gap reports.
          </p>
        </div>
        <StatusBadge variant="live" label="Connected to Backend" />
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ["discover", "Discover Tenders"],
            ["upload", "Upload Tender PDF"],
            ["eligibility", "Eligibility & Gap Report"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`rounded-lg px-3.5 py-2 text-sm font-medium ${
              tab === key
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

      {tab === "discover" && (
        <div className="space-y-4">
          <div className="flex gap-2">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tenders by title, reference, or organisation..."
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            />
          </div>

          {loading ? (
            <div className="flex items-center justify-center py-12 text-sm text-slate-600">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-blue-900" />
              Loading tenders...
            </div>
          ) : (
            <div className="space-y-3">
              {tenders.map((t) => (
                <div
                  key={t.id}
                  className="rounded-xl border border-slate-200 bg-white p-5"
                >
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="font-semibold text-slate-900">{t.title}</h2>
                        {t.is_simulated && (
                          <StatusBadge variant="demo" label="Verified Demo" />
                        )}
                      </div>
                      <p className="mt-1 text-xs text-slate-500">
                        {t.tender_reference} • {t.organisation} • {t.location} • Deadline:{" "}
                        {t.submission_deadline}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleCheckEligibility(t)}
                      className="shrink-0 rounded-lg bg-blue-950 px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-900"
                    >
                      Check Eligibility
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "upload" && (
        <form
          onSubmit={handlePdfUpload}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-6"
        >
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Upload className="h-4 w-4 text-blue-900" />
            Upload Tender PDF (Max 10 MB)
          </h2>
          <input
            name="pdf"
            type="file"
            accept=".pdf,application/pdf"
            required
            className="block w-full text-sm text-slate-600"
          />
          <button
            type="submit"
            className="rounded-lg bg-blue-950 px-5 py-2 text-sm font-medium text-white hover:bg-blue-900"
          >
            Upload & Extract
          </button>
          {uploadResult && (
            <p className="text-sm font-medium text-emerald-700">{uploadResult}</p>
          )}
        </form>
      )}

      {tab === "eligibility" && (
        <div className="rounded-xl border border-slate-200 bg-white p-6">
          {!eligibility ? (
            <p className="text-sm text-slate-600">
              Select a tender from Discover Tenders and click "Check Eligibility".
            </p>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-semibold text-slate-900">
                  {selectedTitle}
                </h2>
                <div className="flex gap-2">
                  <StatusBadge
                    variant="live"
                    label={`Score: ${eligibility.match_score}/100`}
                  />
                  <StatusBadge
                    variant="demo"
                    label={eligibility.eligibility_status}
                  />
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2 pr-4">Requirement</th>
                      <th className="py-2 pr-4">Tender Condition</th>
                      <th className="py-2 pr-4">Business Profile</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2">Recommended Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {eligibility.gap_report.map((row) => (
                      <tr key={row.requirement}>
                        <td className="py-2.5 pr-4 font-medium">{row.requirement}</td>
                        <td className="py-2.5 pr-4">{row.tender_condition}</td>
                        <td className="py-2.5 pr-4">{row.business_profile}</td>
                        <td className="py-2.5 pr-4">{row.status}</td>
                        <td className="py-2.5 text-slate-600">
                          {row.recommended_action}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
