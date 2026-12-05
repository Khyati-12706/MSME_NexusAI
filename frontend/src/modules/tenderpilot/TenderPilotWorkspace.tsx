import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  Bookmark,
  Building2,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  ExternalLink,
  FileCheck2,
  FileSearch,
  FileText,
  Filter,
  Loader2,
  MapPin,
  Network,
  RefreshCw,
  Save,
  Search,
  UploadCloud,
} from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { apiClient, getApiErrorMessage } from "../../services/api";
import {
  extractTenderDocument,
  extractTenderText,
  fetchBidWorkspace,
  fetchOpportunityPlan,
  fetchSavedTenders,
  fetchTenderDeadlines,
  fetchTenders,
  importDemoTenders,
  refreshBidWorkspace,
  refreshTenderDeadlineNotifications,
  saveExtractedTender,
  updateBidWorkspace,
  uploadTenderPdf,
  type BidChecklistStatus,
  type BidWorkspaceBundle,
  type BidWorkspaceStatus,
  type DeadlineTrackerEntry,
  type OpportunityExecutionPlan,
  type SavedTenderSummary,
  type TenderExtractionResponse,
  type TenderFilters,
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

type TenderPilotTab = "discovery" | "bid_workspace" | "saved_deadlines";

const CHECKLIST_STATUSES: BidChecklistStatus[] = [
  "Not Started",
  "In Progress",
  "Completed",
  "Needs Verification",
];

const BID_STATUS_OPTIONS: { value: BidWorkspaceStatus; label: string }[] = [
  { value: "watching", label: "Watching" },
  { value: "preparing", label: "Preparing Bid" },
  { value: "ready_for_review", label: "Ready for Final Review" },
  { value: "submitted_offline", label: "Submitted Manually (Offline)" },
  { value: "archived", label: "Archived" },
];

export function TenderPilotWorkspace() {
  const { business } = useAuth();
  const [activeTab, setActiveTab] = useState<TenderPilotTab>("discovery");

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

  // Phase 4: Bid Assistance state
  const [bidBundle, setBidBundle] = useState<BidWorkspaceBundle | null>(null);
  const [bidLoading, setBidLoading] = useState(false);
  const [bidSaving, setBidSaving] = useState(false);
  const [savedTenders, setSavedTenders] = useState<SavedTenderSummary[]>([]);
  const [deadlines, setDeadlines] = useState<DeadlineTrackerEntry[]>([]);
  const [savedLoading, setSavedLoading] = useState(false);
  const [opportunityLoading, setOpportunityLoading] = useState(false);
  const [opportunityPlan, setOpportunityPlan] = useState<OpportunityExecutionPlan | null>(null);

  const loadTenders = useCallback(
    async (activeFilters: TenderFilters = {}) => {
      if (!business) return;
      setDiscoveryLoading(true);
      try {
        const res = await fetchTenders(business.id, activeFilters);
        setTenders(res.tenders);
        setTenderTotal(res.total);
        setError(null);
      } catch (err) {
        setError(getApiErrorMessage(err, "Could not load tenders."));
      } finally {
        setDiscoveryLoading(false);
      }
    },
    [business],
  );

  const loadSavedAndDeadlines = useCallback(async () => {
    if (!business) return;
    setSavedLoading(true);
    try {
      const [savedRes, deadlineRes] = await Promise.all([
        fetchSavedTenders(business.id),
        fetchTenderDeadlines(business.id, false),
      ]);
      setSavedTenders(savedRes.saved_tenders);
      setDeadlines(deadlineRes.deadlines);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not load saved tenders and deadlines."));
    } finally {
      setSavedLoading(false);
    }
  }, [business]);

  useEffect(() => {
    void loadTenders();
  }, [loadTenders]);

  useEffect(() => {
    if (activeTab === "saved_deadlines") {
      void loadSavedAndDeadlines();
    }
  }, [activeTab, loadSavedAndDeadlines]);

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
      const res = await importDemoTenders(business.id);
      await loadTenders(filters);
      setDocumentMessage(
        `Imported ${res.imported} illustrative record(s); ${res.skipped_existing} already existed. This is demo data, not live tenders.`,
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
      const res = await extractTenderDocument(business.id, uploadedDocumentId);
      setExtractionResult(res);
      setDocumentMessage(
        res.extraction_status === "fallback"
          ? "AI extraction was temporarily unavailable; local text fallback was used. Verify every condition against the original tender PDF."
          : "Extraction completed. Verify each cited condition in the original tender PDF.",
      );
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
      const res = await extractTenderText(business.id, extractionText.trim());
      setExtractionResult(res);
      setDocumentMessage(
        res.extraction_status === "fallback"
          ? "AI extraction was temporarily unavailable; local deterministic text fallback was used. Verify every condition against the official source."
          : "Tender text analyzed. Verify every extracted condition against its official source.",
      );
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not extract tender conditions from this text."));
    } finally {
      setExtracting(false);
    }
  }

  async function handleOpenBidWorkspace(tenderId: string, documentId?: string) {
    if (!business) return;
    setBidLoading(true);
    setError(null);
    setActiveTab("bid_workspace");
    try {
      const bundle = await fetchBidWorkspace(business.id, tenderId, documentId);
      setBidBundle(bundle);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not open the bid preparation workspace."));
    } finally {
      setBidLoading(false);
    }
  }

  async function handleSaveExtractedToWorkspace() {
    if (!business || !extractionResult) return;
    setBidLoading(true);
    setError(null);
    try {
      const bundle = await saveExtractedTender(
        business.id,
        extractionResult.extracted_tender,
        extractionResult.document_id,
        true,
      );
      setBidBundle(bundle);
      setActiveTab("bid_workspace");
      setDocumentMessage("Tender saved to Bid Workspace with checklists and outlines ready for review.");
      await loadTenders(filters);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not save extracted tender to Bid Workspace."));
    } finally {
      setBidLoading(false);
    }
  }

  async function handlePersistBidWorkspace(bundleOverride?: BidWorkspaceBundle) {
    const target = bundleOverride ?? bidBundle;
    if (!business || !target) return;
    setBidSaving(true);
    setError(null);
    try {
      const updated = await updateBidWorkspace(business.id, target.tender.id, {
        document_id: target.workspace.document_id,
        is_saved: target.workspace.is_saved,
        bid_status: target.workspace.bid_status,
        preparation_checklist: target.workspace.preparation_checklist,
        required_documents_checklist: target.workspace.required_documents_checklist,
        technical_outline: target.workspace.technical_outline,
        administrative_outline: target.workspace.administrative_outline,
        notes: target.workspace.notes,
      });
      setBidBundle(updated);
      setDocumentMessage("Bid workspace progress saved.");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not save bid workspace changes."));
    } finally {
      setBidSaving(false);
    }
  }

  async function handleRefreshBidWorkspace() {
    if (!business || !bidBundle) return;
    setBidLoading(true);
    setError(null);
    try {
      const refreshed = await refreshBidWorkspace(
        business.id,
        bidBundle.tender.id,
        bidBundle.workspace.document_id || undefined,
      );
      setBidBundle(refreshed);
      setDocumentMessage("Missing document checks and draft outlines refreshed against your profile.");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not refresh bid workspace."));
    } finally {
      setBidLoading(false);
    }
  }

  async function handleBuildOpportunityPlan(tenderId: string) {
    if (!business) return;
    setOpportunityLoading(true);
    setError(null);
    try {
      setOpportunityPlan(await fetchOpportunityPlan(business.id, tenderId));
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not build the cross-module opportunity plan."));
    } finally {
      setOpportunityLoading(false);
    }
  }

  async function handleRefreshTenderNotifications() {
    if (!business) return;
    setSavedLoading(true);
    setError(null);
    try {
      const response = await refreshTenderDeadlineNotifications(business.id);
      setDocumentMessage(`Checked stored tender deadlines; ${response.notifications_attempted} reminder(s) were eligible for notification.`);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not refresh tender deadline notifications."));
    } finally {
      setSavedLoading(false);
    }
  }

  function updatePrepItem(itemId: string, patch: { status?: BidChecklistStatus; notes?: string }) {
    if (!bidBundle) return;
    const nextPrep = bidBundle.workspace.preparation_checklist.map((item) =>
      item.id === itemId ? { ...item, ...patch } : item,
    );
    setBidBundle({
      ...bidBundle,
      workspace: { ...bidBundle.workspace, preparation_checklist: nextPrep },
    });
  }

  function updateDocItem(itemId: string, patch: { status?: BidChecklistStatus; notes?: string }) {
    if (!bidBundle) return;
    const nextDocs = bidBundle.workspace.required_documents_checklist.map((item) =>
      item.id === itemId ? { ...item, ...patch } : item,
    );
    setBidBundle({
      ...bidBundle,
      workspace: { ...bidBundle.workspace, required_documents_checklist: nextDocs },
    });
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

  function checklistStatusBadgeVariant(status: BidChecklistStatus): "live" | "demo" | "pending" | "error" {
    if (status === "Completed") return "live";
    if (status === "Needs Verification") return "demo";
    if (status === "In Progress") return "pending";
    return "error";
  }

  function deadlineBadgeVariant(urgency: DeadlineTrackerEntry["urgency"]): "live" | "demo" | "pending" | "error" {
    if (urgency === "overdue") return "error";
    if (urgency === "due_soon") return "demo";
    if (urgency === "upcoming") return "live";
    return "pending";
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">TenderPilot</h1>
          <p className="text-sm text-slate-600">
            Discover tenders, extract requirements with provenance, and manage bid preparation checklists.
          </p>
        </div>
        <StatusBadge variant="live" label="Connected to Backend" />
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        <button
          type="button"
          onClick={() => setActiveTab("discovery")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium ${
            activeTab === "discovery"
              ? "bg-blue-950 text-white"
              : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          <FileSearch className="h-4 w-4" />
          Discovery & Extraction
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("bid_workspace")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium ${
            activeTab === "bid_workspace"
              ? "bg-blue-950 text-white"
              : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          <ClipboardCheck className="h-4 w-4" />
          Bid Workspace
          {bidBundle && (
            <span className="rounded-full bg-white/20 px-2 py-0.5 text-xs">
              {bidBundle.missing_document_count} missing
            </span>
          )}
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("saved_deadlines")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium ${
            activeTab === "saved_deadlines"
              ? "bg-blue-950 text-white"
              : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          <Clock className="h-4 w-4" />
          Saved Tenders & Deadlines
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {documentMessage && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {documentMessage}
        </div>
      )}

      {activeTab === "discovery" && (
        <>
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
                    <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                      <span className="text-xs text-slate-500">Source: {tender.is_simulated ? "Synthetic demo dataset" : tender.source_type}</span>
                      <div className="flex items-center gap-3">
                        {tender.source_url ? (
                          <a href={tender.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-blue-800 hover:underline">
                            Official source <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        ) : <span className="text-xs text-slate-400">No source link</span>}
                        <button
                          type="button"
                          onClick={() => void handleOpenBidWorkspace(tender.id)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-blue-900 px-2.5 py-1.5 text-xs font-medium text-blue-950 hover:bg-blue-50"
                        >
                          <ClipboardCheck className="h-3.5 w-3.5" />
                          Prepare Bid
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleBuildOpportunityPlan(tender.id)}
                          disabled={opportunityLoading}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                        >
                          {opportunityLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Network className="h-3.5 w-3.5" />}
                          Execution Plan
                        </button>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          {opportunityPlan && (
            <section className="space-y-4 rounded-xl border border-blue-200 bg-white p-5 sm:p-6">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Cross-Module Opportunity Execution Plan</h2>
                <p className="mt-1 text-sm text-slate-600">{opportunityPlan.tender.title} · {opportunityPlan.tender.reference || "Reference not specified"}</p>
              </div>
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">Participation check: {opportunityPlan.participation_check.message}</div>
              <div className="grid gap-3 lg:grid-cols-3">
                <div className="rounded-lg border border-slate-200 p-4">
                  <h3 className="text-sm font-semibold text-slate-900">MSME Connect · Partners</h3>
                  <p className="mt-1 text-xs text-slate-500">{opportunityPlan.partner_readiness.message}</p>
                  {opportunityPlan.partner_readiness.matches.length > 0 && <p className="mt-2 text-sm text-slate-700">{opportunityPlan.partner_readiness.matches.length} privacy-visible potential match(es).</p>}
                </div>
                <div className="rounded-lg border border-slate-200 p-4">
                  <h3 className="text-sm font-semibold text-slate-900">SupplyGuard · Materials</h3>
                  <p className="mt-1 text-xs text-slate-500">{opportunityPlan.supply_readiness.message}</p>
                  {opportunityPlan.supply_readiness.materials.map((material, index) => <p key={`${String(material.material)}-${index}`} className="mt-2 text-sm text-slate-700">{String(material.material)}: {String(material.readiness)}</p>)}
                </div>
                <div className="rounded-lg border border-slate-200 p-4">
                  <h3 className="text-sm font-semibold text-slate-900">SchemeSense · Support</h3>
                  <p className="mt-1 text-xs text-slate-500">{opportunityPlan.scheme_support.disclaimer || "Potential relevance only; verify with official sources."}</p>
                  {opportunityPlan.scheme_support.recommendations.slice(0, 3).map((scheme, index) => <p key={`${String(scheme.scheme_id)}-${index}`} className="mt-2 text-sm text-slate-700">{String(scheme.scheme_name)} · {String((scheme.eligibility_assessment as { eligibility_status?: string } | undefined)?.eligibility_status || "Review")}</p>)}
                </div>
              </div>
              <ol className="list-decimal space-y-1 pl-5 text-sm text-slate-700">{opportunityPlan.plan_steps.map((step) => <li key={step}>{step}</li>)}</ol>
              <p className="text-xs text-slate-500">{opportunityPlan.disclaimer}</p>
            </section>
          )}

          <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Upload a Tender PDF</h2>
              <p className="mt-1 text-sm text-slate-600">PDF files are stored privately under your business account for structured extraction and bid preparation.</p>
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
                <p className="text-sm text-blue-950">Private document is ready for structured Gemini extraction (with deterministic local fallback).</p>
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
                      Ref: {extractionResult.extracted_tender.reference_number || "Not specified"} · Model: {extractionResult.model.model} · Status: {extractionResult.extraction_status}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge variant="pending" label={`Match ${extractionResult.eligibility_assessment.match_score}/100 · ${extractionResult.eligibility_assessment.score_coverage}% scored`} />
                    <button
                      type="button"
                      onClick={() => void handleSaveExtractedToWorkspace()}
                      disabled={bidLoading}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-blue-950 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-900 disabled:opacity-60"
                    >
                      <Bookmark className="h-3.5 w-3.5" />
                      Save & Open Bid Workspace
                    </button>
                  </div>
                </div>
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                  Eligibility status: <strong>{extractionResult.eligibility_assessment.eligibility_status.replaceAll("_", " ")}</strong>. {extractionResult.eligibility_assessment.disclaimer}
                </div>
                {extractionResult.extraction_status === "fallback" && (
                  <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-900">
                    Local deterministic fallback was used because Gemini was unavailable. Please review all extracted requirements and dates directly against your tender PDF.
                  </div>
                )}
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
        </>
      )}

      {activeTab === "bid_workspace" && (
        <section className="space-y-6">
          {bidLoading ? (
            <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-14 text-sm text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin" /> Loading bid preparation workspace...
            </div>
          ) : !bidBundle ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
              <ClipboardCheck className="mx-auto h-8 w-8 text-slate-400" />
              <h2 className="mt-3 text-base font-semibold text-slate-900">
                Select a Tender to Prepare Your Bid
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Click <strong>Prepare Bid</strong> on any tender in Discovery, or extract a PDF and choose <strong>Save & Open Bid Workspace</strong>.
              </p>
              <button
                type="button"
                onClick={() => setActiveTab("discovery")}
                className="mt-4 rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900"
              >
                Go to Discovery & Extraction
              </button>
            </div>
          ) : (
            <>
              <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
                <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge
                        variant={bidBundle.tender.is_simulated ? "demo" : "live"}
                        label={bidBundle.tender.is_simulated ? "Demo Tender" : "Active Workspace"}
                      />
                      <span className="text-xs text-slate-500">
                        {bidBundle.tender.tender_reference || "No reference"}
                      </span>
                      <StatusBadge
                        variant={deadlineBadgeVariant(bidBundle.deadline.urgency)}
                        label={
                          bidBundle.deadline.submission_deadline_date
                            ? `Deadline: ${bidBundle.deadline.submission_deadline_date} (${
                                bidBundle.deadline.days_remaining !== null && bidBundle.deadline.days_remaining >= 0
                                  ? `${bidBundle.deadline.days_remaining}d left`
                                  : "overdue"
                              })`
                            : "No stored deadline"
                        }
                      />
                    </div>
                    <h2 className="mt-2 text-lg font-semibold text-slate-900">
                      {bidBundle.tender.title}
                    </h2>
                    <p className="text-sm text-slate-600">
                      {bidBundle.tender.issuing_authority || "Issuing authority not specified"}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        const updated = {
                          ...bidBundle,
                          workspace: {
                            ...bidBundle.workspace,
                            is_saved: !bidBundle.workspace.is_saved,
                          },
                        };
                        setBidBundle(updated);
                        void handlePersistBidWorkspace(updated);
                      }}
                      className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium ${
                        bidBundle.workspace.is_saved
                          ? "border-blue-900 bg-blue-50 text-blue-950"
                          : "border-slate-300 text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      <Bookmark className="h-3.5 w-3.5" />
                      {bidBundle.workspace.is_saved ? "Saved" : "Save Tender"}
                    </button>

                    <select
                      value={bidBundle.workspace.bid_status}
                      onChange={(e) => {
                        const nextStatus = e.target.value as BidWorkspaceStatus;
                        setBidBundle({
                          ...bidBundle,
                          workspace: { ...bidBundle.workspace, bid_status: nextStatus },
                        });
                      }}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
                    >
                      {BID_STATUS_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>

                    <button
                      type="button"
                      onClick={() => void handleRefreshBidWorkspace()}
                      disabled={bidLoading}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      Refresh Checks
                    </button>

                    <button
                      type="button"
                      onClick={() => void handlePersistBidWorkspace()}
                      disabled={bidSaving}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-blue-950 px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-900 disabled:opacity-60"
                    >
                      {bidSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                      {bidSaving ? "Saving..." : "Save Progress"}
                    </button>
                  </div>
                </div>

                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  {bidBundle.no_auto_submit_notice}
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                    <h3 className="text-base font-semibold text-slate-900">
                      Missing & Unverified Documents ({bidBundle.workspace.missing_documents.length})
                    </h3>
                  </div>
                </div>
                {bidBundle.workspace.missing_documents.length === 0 ? (
                  <p className="mt-2 text-sm text-emerald-700">
                    All extracted required documents have a tentative match in your business profile or uploaded vault. Verify validity before manual submission.
                  </p>
                ) : (
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    {bidBundle.workspace.missing_documents.map((item, idx) => (
                      <div key={`${item.document_name}-${idx}`} className="rounded-lg border border-amber-200 bg-amber-50/50 p-3">
                        <p className="text-sm font-medium text-slate-900">{item.document_name}</p>
                        <p className="mt-1 text-xs text-slate-600">{item.reason}</p>
                        {item.source_page && (
                          <p className="mt-1 text-xs text-blue-800">Tender page {item.source_page}</p>
                        )}
                        <p className="mt-1 text-xs font-medium text-amber-900">{item.recommended_action}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
                  <div className="flex items-center gap-2">
                    <ClipboardCheck className="h-4 w-4 text-blue-900" />
                    <h3 className="text-base font-semibold text-slate-900">Bid Preparation Checklist</h3>
                  </div>
                  <div className="space-y-3">
                    {bidBundle.workspace.preparation_checklist.map((item) => (
                      <div key={item.id} className="rounded-lg border border-slate-200 p-3">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <p className="text-sm font-medium text-slate-900">{item.title}</p>
                            <p className="text-xs capitalize text-slate-500">
                              {item.category}
                              {item.mandatory ? " · Mandatory" : ""}
                              {item.source_page ? ` · Page ${item.source_page}` : ""}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <StatusBadge variant={checklistStatusBadgeVariant(item.status)} label={item.status} />
                            <select
                              value={item.status}
                              onChange={(e) =>
                                updatePrepItem(item.id, { status: e.target.value as BidChecklistStatus })
                              }
                              className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                            >
                              {CHECKLIST_STATUSES.map((st) => (
                                <option key={st} value={st}>
                                  {st}
                                </option>
                              ))}
                            </select>
                          </div>
                        </div>
                        <input
                          value={item.notes}
                          onChange={(e) => updatePrepItem(item.id, { notes: e.target.value })}
                          placeholder="Add preparation notes..."
                          className="mt-2 w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-700"
                        />
                      </div>
                    ))}
                  </div>
                </div>

                <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
                  <div className="flex items-center gap-2">
                    <FileCheck2 className="h-4 w-4 text-blue-900" />
                    <h3 className="text-base font-semibold text-slate-900">Required Document Checklist</h3>
                  </div>
                  {bidBundle.workspace.required_documents_checklist.length === 0 ? (
                    <p className="text-sm text-slate-500">
                      No required documents listed yet. Upload/extract the tender PDF to populate this checklist.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {bidBundle.workspace.required_documents_checklist.map((doc) => (
                        <div key={doc.id} className="rounded-lg border border-slate-200 p-3">
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div>
                              <p className="text-sm font-medium text-slate-900">{doc.document_name}</p>
                              <p className="mt-0.5 text-xs text-slate-500">
                                {doc.matched_source || "Not detected in business profile or uploaded vault"}
                                {doc.source_page ? ` · Page ${doc.source_page}` : ""}
                              </p>
                            </div>
                            <div className="flex items-center gap-2">
                              <StatusBadge variant={checklistStatusBadgeVariant(doc.status)} label={doc.status} />
                              <select
                                value={doc.status}
                                onChange={(e) =>
                                  updateDocItem(doc.id, { status: e.target.value as BidChecklistStatus })
                                }
                                className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                              >
                                {CHECKLIST_STATUSES.map((st) => (
                                  <option key={st} value={st}>
                                    {st}
                                  </option>
                                ))}
                              </select>
                            </div>
                          </div>
                          <input
                            value={doc.notes}
                            onChange={(e) => updateDocItem(doc.id, { notes: e.target.value })}
                            placeholder="Document verification note..."
                            className="mt-2 w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-700"
                          />
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                {[bidBundle.workspace.technical_outline, bidBundle.workspace.administrative_outline].map(
                  (outline) => (
                    <div key={outline.outline_type} className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <FileText className="h-4 w-4 text-blue-900" />
                          <h3 className="text-base font-semibold text-slate-900">{outline.title}</h3>
                        </div>
                        <StatusBadge variant="demo" label="User-Reviewed Draft" />
                      </div>
                      <p className="text-xs text-slate-500">{outline.draft_notice}</p>
                      <div className="space-y-3">
                        {outline.sections.map((section) => (
                          <div key={section.heading} className="rounded-lg bg-slate-50 p-3">
                            <p className="text-sm font-semibold text-slate-800">{section.heading}</p>
                            {section.guidance && (
                              <p className="mt-0.5 text-xs text-slate-500">{section.guidance}</p>
                            )}
                            <ul className="mt-2 space-y-1 text-xs text-slate-700">
                              {section.draft_points.map((pt, i) => (
                                <li key={i}>• {pt}</li>
                              ))}
                            </ul>
                            {section.needs_verification.length > 0 && (
                              <p className="mt-2 text-xs font-medium text-amber-800">
                                Verify: {section.needs_verification.join(" ")}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-700">
                          Your Draft Notes ({outline.outline_type})
                          <textarea
                            rows={3}
                            value={outline.edited_notes}
                            onChange={(e) => {
                              const nextVal = e.target.value;
                              if (outline.outline_type === "technical") {
                                setBidBundle({
                                  ...bidBundle,
                                  workspace: {
                                    ...bidBundle.workspace,
                                    technical_outline: {
                                      ...bidBundle.workspace.technical_outline,
                                      edited_notes: nextVal,
                                    },
                                  },
                                });
                              } else {
                                setBidBundle({
                                  ...bidBundle,
                                  workspace: {
                                    ...bidBundle.workspace,
                                    administrative_outline: {
                                      ...bidBundle.workspace.administrative_outline,
                                      edited_notes: nextVal,
                                    },
                                  },
                                });
                              }
                            }}
                            placeholder="Record custom technical/administrative edits before exporting offline..."
                            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-800"
                          />
                        </label>
                      </div>
                    </div>
                  ),
                )}
              </div>
            </>
          )}
        </section>
      )}

      {activeTab === "saved_deadlines" && (
        <section className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">Saved Tenders & Deadline Tracker</h2>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => void handleRefreshTenderNotifications()}
                disabled={savedLoading}
                className="inline-flex items-center gap-2 rounded-lg border border-blue-900 bg-white px-3 py-2 text-xs font-medium text-blue-950 hover:bg-blue-50 disabled:opacity-60"
              >
                Refresh Deadline Alerts
              </button>
              <button
                type="button"
                onClick={() => void loadSavedAndDeadlines()}
                disabled={savedLoading}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${savedLoading ? "animate-spin" : ""}`} />
                Refresh
              </button>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="text-sm font-semibold text-slate-900">
                Saved Tenders ({savedTenders.length})
              </h3>
              {savedLoading ? (
                <p className="text-sm text-slate-500">Loading saved tenders...</p>
              ) : savedTenders.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No saved tenders yet. Open any tender's Bid Workspace to bookmark and track it.
                </p>
              ) : (
                <div className="space-y-3">
                  {savedTenders.map((item) => (
                    <div key={item.workspace_id} className="rounded-lg border border-slate-200 p-3.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-medium text-slate-500">
                          {item.tender.tender_reference || "No ref"}
                        </span>
                        <StatusBadge variant="pending" label={item.bid_status.replaceAll("_", " ")} />
                      </div>
                      <p className="mt-1 text-sm font-semibold text-slate-900">{item.tender.title}</p>
                      <p className="mt-1 text-xs text-slate-600">
                        Checklist: {item.preparation_completed}/{item.preparation_total} completed ·{" "}
                        {item.missing_document_count} missing document(s)
                      </p>
                      <div className="mt-3 flex items-center justify-between">
                        <span className="text-xs text-slate-500">
                          Deadline: {item.deadline.submission_deadline_date || "Not recorded"}
                        </span>
                        <button
                          type="button"
                          onClick={() => void handleOpenBidWorkspace(item.tender.id)}
                          className="rounded-lg border border-blue-900 px-2.5 py-1 text-xs font-medium text-blue-950 hover:bg-blue-50"
                        >
                          Open Workspace
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="text-sm font-semibold text-slate-900">
                Submission Deadline Tracker
              </h3>
              <p className="text-xs text-slate-500">
                Displays only actual stored deadlines. Tenders without a published date remain unscheduled.
              </p>
              {savedLoading ? (
                <p className="text-sm text-slate-500">Loading deadlines...</p>
              ) : deadlines.length === 0 ? (
                <p className="text-sm text-slate-500">No tenders in workspace.</p>
              ) : (
                <div className="space-y-3">
                  {deadlines.map((entry) => (
                    <div key={entry.tender_id} className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-3.5">
                      <div>
                        <p className="text-sm font-medium text-slate-900">{entry.title}</p>
                        <p className="text-xs text-slate-500">
                          {entry.tender_reference || "No ref"} ·{" "}
                          {entry.submission_deadline_date || "No deadline recorded"}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge
                          variant={deadlineBadgeVariant(entry.urgency)}
                          label={
                            entry.days_remaining === null
                              ? "Unscheduled"
                              : entry.days_remaining < 0
                                ? `${Math.abs(entry.days_remaining)}d overdue`
                                : `${entry.days_remaining}d left`
                          }
                        />
                        <button
                          type="button"
                          onClick={() => void handleOpenBidWorkspace(entry.tender_id)}
                          className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Open
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
