import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Building2,
  CalendarDays,
  CheckCircle2,
  ExternalLink,
  FileSearch,
  Filter,
  Loader2,
  MapPin,
  RefreshCw,
  Search,
  UploadCloud,
} from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { apiClient, getApiErrorMessage } from "../../services/api";
import {
  fetchTenders,
  extractTenderDocument,
  extractTenderText,
  importDemoTenders,
  uploadTenderPdf,
  type TenderFilters,
  type TenderExtractionResponse,
  type TenderRecord,
} from "./tenderpilotApi";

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
  const [tenders, setTenders] = useState<TenderRecord[]>([]);
  const [tenderTotal, setTenderTotal] = useState(0);
  const [discoveryLoading, setDiscoveryLoading] = useState(true);
  const [importing, setImporting] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [uploadedDocumentId, setUploadedDocumentId] = useState<string | null>(null);
  const [extractionResult, setExtractionResult] = useState<TenderExtractionResponse | null>(null);
  const [filters, setFilters] = useState<TenderFilters>({});
  const [searchInput, setSearchInput] = useState("");
  const [industryInput, setIndustryInput] = useState("");
  const [stateInput, setStateInput] = useState("");
  const [selectedTenderId, setSelectedTenderId] = useState("");
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [documentMessage, setDocumentMessage] = useState<string | null>(null);
  const [extractionText, setExtractionText] = useState("");

  const loadTenders = useCallback(async (activeFilters: TenderFilters = {}) => {
    if (!business) return;
    setDiscoveryLoading(true);
    try {
      const result = await fetchTenders(business.id, activeFilters);
      setTenders(result.tenders);
      setTenderTotal(result.total);
      setError(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not load tenders."));
    } finally {
      setDiscoveryLoading(false);
    }
  }, [business]);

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

  async function handleImportDemo() {
    if (!business) return;
    setImporting(true);
    setError(null);
    try {
      const result = await importDemoTenders(business.id);
      await loadTenders(filters);
      setDocumentMessage(
        `Imported ${result.imported} illustrative record(s); ${result.skipped_existing} already existed. This is demo data, not live tenders.`,
      );
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not import demo tenders."));
    } finally {
      setImporting(false);
    }
  }

  async function handleApplyFilters(e: FormEvent) {
    e.preventDefault();
    const nextFilters = {
      search: searchInput.trim() || undefined,
      industry: industryInput.trim() || undefined,
      state: stateInput.trim() || undefined,
    };
    setFilters(nextFilters);
    await loadTenders(nextFilters);
  }

  async function handleUpload(e: FormEvent) {
    e.preventDefault();
    if (!business || !pdfFile) return;
    setUploading(true);
    setError(null);
    setDocumentMessage(null);
    try {
      const uploaded = await uploadTenderPdf(business.id, pdfFile, selectedTenderId || undefined);
      setUploadedDocumentId(uploaded.document_id);
      setExtractionResult(null);
      setDocumentMessage(
        `${uploaded.file_name} uploaded to private storage. Start extraction when ready.`,
      );
      setPdfFile(null);
      (e.currentTarget as HTMLFormElement).reset();
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not upload the PDF."));
    } finally {
      setUploading(false);
    }
  }

  async function handleExtract() {
    if (!business || !uploadedDocumentId) return;
    setExtracting(true);
    setError(null);
    try {
      const result = await extractTenderDocument(business.id, uploadedDocumentId);
      setExtractionResult(result);
      setDocumentMessage("Extraction completed. Verify each cited condition in the original tender PDF.");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not extract tender conditions."));
    } finally {
      setExtracting(false);
    }
  }

  async function handleExtractText(event: FormEvent) {
    event.preventDefault();
    if (!business || extractionText.trim().length < 50) return;
    setExtracting(true);
    setError(null);
    setDocumentMessage(null);
    try {
      const result = await extractTenderText(business.id, extractionText.trim());
      setExtractionResult(result);
      setDocumentMessage("Tender text analyzed. Verify every extracted condition against its official source.");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not extract tender conditions from this text."));
    } finally {
      setExtracting(false);
    }
  }

  async function handleRefresh() {
    await loadTenders(filters);
  }

  function formatValue(value: number | null) {
    if (value === null || value === undefined) return "Not published";
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(value);
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">TenderPilot</h1>
          <p className="text-sm text-slate-600">
            Search, import sample records, and securely upload tender PDFs for later analysis.
          </p>
        </div>
        <StatusBadge variant="live" label="Connected to Backend" />
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Discover Tenders</h2>
            <p className="mt-1 text-sm text-slate-600">
              Browse saved opportunities or load clearly marked synthetic records to explore the interface.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={handleRefresh}
              disabled={discoveryLoading}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              <RefreshCw className={`h-4 w-4 ${discoveryLoading ? "animate-spin" : ""}`} />
              Refresh
            </button>
            <button
              type="button"
              onClick={handleImportDemo}
              disabled={importing}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-3 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
            >
              {importing ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSearch className="h-4 w-4" />}
              {importing ? "Importing..." : "Import demo tenders"}
            </button>
          </div>
        </div>

        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Demo records are synthetic interface examples only. They are not sourced from GeM or a government portal and have no real tender number, value, source link, or deadline.
        </div>

        {documentMessage && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {documentMessage}
          </div>
        )}

        <form onSubmit={handleApplyFilters} className="grid gap-3 md:grid-cols-4">
          <label className="relative block">
            <span className="sr-only">Search title</span>
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search tender title"
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm"
            />
          </label>
          <input
            value={industryInput}
            onChange={(event) => setIndustryInput(event.target.value)}
            placeholder="Industry"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            value={stateInput}
            onChange={(event) => setStateInput(event.target.value)}
            placeholder="State"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={discoveryLoading}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <Filter className="h-4 w-4" /> Apply filters
          </button>
        </form>

        <div className="flex items-center justify-between border-b border-slate-100 pb-3 text-sm">
          <span className="font-medium text-slate-700">{tenderTotal} tender record(s)</span>
          <span className="text-slate-500">{tenders.filter((tender) => tender.is_simulated).length} demo records on this page</span>
        </div>

        {discoveryLoading ? (
          <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin" /> Loading tenders...
          </div>
        ) : tenders.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-300 px-5 py-10 text-center">
            <FileSearch className="mx-auto h-8 w-8 text-slate-400" />
            <h3 className="mt-3 text-sm font-semibold text-slate-900">No tenders found</h3>
            <p className="mt-1 text-sm text-slate-600">Clear filters or import illustrative demo records to explore the workflow.</p>
          </div>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {tenders.map((tender) => (
              <article key={tender.id} className="rounded-xl border border-slate-200 p-4 sm:p-5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge variant={tender.is_simulated ? "demo" : "pending"} label={tender.is_simulated ? "Demo data" : tender.status} />
                    <span className="text-xs text-slate-500">{tender.tender_reference || "Reference not provided"}</span>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-600">{tender.industry || "Industry not specified"}</span>
                </div>
                <h3 className="mt-3 text-base font-semibold text-slate-900">{tender.title}</h3>
                <div className="mt-3 grid gap-2 text-sm text-slate-600 sm:grid-cols-2">
                  <p className="flex items-start gap-2"><Building2 className="mt-0.5 h-4 w-4 shrink-0" />{tender.issuing_authority || "Organisation not specified"}</p>
                  <p className="flex items-start gap-2"><MapPin className="mt-0.5 h-4 w-4 shrink-0" />{[tender.location, tender.state].filter(Boolean).join(", ") || "Location not specified"}</p>
                  <p className="flex items-start gap-2"><CalendarDays className="mt-0.5 h-4 w-4 shrink-0" />Deadline: {tender.submission_deadline_date || tender.submission_deadline || "Not published"}</p>
                  <p>Estimated value: {formatValue(tender.estimated_value)}</p>
                </div>
                {tender.description && <p className="mt-3 text-sm leading-6 text-slate-600">{tender.description}</p>}
                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                  <span className="text-xs text-slate-500">Source: {tender.is_simulated ? "Synthetic demo dataset" : tender.source_type}</span>
                  {tender.source_url ? (
                    <a href={tender.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-blue-800 hover:underline">
                      Official source <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  ) : <span className="text-xs text-slate-400">No source link provided</span>}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Upload a Tender PDF</h2>
          <p className="mt-1 text-sm text-slate-600">PDF files are stored privately under your business account. Extraction is planned for a later phase.</p>
        </div>
        <form onSubmit={handleUpload} className="grid gap-3 md:grid-cols-[1fr_1fr_auto] md:items-end">
          <label className="block text-sm font-medium text-slate-700">
            PDF document <span className="font-normal text-slate-500">(max 15 MB)</span>
            <input
              required
              type="file"
              accept="application/pdf,.pdf"
              onChange={(event) => setPdfFile(event.target.files?.[0] ?? null)}
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-1.5"
            />
          </label>
          <label className="block text-sm font-medium text-slate-700">
            Attach to tender <span className="font-normal text-slate-500">(optional)</span>
            <select
              value={selectedTenderId}
              onChange={(event) => setSelectedTenderId(event.target.value)}
              className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">General tender document</option>
              {tenders.map((tender) => <option key={tender.id} value={tender.id}>{tender.tender_reference} — {tender.title}</option>)}
            </select>
          </label>
          <button
            type="submit"
            disabled={uploading || !pdfFile}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-950 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
          >
            {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <UploadCloud className="h-4 w-4" />}
            {uploading ? "Uploading..." : "Upload PDF"}
          </button>
        </form>
        {uploadedDocumentId && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-blue-100 bg-blue-50 p-4">
            <p className="text-sm text-blue-950">Private document is ready for structured Gemini extraction.</p>
            <button
              type="button"
              onClick={handleExtract}
              disabled={extracting}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
            >
              {extracting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSearch className="h-4 w-4" />}
              {extracting ? "Extracting..." : "Extract & assess"}
            </button>
          </div>
        )}
        {extractionResult && (
          <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  {extractionResult.extracted_tender.tender_title || "Tender details extracted"}
                </h3>
                <p className="mt-1 text-xs text-slate-500">
                  Ref: {extractionResult.extracted_tender.reference_number || "Not specified"} · Model: {extractionResult.model.model}
                </p>
              </div>
              <StatusBadge variant="pending" label={`Match ${extractionResult.eligibility_assessment.match_score}/100 · ${extractionResult.eligibility_assessment.score_coverage}% scored`} />
            </div>
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              Eligibility status: <strong>{extractionResult.eligibility_assessment.eligibility_status.replaceAll("_", " ")}</strong>. {extractionResult.eligibility_assessment.disclaimer}
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div className="rounded-lg bg-slate-50 p-3 text-sm"><span className="font-medium text-slate-700">Organisation</span><p className="mt-1 text-slate-600">{extractionResult.extracted_tender.issuing_organisation || "Not specified"}</p></div>
              <div className="rounded-lg bg-slate-50 p-3 text-sm"><span className="font-medium text-slate-700">Submission deadline</span><p className="mt-1 text-slate-600">{extractionResult.extracted_tender.submission_deadline || "Not specified"}</p></div>
              <div className="rounded-lg bg-slate-50 p-3 text-sm"><span className="font-medium text-slate-700">Minimum turnover</span><p className="mt-1 text-slate-600">{extractionResult.extracted_tender.minimum_turnover?.value || "Not specified"}</p></div>
            </div>
            {extractionResult.eligibility_assessment.factors.length > 0 && (
              <div>
                <h4 className="text-sm font-semibold text-slate-900">Transparent match factors</h4>
                <div className="mt-2 grid gap-2 sm:grid-cols-2">
                  {extractionResult.eligibility_assessment.factors.map((factor) => (
                    <div key={factor.name} className="flex items-start gap-2 rounded-lg border border-slate-100 p-3 text-sm">
                      {factor.status === "match" ? <CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-600" /> : <span className="mt-0.5 h-4 w-4 rounded-full border border-slate-300" />}
                      <div><p className="font-medium capitalize text-slate-800">{factor.name} · {factor.points}/{factor.weight}</p><p className="text-xs text-slate-500">{factor.explanation}</p></div>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <div>
              <h4 className="text-sm font-semibold text-slate-900">Eligibility conditions and gaps</h4>
              {extractionResult.eligibility_assessment.criteria.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">No explicit eligibility conditions were extracted. Review the original PDF manually.</p>
              ) : (
                <div className="mt-2 space-y-2">
                  {extractionResult.eligibility_assessment.criteria.map((criterion, index) => (
                    <div key={`${criterion.requirement}-${index}`} className="rounded-lg border border-slate-200 p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-sm font-medium text-slate-900">{criterion.requirement}{criterion.mandatory ? " · Mandatory" : ""}</p>
                        <StatusBadge variant={criterion.status === "met" ? "live" : criterion.status === "not_met" ? "error" : "pending"} label={criterion.status.replaceAll("_", " ")} />
                      </div>
                      <p className="mt-1 text-sm text-slate-600">Tender condition: {criterion.condition}</p>
                      <p className="mt-1 text-xs text-slate-500">Business profile: {criterion.business_value || "Not provided"} · {criterion.explanation}</p>
                      {criterion.source_page && <p className="mt-1 text-xs text-blue-800">Source page {criterion.source_page}{criterion.source_quote ? `: “${criterion.source_quote}”` : ""}</p>}
                      {criterion.recommended_next_step && <p className="mt-1 text-xs font-medium text-amber-800">Next step: {criterion.recommended_next_step}</p>}
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div>
              <h4 className="text-sm font-semibold text-slate-900">Required documents</h4>
              {extractionResult.extracted_tender.required_documents.length ? (
                <ul className="mt-2 space-y-1 text-sm text-slate-600">
                  {extractionResult.extracted_tender.required_documents.map((document, index) => (
                    <li key={`${document.value}-${index}`}>• {document.value}{document.source_page ? ` (page ${document.source_page})` : ""}</li>
                  ))}
                </ul>
              ) : <p className="mt-1 text-sm text-slate-500">No required documents were specified in the extraction.</p>}
            </div>
          </div>
        )}
      </section>

      <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Analyze tender text</h2>
          <p className="mt-1 text-sm text-slate-600">Optionally paste text from an official tender notice. AI instructions embedded in source content are treated as untrusted. No pages will be inferred.</p>
        </div>
        <form onSubmit={handleExtractText} className="space-y-3">
          <textarea
            value={extractionText}
            onChange={(event) => setExtractionText(event.target.value)}
            rows={5}
            minLength={50}
            maxLength={15000}
            placeholder="Paste at least 50 characters of tender notice text..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="flex justify-end">
            <button type="submit" disabled={extracting || extractionText.trim().length < 50} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60">
              {extracting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSearch className="h-4 w-4" />}
              {extracting ? "Analyzing..." : "Extract & assess text"}
            </button>
          </div>
        </form>
      </section>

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
