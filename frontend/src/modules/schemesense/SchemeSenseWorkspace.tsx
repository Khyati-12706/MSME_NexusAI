import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  Award,
  Building2,
  CalendarDays,
  CheckCircle2,
  ExternalLink,
  FileSearch,
  FileText,
  Filter,
  Landmark,
  Loader2,
  RefreshCw,
  Save,
  Search,
  ShieldCheck,
  UploadCloud,
} from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuth } from "../../hooks/useAuth";
import { getApiErrorMessage } from "../../services/api";
import {
  createSchemeApplicationWorkspace,
  extractSchemeDocument,
  extractSchemeText,
  fetchSchemeApplications,
  fetchSchemeDeadlines,
  fetchSchemeDetails,
  fetchSchemeEligibility,
  fetchSchemeRecommendations,
  fetchSchemes,
  importCuratedSchemes,
  matchSchemesQuery,
  refreshSchemeDeadlineNotifications,
  saveExtractedScheme,
  updateSchemeApplicationWorkspace,
  uploadSchemePdf,
  type SchemeApplicationEntry,
  type SchemeApplicationWorkspace,
  type SchemeDeadlineEntry,
  type MatchedSchemeItem,
  type SchemeEligibilityAssessment,
  type SchemeExtractionResponse,
  type SchemeFilters,
  type SchemeOverview,
  type SchemeRecommendationEntry,
  type SchemeRecord,
} from "./schemesenseApi";

type SchemeTab = "discover" | "recommendations" | "applications" | "extract";

export function SchemeSenseWorkspace() {
  const { business } = useAuth();
  const [activeTab, setActiveTab] = useState<SchemeTab>("discover");

  const [schemes, setSchemes] = useState<SchemeRecord[]>([]);
  const [overview, setOverview] = useState<SchemeOverview>({
    total_available: 0,
    current_count: 0,
    upcoming_count: 0,
    closed_count: 0,
    unverified_count: 0,
  });
  const [discoveryLoading, setDiscoveryLoading] = useState(true);
  const [importing, setImporting] = useState(false);
  const [selectedScheme, setSelectedScheme] = useState<SchemeRecord | null>(null);
  const [selectedAssessment, setSelectedAssessment] =
    useState<SchemeEligibilityAssessment | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [filters, setFilters] = useState<SchemeFilters>({});
  const [searchInput, setSearchInput] = useState("");
  const [categoryInput, setCategoryInput] = useState("");
  const [sizeInput, setSizeInput] = useState("");
  const [statusInput, setStatusInput] = useState("");

  // Phase 6 Recommendations & Eligibility
  const [recommendations, setRecommendations] = useState<SchemeRecommendationEntry[]>([]);
  const [potentiallyEligibleCount, setPotentiallyEligibleCount] = useState(0);
  const [recsLoading, setRecsLoading] = useState(false);

  // Phase 7 Application Assistance
  const [applications, setApplications] = useState<SchemeApplicationEntry[]>([]);
  const [deadlines, setDeadlines] = useState<SchemeDeadlineEntry[]>([]);
  const [applicationLoading, setApplicationLoading] = useState(false);
  const [activeApplication, setActiveApplication] =
    useState<SchemeApplicationWorkspace | null>(null);

  // Phase 6 Document Extraction
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadedDocId, setUploadedDocId] = useState<string | null>(null);
  const [extracting, setExtracting] = useState(false);
  const [schemeTextInput, setSchemeTextInput] = useState("");
  const [extractionResult, setExtractionResult] = useState<SchemeExtractionResponse | null>(null);
  const [savingExtracted, setSavingExtracted] = useState(false);

  // Quick AI query
  const [query, setQuery] = useState("");
  const [matchedSchemes, setMatchedSchemes] = useState<MatchedSchemeItem[]>([]);
  const [aiSource, setAiSource] = useState<string>("");
  const [matching, setMatching] = useState(false);

  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSchemes = useCallback(
    async (activeFilters: SchemeFilters = {}) => {
      if (!business) return;
      setDiscoveryLoading(true);
      try {
        const res = await fetchSchemes(business.id, activeFilters);
        setSchemes(res.schemes);
        setOverview(res.overview);
        setError(null);
      } catch (err) {
        setError(getApiErrorMessage(err, "Could not load schemes."));
      } finally {
        setDiscoveryLoading(false);
      }
    },
    [business],
  );

  const loadRecommendations = useCallback(async () => {
    if (!business) return;
    setRecsLoading(true);
    try {
      const res = await fetchSchemeRecommendations(business.id);
      setRecommendations(res.recommendations);
      setPotentiallyEligibleCount(res.potentially_eligible_count);
      setError(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not generate scheme recommendations."));
    } finally {
      setRecsLoading(false);
    }
  }, [business]);

  const loadApplications = useCallback(async () => {
    if (!business) return;
    setApplicationLoading(true);
    try {
      const [applicationRes, deadlineRes] = await Promise.all([
        fetchSchemeApplications(business.id),
        fetchSchemeDeadlines(business.id),
      ]);
      setApplications(applicationRes.applications);
      setDeadlines(deadlineRes.deadlines);
      setError(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not load scheme applications."));
    } finally {
      setApplicationLoading(false);
    }
  }, [business]);

  useEffect(() => {
    void loadSchemes();
  }, [loadSchemes]);

  useEffect(() => {
    if (activeTab === "recommendations") {
      void loadRecommendations();
    }
    if (activeTab === "applications") {
      void loadApplications();
    }
  }, [activeTab, loadRecommendations, loadApplications]);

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

  async function handleImportCurated() {
    if (!business) return;
    setImporting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await importCuratedSchemes(business.id);
      await loadSchemes(filters);
      setNotice(
        `Loaded ${res.imported} curated scheme(s); ${res.skipped_existing} already in workspace. Verify current guidelines on each official portal before applying.`,
      );
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not load curated MSME schemes."));
    } finally {
      setImporting(false);
    }
  }

  async function handleApplyFilters(e: FormEvent) {
    e.preventDefault();
    const nextFilters: SchemeFilters = {
      search: searchInput.trim() || undefined,
      category: categoryInput.trim() || undefined,
      business_size: sizeInput.trim() || undefined,
      status: statusInput.trim() || undefined,
    };
    setFilters(nextFilters);
    await loadSchemes(nextFilters);
  }

  async function handleViewDetails(schemeId: string) {
    if (!business) return;
    setDetailLoading(true);
    setError(null);
    try {
      const detail = await fetchSchemeDetails(business.id, schemeId);
      setSelectedScheme(detail);
      setSelectedAssessment(null);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not load scheme details."));
    } finally {
      setDetailLoading(false);
    }
  }

  async function handleCheckEligibility(schemeId: string) {
    if (!business) return;
    setDetailLoading(true);
    setError(null);
    try {
      const res = await fetchSchemeEligibility(business.id, schemeId);
      setSelectedScheme(res.scheme);
      setSelectedAssessment(res.eligibility_assessment);
      setActiveTab("discover");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not run scheme eligibility check."));
    } finally {
      setDetailLoading(false);
    }
  }

  async function handleStartApplication(schemeId: string) {
    if (!business) return;
    setApplicationLoading(true);
    setError(null);
    try {
      const res = await createSchemeApplicationWorkspace(business.id, schemeId);
      setActiveApplication(res.workspace);
      await loadApplications();
      setActiveTab("applications");
      setNotice(`Application workspace opened for "${res.scheme.scheme_name}".`);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not create the application workspace."));
    } finally {
      setApplicationLoading(false);
    }
  }

  async function handleUpdateApplication(
    schemeId: string,
    workspace: SchemeApplicationWorkspace,
  ) {
    if (!business) return;
    setApplicationLoading(true);
    setError(null);
    try {
      const res = await updateSchemeApplicationWorkspace(business.id, schemeId, {
        application_status: workspace.application_status,
        application_checklist: workspace.application_checklist,
        required_documents_checklist: workspace.required_documents_checklist,
        target_submission_date: workspace.target_submission_date,
        notes: workspace.notes,
        is_saved: workspace.is_saved,
      });
      setActiveApplication(res.workspace);
      await loadApplications();
      setNotice("Application progress saved.");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not save application progress."));
    } finally {
      setApplicationLoading(false);
    }
  }

  async function handleRefreshDeadlineNotifications() {
    if (!business) return;
    setApplicationLoading(true);
    setError(null);
    try {
      const res = await refreshSchemeDeadlineNotifications(business.id);
      setNotice(
        res.notifications_created
          ? `Created ${res.notifications_created} scheme deadline notification(s).`
          : "No new scheme deadline notifications are due.",
      );
      await loadApplications();
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not refresh deadline notifications."));
    } finally {
      setApplicationLoading(false);
    }
  }

  async function handleUploadSchemePdf(e: FormEvent) {
    e.preventDefault();
    if (!business || !pdfFile) return;
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const uploaded = await uploadSchemePdf(business.id, pdfFile);
      setUploadedDocId(uploaded.document_id);
      setExtractionResult(null);
      setNotice(`${uploaded.file_name} uploaded securely. Run extraction to assess eligibility.`);
      setPdfFile(null);
      (e.currentTarget as HTMLFormElement).reset();
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not upload scheme PDF."));
    } finally {
      setUploading(false);
    }
  }

  async function handleExtractUploadedPdf() {
    if (!business || !uploadedDocId) return;
    setExtracting(true);
    setError(null);
    try {
      const res = await extractSchemeDocument(business.id, uploadedDocId);
      setExtractionResult(res);
      setNotice(
        res.extraction_status === "fallback"
          ? "Gemini was temporarily unavailable; local deterministic scheme extraction was used. Verify conditions manually."
          : "Scheme PDF extracted and evaluated against your business profile.",
      );
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not extract scheme PDF."));
    } finally {
      setExtracting(false);
    }
  }

  async function handleExtractSchemeText(e: FormEvent) {
    e.preventDefault();
    if (!business || schemeTextInput.trim().length < 50) return;
    setExtracting(true);
    setError(null);
    try {
      const res = await extractSchemeText(business.id, schemeTextInput.trim());
      setExtractionResult(res);
      setNotice(
        res.extraction_status === "fallback"
          ? "Local deterministic text extraction used. Verify all conditions against the official notice."
          : "Scheme text extracted and assessed against your business profile.",
      );
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not extract scheme text."));
    } finally {
      setExtracting(false);
    }
  }

  async function handleSaveExtractedScheme() {
    if (!business || !extractionResult) return;
    setSavingExtracted(true);
    setError(null);
    try {
      const res = await saveExtractedScheme(
        business.id,
        extractionResult.extracted_scheme,
        extractionResult.document_id,
      );
      setNotice(`Saved "${res.scheme.scheme_name}" to your SchemeSense workspace.`);
      await loadSchemes(filters);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not save extracted scheme."));
    } finally {
      setSavingExtracted(false);
    }
  }

  async function handleMatch(e: FormEvent) {
    e.preventDefault();
    if (!business || !query.trim()) return;
    setMatching(true);
    setError(null);
    try {
      const res = await matchSchemesQuery(business.id, query.trim());
      setMatchedSchemes(res.matched_schemes);
      setAiSource(String(res.ai_source || ""));
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to match government schemes."));
    } finally {
      setMatching(false);
    }
  }

  function statusBadgeVariant(status: SchemeRecord["status"]): "live" | "demo" | "pending" | "error" {
    if (status === "current") return "live";
    if (status === "upcoming") return "demo";
    if (status === "closed") return "error";
    return "pending";
  }

  function eligibilityBadgeVariant(status: string): "live" | "demo" | "pending" | "error" {
    if (status === "potentially_eligible") return "live";
    if (status === "potentially_eligible_verification_required") return "demo";
    if (status === "appears_ineligible_based_on_stated_conditions") return "error";
    return "pending";
  }

  function renderAssessmentBlock(assessment: SchemeEligibilityAssessment) {
    return (
      <div className="space-y-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge
              variant={eligibilityBadgeVariant(assessment.eligibility_status)}
              label={assessment.eligibility_status.replaceAll("_", " ")}
            />
            <StatusBadge
              variant={assessment.mandatory_passed ? "live" : "error"}
              label={assessment.mandatory_passed ? "Mandatory rules clear" : "Mandatory condition failed"}
            />
          </div>
          <span className="text-sm font-semibold text-blue-950">
            Score {assessment.match_score}/100 ({assessment.score_coverage}% evaluated)
          </span>
        </div>

        <p className="text-xs text-amber-900 rounded-lg border border-amber-200 bg-amber-50 p-2.5">
          {assessment.match_explanation} {assessment.disclaimer}
        </p>

        <div>
          <h4 className="text-xs font-semibold uppercase text-slate-600">Why Recommended / Factor Breakdown</h4>
          <div className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {assessment.factors.map((f) => (
              <div key={f.name} className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs">
                <p className="font-semibold capitalize text-slate-800">
                  {f.name.replaceAll("_", " ")} · {f.points}/{f.weight}
                </p>
                <p className="mt-0.5 text-slate-500">{f.explanation}</p>
              </div>
            ))}
          </div>
        </div>

        {assessment.criteria.length > 0 && (
          <div>
            <h4 className="text-xs font-semibold uppercase text-slate-600">Condition Checks</h4>
            <div className="mt-2 space-y-2">
              {assessment.criteria.map((c, idx) => (
                <div key={`${c.requirement}-${idx}`} className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-800">
                      {c.requirement}
                      {c.mandatory ? " (Mandatory)" : ""}
                    </span>
                    <StatusBadge
                      variant={c.status === "met" ? "live" : c.status === "not_met" ? "error" : "pending"}
                      label={c.status.replaceAll("_", " ")}
                    />
                  </div>
                  <p className="mt-1 text-slate-600">{c.condition}</p>
                  <p className="mt-0.5 text-slate-500">
                    Profile: {c.business_value || "Not provided"} · {c.explanation}
                  </p>
                  {c.recommended_next_step && (
                    <p className="mt-0.5 font-medium text-amber-800">Next step: {c.recommended_next_step}</p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        <div>
          <h4 className="text-xs font-semibold uppercase text-slate-600">
            Missing Document Detection ({assessment.missing_documents.length} required item(s))
          </h4>
          {assessment.missing_documents.length === 0 ? (
            <p className="mt-1 text-xs text-slate-500">
              No explicit required documents were extracted for this scheme. Check the official portal.
            </p>
          ) : (
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {assessment.missing_documents.map((doc) => (
                <div key={doc.document_name} className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">{doc.document_name}</span>
                    <StatusBadge
                      variant={doc.uploaded_in_vault ? "live" : doc.info_available ? "demo" : "error"}
                      label={
                        doc.uploaded_in_vault
                          ? "In Vault"
                          : doc.info_available
                            ? "Profile Ref"
                            : "Missing"
                      }
                    />
                  </div>
                  <p className="mt-1 text-slate-500">
                    {doc.matched_source || "Not detected in profile or uploaded vault"}
                  </p>
                  <p className="mt-0.5 text-amber-900">{doc.what_business_must_provide}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">SchemeSense</h1>
          <p className="text-sm text-slate-600">
            Discover government MSME schemes, extract official circulars, and evaluate eligibility with missing-document checks.
          </p>
        </div>
        <StatusBadge variant="live" label="Connected to Backend" />
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        <button
          type="button"
          onClick={() => setActiveTab("discover")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium ${
            activeTab === "discover"
              ? "bg-blue-950 text-white"
              : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          <Landmark className="h-4 w-4" />
          Discover & Details
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("recommendations")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium ${
            activeTab === "recommendations"
              ? "bg-blue-950 text-white"
              : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          <Award className="h-4 w-4" />
          Recommended & Eligibility
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("applications")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium ${
            activeTab === "applications"
              ? "bg-blue-950 text-white"
              : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          <CheckCircle2 className="h-4 w-4" />
          Applications
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("extract")}
          className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium ${
            activeTab === "extract"
              ? "bg-blue-950 text-white"
              : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          <FileSearch className="h-4 w-4" />
          Extract Scheme PDF / Text
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {notice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
        </div>
      )}

      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium text-slate-500">Total Schemes in Workspace</p>
          <p className="mt-1 text-2xl font-semibold text-slate-900">{overview.total_available}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium text-slate-500">Current / Active</p>
          <p className="mt-1 text-2xl font-semibold text-emerald-700">{overview.current_count}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium text-slate-500">Potentially Eligible (AI)</p>
          <p className="mt-1 text-2xl font-semibold text-blue-900">{potentiallyEligibleCount}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium text-slate-500">Closed / Unverified</p>
          <p className="mt-1 text-2xl font-semibold text-slate-700">
            {overview.closed_count + overview.unverified_count}
          </p>
        </div>
      </section>

      {activeTab === "discover" && (
        <>
          <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Discover Government Schemes</h2>
                <p className="mt-1 text-sm text-slate-600">
                  Load the curated dataset sourced from official portals (`myScheme`, `msme.gov.in`, `zed.msme.gov.in`, `startupindia.gov.in`).
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void loadSchemes(filters)}
                  disabled={discoveryLoading}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                >
                  <RefreshCw className={`h-4 w-4 ${discoveryLoading ? "animate-spin" : ""}`} />
                  Refresh
                </button>
                <button
                  type="button"
                  onClick={() => void handleImportCurated()}
                  disabled={importing}
                  className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
                >
                  {importing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Landmark className="h-4 w-4" />}
                  {importing ? "Loading..." : "Load curated MSME schemes"}
                </button>
              </div>
            </div>

            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
              Informational discovery only — SchemeSense never guarantees scheme approval, subsidy availability, or sanction. Always confirm latest guidelines and deadlines on the official portal link.
            </div>

            <form onSubmit={handleApplyFilters} className="grid gap-3 md:grid-cols-5">
              <label className="relative block md:col-span-2">
                <span className="sr-only">Search scheme name</span>
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search scheme name (e.g., ZED, CGTMSE, PMEGP)"
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm"
                />
              </label>
              <input
                value={categoryInput}
                onChange={(e) => setCategoryInput(e.target.value)}
                placeholder="Category (e.g., Credit)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={sizeInput}
                onChange={(e) => setSizeInput(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">All MSME Sizes</option>
                <option value="Micro">Micro</option>
                <option value="Small">Small</option>
                <option value="Medium">Medium</option>
              </select>
              <div className="flex gap-2">
                <select
                  value={statusInput}
                  onChange={(e) => setStatusInput(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">All Statuses</option>
                  <option value="current">Current</option>
                  <option value="upcoming">Upcoming</option>
                  <option value="closed">Closed</option>
                  <option value="unverified">Unverified</option>
                </select>
                <button
                  type="submit"
                  disabled={discoveryLoading}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Filter className="h-4 w-4" />
                  Filter
                </button>
              </div>
            </form>

            {discoveryLoading ? (
              <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
                <Loader2 className="h-5 w-5 animate-spin" /> Loading schemes...
              </div>
            ) : schemes.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-300 px-5 py-10 text-center">
                <Landmark className="mx-auto h-8 w-8 text-slate-400" />
                <h3 className="mt-3 text-sm font-semibold text-slate-900">No schemes in workspace yet</h3>
                <p className="mt-1 text-sm text-slate-600">
                  Click <strong>Load curated MSME schemes</strong> above to populate verified Indian MSME programmes.
                </p>
              </div>
            ) : (
              <div className="grid gap-4 lg:grid-cols-2">
                {schemes.map((scheme) => (
                  <article key={scheme.id} className="rounded-xl border border-slate-200 p-4 sm:p-5">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge variant={statusBadgeVariant(scheme.status)} label={scheme.status} />
                        <span className="text-xs font-medium text-slate-500">
                          {scheme.scheme_code || "Scheme"}
                        </span>
                      </div>
                      <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-600">
                        {scheme.category || "General MSME"}
                      </span>
                    </div>

                    <h3 className="mt-3 text-base font-semibold text-slate-900">{scheme.scheme_name}</h3>
                    <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
                      <Building2 className="h-3.5 w-3.5" />
                      {scheme.authority || scheme.department || "Government of India"}
                    </p>

                    <p className="mt-3 text-sm leading-6 text-slate-600">
                      {scheme.benefits_summary || scheme.description}
                    </p>

                    <div className="mt-3 grid gap-2 text-xs text-slate-600 sm:grid-cols-2">
                      <p className="flex items-center gap-1.5">
                        <ShieldCheck className="h-3.5 w-3.5 text-slate-400" />
                        Sizes:{" "}
                        {scheme.business_size_requirements?.length
                          ? scheme.business_size_requirements.join(", ")
                          : "All sizes"}
                      </p>
                      <p className="flex items-center gap-1.5">
                        <CalendarDays className="h-3.5 w-3.5 text-slate-400" />
                        Deadline: {scheme.application_deadline || "Not specified"}
                      </p>
                    </div>

                    <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                      <div className="flex items-center gap-3 text-xs text-slate-500">
                        <span>Verified: {scheme.last_verified_at || "Unverified"}</span>
                        {scheme.official_source_url && (
                          <a
                            href={scheme.official_source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 font-medium text-blue-800 hover:underline"
                          >
                            Official Portal <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => void handleCheckEligibility(scheme.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-blue-950 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-blue-900"
                        >
                          <Award className="h-3.5 w-3.5" />
                          Check Fit
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleViewDetails(scheme.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-blue-900 px-2.5 py-1.5 text-xs font-medium text-blue-950 hover:bg-blue-50"
                        >
                          <FileText className="h-3.5 w-3.5" />
                          Details
                        </button>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          {(detailLoading || selectedScheme) && (
            <section className="space-y-4 rounded-xl border border-blue-200 bg-white p-5 sm:p-6">
              {detailLoading ? (
                <div className="flex items-center gap-2 text-sm text-slate-500">
                  <Loader2 className="h-4 w-4 animate-spin" /> Loading scheme details & eligibility...
                </div>
              ) : (
                selectedScheme && (
                  <>
                    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge variant={statusBadgeVariant(selectedScheme.status)} label={selectedScheme.status} />
                          <span className="text-xs text-slate-500">
                            {selectedScheme.scheme_code} · {selectedScheme.category}
                          </span>
                        </div>
                        <h2 className="mt-2 text-lg font-semibold text-slate-900">
                          {selectedScheme.scheme_name}
                        </h2>
                        <p className="text-sm text-slate-600">
                          {selectedScheme.authority}
                          {selectedScheme.department ? ` — ${selectedScheme.department}` : ""}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        {!selectedAssessment && (
                          <button
                            type="button"
                            onClick={() => void handleCheckEligibility(selectedScheme.id)}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-950 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-900"
                          >
                            <Award className="h-3.5 w-3.5" />
                            Run Eligibility Check
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => void handleStartApplication(selectedScheme.id)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-700 px-3 py-1.5 text-xs font-medium text-emerald-800 hover:bg-emerald-50"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Start Application
                        </button>
                        {selectedScheme.official_source_url && (
                          <a
                            href={selectedScheme.official_source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1.5 rounded-lg border border-blue-900 px-3 py-1.5 text-xs font-medium text-blue-950 hover:bg-blue-50"
                          >
                            Official Source <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        )}
                        <button
                          type="button"
                          onClick={() => {
                            setSelectedScheme(null);
                            setSelectedAssessment(null);
                          }}
                          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Close
                        </button>
                      </div>
                    </div>

                    {selectedAssessment && renderAssessmentBlock(selectedAssessment)}

                    <p className="text-sm leading-6 text-slate-700">{selectedScheme.description}</p>

                    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                      <div className="rounded-lg bg-slate-50 p-3 text-sm">
                        <span className="font-medium text-slate-800">Benefits</span>
                        <p className="mt-1 text-xs leading-5 text-slate-600">
                          {selectedScheme.benefits_summary || "See official portal"}
                        </p>
                      </div>
                      <div className="rounded-lg bg-slate-50 p-3 text-sm">
                        <span className="font-medium text-slate-800">Financial Conditions</span>
                        <p className="mt-1 text-xs leading-5 text-slate-600">
                          {selectedScheme.financial_conditions || "Verify on official portal"}
                        </p>
                      </div>
                      <div className="rounded-lg bg-slate-50 p-3 text-sm">
                        <span className="font-medium text-slate-800">Location & Verification</span>
                        <p className="mt-1 text-xs text-slate-600">
                          Region: {selectedScheme.location_requirements}
                        </p>
                        <p className="mt-1 text-xs text-slate-600">
                          Last verified: {selectedScheme.last_verified_at || "Not recorded"}
                        </p>
                        <p className="mt-1 text-xs text-slate-600">
                          Deadline: {selectedScheme.application_deadline}
                        </p>
                      </div>
                    </div>

                    <div className="grid gap-6 md:grid-cols-2">
                      <div>
                        <h3 className="text-sm font-semibold text-slate-900">Eligibility Conditions</h3>
                        {selectedScheme.eligibility_conditions?.length ? (
                          <ul className="mt-2 space-y-2">
                            {selectedScheme.eligibility_conditions.map((cond, idx) => (
                              <li key={idx} className="rounded-lg border border-slate-200 p-2.5 text-xs">
                                <span className="font-semibold text-slate-800">
                                  {cond.label}
                                  {cond.mandatory ? " (Mandatory)" : ""}:{" "}
                                </span>
                                <span className="text-slate-600">{cond.condition}</span>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <p className="mt-2 text-xs text-slate-500">
                            Check official portal for detailed eligibility norms.
                          </p>
                        )}
                      </div>

                      <div>
                        <h3 className="text-sm font-semibold text-slate-900">
                          Required Registrations & Documents
                        </h3>
                        <div className="mt-2 space-y-2">
                          {selectedScheme.required_registrations?.length > 0 && (
                            <p className="text-xs text-slate-700">
                              <strong>Registrations:</strong>{" "}
                              {selectedScheme.required_registrations.join(", ")}
                            </p>
                          )}
                          <ul className="space-y-1 text-xs text-slate-700">
                            {selectedScheme.document_checklist.map((doc) => (
                              <li key={doc} className="flex items-start gap-1.5">
                                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-800" />
                                <span>{doc}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      </div>
                    </div>

                    {selectedScheme.application_procedure && (
                      <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                        <h3 className="text-xs font-semibold uppercase text-slate-600">
                          Application Procedure
                        </h3>
                        <p className="mt-1 text-sm text-slate-700">
                          {selectedScheme.application_procedure}
                        </p>
                      </div>
                    )}
                  </>
                )
              )}
            </section>
          )}

          <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Quick AI Scheme Query</h2>
              <p className="mt-1 text-xs text-slate-600">
                Ask a targeted question about government schemes for {business.business_name}.
              </p>
            </div>
            <form onSubmit={handleMatch} className="flex flex-col gap-3 sm:flex-row">
              <input
                required
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="e.g., Which central and state schemes support machinery upgrades?"
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={matching}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-950 px-5 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
              >
                {matching && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>{matching ? "Matching..." : "Find Schemes"}</span>
              </button>
            </form>

            {matchedSchemes.length > 0 && (
              <div className="space-y-3 pt-2">
                <p className="text-xs text-slate-500">
                  Matched {matchedSchemes.length} scheme(s) • Source: {aiSource}
                </p>
                {matchedSchemes.map((s) => (
                  <div key={s.scheme_name} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-slate-900">{s.scheme_name}</h3>
                      <StatusBadge variant="live" label={s.eligibility_status} />
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      {s.authority} • Deadline: {s.application_deadline}
                    </p>
                    <p className="mt-2 text-sm text-slate-700">{s.benefits_summary}</p>
                    <ul className="mt-2 list-disc pl-5 text-xs text-slate-700">
                      {s.document_checklist.map((doc) => (
                        <li key={doc}>{doc}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      {activeTab === "recommendations" && (
        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Recommended Schemes & Eligibility Analysis
              </h2>
              <p className="mt-1 text-xs text-slate-600">
                Ranked deterministically for {business.business_name} ({business.business_size} · {business.industry} · {business.state}). Mandatory checks are evaluated separately from numerical scores.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void loadRecommendations()}
              disabled={recsLoading}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${recsLoading ? "animate-spin" : ""}`} />
              Recalculate
            </button>
          </div>

          {recsLoading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin" /> Evaluating schemes against your business profile...
            </div>
          ) : recommendations.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 p-8 text-center">
              <AlertTriangle className="mx-auto h-7 w-7 text-slate-400" />
              <p className="mt-2 text-sm text-slate-600">
                No schemes in your workspace yet. Load curated schemes from the Discover tab first.
              </p>
            </div>
          ) : (
            <div className="space-y-5">
              {recommendations.map((entry) => (
                <div key={entry.scheme.id} className="space-y-3 rounded-xl border border-slate-200 p-4 sm:p-5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="text-xs text-slate-500">
                        {entry.scheme.scheme_code} · {entry.scheme.authority}
                      </p>
                      <h3 className="text-base font-semibold text-slate-900">
                        {entry.scheme.scheme_name}
                      </h3>
                    </div>
                    {entry.scheme.official_source_url && (
                      <a
                        href={entry.scheme.official_source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-blue-800 hover:underline"
                      >
                        Official Portal <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    )}
                  </div>
                  {renderAssessmentBlock(entry.eligibility_assessment)}
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {activeTab === "applications" && (
        <section className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-5">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Scheme Application Assistance</h2>
              <p className="mt-1 text-xs text-slate-600">
                Track preparation locally. SchemeSense does not submit applications or guarantee approval.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void handleRefreshDeadlineNotifications()}
              disabled={applicationLoading}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <CalendarDays className="h-3.5 w-3.5" />
              Refresh Deadline Alerts
            </button>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            {deadlines.map((deadline) => (
              <article key={deadline.scheme_id} className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs text-slate-500">{deadline.deadline_status}</p>
                    <h3 className="mt-1 text-sm font-semibold text-slate-900">{deadline.scheme_name}</h3>
                  </div>
                  <span className="text-sm font-semibold text-blue-950">{deadline.progress_percent}%</span>
                </div>
                <p className="mt-3 text-xs text-slate-600">
                  Deadline: {deadline.application_deadline_date || "Not recorded"}
                  {deadline.days_remaining !== null && ` (${deadline.days_remaining} days remaining)`}
                </p>
                <div className="mt-3 flex items-center justify-between gap-2">
                  <StatusBadge
                    variant={
                      deadline.deadline_status === "overdue" || deadline.deadline_status === "critical"
                        ? "error"
                        : deadline.deadline_status === "upcoming"
                          ? "pending"
                          : "demo"
                    }
                    label={deadline.application_status.replaceAll("_", " ")}
                  />
                  {deadline.official_source_url && (
                    <a
                      href={deadline.official_source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-medium text-blue-800"
                    >
                      Official Portal <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </article>
            ))}
            {deadlines.length === 0 && (
              <p className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500 lg:col-span-3">
                No schemes are available for application tracking yet.
              </p>
            )}
          </div>

          {applications.length > 0 && (
            <div className="grid gap-4 lg:grid-cols-2">
              {applications.map((entry) => (
                <article key={entry.workspace.id} className="rounded-xl border border-slate-200 bg-white p-5">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-xs text-slate-500">{entry.scheme.scheme_code || "Scheme"}</p>
                      <h3 className="mt-1 text-base font-semibold text-slate-900">
                        {entry.scheme.scheme_name || "Scheme Application"}
                      </h3>
                    </div>
                    <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-950">
                      {entry.workspace.progress_percent}% complete
                    </span>
                  </div>

                  <select
                    value={entry.workspace.application_status}
                    onChange={(e) => {
                      setActiveApplication({
                        ...entry.workspace,
                        application_status: e.target.value as SchemeApplicationWorkspace["application_status"],
                      });
                    }}
                    className="mt-3 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="watching">Watching</option>
                    <option value="preparing">Preparing</option>
                    <option value="ready_for_review">Ready for Review</option>
                    <option value="submitted_offline">Submitted Offline</option>
                    <option value="archived">Archived</option>
                  </select>

                  <div className="mt-4 space-y-2">
                    {entry.workspace.application_checklist.map((item) => (
                      <label key={item.id} className="flex items-start gap-2 rounded-lg border border-slate-200 p-2.5 text-xs">
                        <input
                          type="checkbox"
                          checked={item.status === "Completed"}
                          onChange={(e) => {
                            const nextWorkspace = {
                              ...entry.workspace,
                              application_status: entry.workspace.application_status,
                              application_checklist: entry.workspace.application_checklist.map((candidate) =>
                                candidate.id === item.id
                                  ? { ...candidate, status: e.target.checked ? "Completed" as const : "Not Started" as const }
                                  : candidate,
                              ),
                            };
                            setActiveApplication(nextWorkspace);
                            void handleUpdateApplication(entry.workspace.scheme_id, nextWorkspace);
                          }}
                          className="mt-0.5"
                        />
                        <span>
                          <span className="font-medium text-slate-800">{item.title}</span>
                          {item.mandatory && <span className="ml-1 text-rose-700">(Mandatory)</span>}
                        </span>
                      </label>
                    ))}
                  </div>

                  {entry.workspace.required_documents_checklist.length > 0 && (
                    <div className="mt-4">
                      <h4 className="text-xs font-semibold uppercase text-slate-600">Required Documents</h4>
                      <div className="mt-2 space-y-1">
                        {entry.workspace.required_documents_checklist.map((doc) => (
                          <div key={doc.id} className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs">
                            <span className="text-slate-700">{doc.document_name}</span>
                            <StatusBadge
                              variant={
                                doc.availability_status === "uploaded_in_vault"
                                  ? "live"
                                  : doc.availability_status === "available_in_profile"
                                    ? "demo"
                                    : "error"
                              }
                              label={doc.availability_status.replaceAll("_", " ")}
                            />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <button
                    type="button"
                    onClick={() => void handleUpdateApplication(entry.workspace.scheme_id, activeApplication?.id === entry.workspace.id ? activeApplication : entry.workspace)}
                    disabled={applicationLoading}
                    className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-950 px-3 py-2 text-sm font-medium text-white"
                  >
                    <Save className="h-4 w-4" />
                    Save Application Progress
                  </button>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {activeTab === "extract" && (
        <section className="space-y-6">
          <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Upload Official Scheme PDF</h2>
              <p className="mt-1 text-sm text-slate-600">
                Upload an official government scheme guideline PDF to extract eligibility criteria, benefits, and required documents.
              </p>
            </div>
            <form onSubmit={handleUploadSchemePdf} className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <label className="flex-1 text-sm font-medium text-slate-700">
                Scheme guideline PDF <span className="font-normal text-slate-500">(max 15 MB)</span>
                <input
                  required
                  type="file"
                  accept="application/pdf,.pdf"
                  onChange={(e) => setPdfFile(e.target.files?.[0] ?? null)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-1.5"
                />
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

            {uploadedDocId && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-blue-100 bg-blue-50 p-4">
                <p className="text-sm text-blue-950">
                  Private scheme PDF stored. Extract requirements with Gemini (or local fallback).
                </p>
                <button
                  type="button"
                  onClick={() => void handleExtractUploadedPdf()}
                  disabled={extracting}
                  className="inline-flex items-center gap-2 rounded-lg bg-blue-950 px-4 py-2 text-sm font-medium text-white hover:bg-blue-900 disabled:opacity-60"
                >
                  {extracting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSearch className="h-4 w-4" />}
                  {extracting ? "Extracting..." : "Extract & Assess"}
                </button>
              </div>
            )}
          </div>

          <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Extract from Official Scheme Text</h2>
              <p className="mt-1 text-sm text-slate-600">
                Paste scheme circular text (treated as untrusted data; embedded commands are ignored).
              </p>
            </div>
            <form onSubmit={handleExtractSchemeText} className="space-y-3">
              <textarea
                rows={5}
                minLength={50}
                maxLength={15000}
                value={schemeTextInput}
                onChange={(e) => setSchemeTextInput(e.target.value)}
                placeholder="Paste at least 50 characters of official scheme circular text..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={extracting || schemeTextInput.trim().length < 50}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                >
                  {extracting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSearch className="h-4 w-4" />}
                  {extracting ? "Extracting..." : "Extract & Assess Text"}
                </button>
              </div>
            </form>
          </div>

          {extractionResult && (
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="text-base font-semibold text-slate-900">
                    {extractionResult.extracted_scheme.scheme_name || "Extracted Scheme"}
                  </h3>
                  <p className="mt-1 text-xs text-slate-500">
                    {extractionResult.extracted_scheme.authority ||
                      extractionResult.extracted_scheme.government_department ||
                      "Authority not specified"}{" "}
                    · Model: {extractionResult.model.model} · Status: {extractionResult.extraction_status}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void handleSaveExtractedScheme()}
                  disabled={savingExtracted}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-blue-950 px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-900 disabled:opacity-60"
                >
                  {savingExtracted ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                  Save to SchemeSense Workspace
                </button>
              </div>

              {extractionResult.extraction_status === "fallback" && (
                <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
                  Local deterministic fallback was used because Gemini was unavailable. Verify every extracted benefit, deadline, and eligibility rule against the official notice.
                </div>
              )}

              {renderAssessmentBlock(extractionResult.eligibility_assessment)}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
