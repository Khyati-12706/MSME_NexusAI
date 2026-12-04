import { apiClient } from "../../services/api";

export interface SchemeCondition {
  label: string;
  condition: string;
  mandatory?: boolean | null;
  criterion_type?: string;
  expected_values?: string[];
  source_page?: number | null;
  source_quote?: string | null;
}

export interface SchemeRecord {
  id: string;
  business_id: string;
  scheme_code: string;
  scheme_name: string;
  authority: string;
  department: string;
  category: string;
  description: string;
  target_beneficiaries: string[];
  industry: string;
  business_size_requirements: string[];
  location_requirements: string;
  state: string | null;
  financial_conditions: string;
  required_registrations: string[];
  eligibility_conditions: SchemeCondition[];
  eligibility_status: string;
  benefits_summary: string;
  document_checklist: string[];
  application_procedure: string;
  application_deadline: string;
  application_deadline_date: string | null;
  official_source_url: string | null;
  last_verified_at: string | null;
  status: "current" | "closed" | "upcoming" | "unverified";
  source_type: "official" | "curated" | "user_upload" | "unverified";
  is_simulated: boolean;
  created_at: string;
}

export interface SchemeOverview {
  total_available: number;
  current_count: number;
  upcoming_count: number;
  closed_count: number;
  unverified_count: number;
}

export interface SchemeFilters {
  search?: string;
  category?: string;
  industry?: string;
  business_size?: string;
  status?: string;
}

export interface MatchedSchemeItem {
  scheme_name: string;
  authority: string;
  eligibility_status: string;
  benefits_summary: string;
  application_deadline: string;
  document_checklist: string[];
}

export interface SourcedSchemeItem {
  value: string;
  source_page: number | null;
  source_quote: string | null;
}

export interface ExtractedScheme {
  scheme_name: string | null;
  scheme_code: string | null;
  government_department: string | null;
  authority: string | null;
  category: string | null;
  description: string | null;
  beneficiary_categories: string[];
  industry_restrictions: string[];
  business_size_requirements: string[];
  location_requirements: string | null;
  registration_requirements: SourcedSchemeItem[];
  financial_requirements: SourcedSchemeItem | null;
  benefits: SourcedSchemeItem[];
  required_documents: SourcedSchemeItem[];
  eligibility_conditions: SchemeCondition[];
  application_process: string[];
  important_dates: SourcedSchemeItem[];
  application_deadline: string | null;
  official_source_url: string | null;
  extraction_confidence: number | null;
}

export interface SchemeMatchFactor {
  name: string;
  weight: number;
  status: "match" | "no_match" | "unknown";
  points: number;
  explanation: string;
}

export interface SchemeCriterionResult {
  requirement: string;
  condition: string;
  mandatory: boolean | null;
  status: "met" | "not_met" | "unknown";
  source_page: number | null;
  source_quote: string | null;
  business_value: string | null;
  explanation: string;
  recommended_next_step: string | null;
}

export interface SchemeMissingDocumentItem {
  document_name: string;
  info_available: boolean;
  uploaded_in_vault: boolean;
  matched_source: string | null;
  what_business_must_provide: string;
  manual_verification_required: boolean;
  source_page: number | null;
}

export interface SchemeEligibilityAssessment {
  eligibility_status: string;
  match_score: number;
  score_coverage: number;
  mandatory_passed: boolean;
  factors: SchemeMatchFactor[];
  criteria: SchemeCriterionResult[];
  missing_information: string[];
  missing_documents: SchemeMissingDocumentItem[];
  recommendation_reasons: string[];
  match_explanation: string;
  disclaimer: string;
}

export interface SchemeExtractionResponse {
  document_id: string | null;
  source: string;
  extraction_status: "completed" | "fallback";
  extracted_scheme: ExtractedScheme;
  eligibility_assessment: SchemeEligibilityAssessment;
  model: {
    provider: string;
    model: string;
    latency_ms: number;
    usage: Record<string, unknown>;
    fallback_reason?: string;
  };
}

export interface SchemeRecommendationEntry {
  scheme: SchemeRecord;
  eligibility_assessment: SchemeEligibilityAssessment;
}

export interface SchemeApplicationChecklistItem {
  id: string;
  title: string;
  category: "eligibility" | "documents" | "registration" | "submission" | "verification";
  status: "Not Started" | "In Progress" | "Completed" | "Needs Verification";
  mandatory: boolean;
  source_page: number | null;
  source_quote: string | null;
  notes: string;
}

export interface SchemeApplicationDocumentItem {
  id: string;
  document_name: string;
  status: "Not Started" | "In Progress" | "Completed" | "Needs Verification";
  availability_status: "available_in_profile" | "uploaded_in_vault" | "missing_or_unverified";
  matched_source: string | null;
  source_page: number | null;
  what_business_must_provide: string;
}

export interface SchemeApplicationWorkspace {
  id: string;
  business_id: string;
  scheme_id: string;
  document_id: string | null;
  is_saved: boolean;
  application_status: "watching" | "preparing" | "ready_for_review" | "submitted_offline" | "archived";
  application_checklist: SchemeApplicationChecklistItem[];
  required_documents_checklist: SchemeApplicationDocumentItem[];
  progress_percent: number;
  target_submission_date: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface SchemeApplicationEntry {
  workspace: SchemeApplicationWorkspace;
  scheme: SchemeRecord;
}

export interface SchemeDeadlineEntry {
  scheme_id: string;
  scheme_name: string;
  official_source_url: string | null;
  application_deadline_date: string | null;
  application_deadline_raw: string;
  days_remaining: number | null;
  deadline_status: "unscheduled" | "scheduled" | "upcoming" | "critical" | "overdue";
  application_status: string;
  progress_percent: number;
  is_saved: boolean;
}

export async function fetchSchemes(businessId: string, filters: SchemeFilters = {}) {
  const response = await apiClient.get("/api/schemes", {
    params: { business_id: businessId, ...filters },
  });
  return response.data.result as {
    schemes: SchemeRecord[];
    total: number;
    limit: number;
    offset: number;
    overview: SchemeOverview;
  };
}

export async function importCuratedSchemes(businessId: string) {
  const response = await apiClient.post("/api/schemes/import-curated", null, {
    params: { business_id: businessId },
  });
  return response.data.result as {
    imported: number;
    skipped_existing: number;
    schemes: SchemeRecord[];
    dataset_label: string;
  };
}

export async function fetchSchemeDetails(businessId: string, schemeId: string) {
  const response = await apiClient.get(`/api/schemes/${schemeId}`, {
    params: { business_id: businessId },
  });
  return response.data.result.scheme as SchemeRecord;
}

export async function fetchSchemeEligibility(businessId: string, schemeId: string) {
  const response = await apiClient.get(`/api/schemes/${schemeId}/eligibility`, {
    params: { business_id: businessId },
  });
  return response.data.result as {
    scheme: SchemeRecord;
    eligibility_assessment: SchemeEligibilityAssessment;
  };
}

export async function fetchSchemeRecommendations(businessId: string) {
  const response = await apiClient.get("/api/schemes/recommendations", {
    params: { business_id: businessId },
  });
  return response.data.result as {
    recommendations: SchemeRecommendationEntry[];
    total: number;
    potentially_eligible_count: number;
    disclaimer: string;
  };
}

export async function uploadSchemePdf(businessId: string, file: File, schemeId?: string) {
  const payload = new FormData();
  payload.append("business_id", businessId);
  payload.append("file", file);
  if (schemeId) payload.append("scheme_id", schemeId);

  const response = await apiClient.post("/api/schemes/upload", payload, {
    headers: { "Content-Type": undefined },
  });
  return response.data.result as {
    document_id: string;
    file_name: string;
    extraction_status: string;
  };
}

export async function extractSchemeDocument(businessId: string, documentId: string) {
  const response = await apiClient.post(
    "/api/schemes/extract",
    { business_id: businessId, document_id: documentId },
    { timeout: 120000 },
  );
  return response.data.result as SchemeExtractionResponse;
}

export async function extractSchemeText(businessId: string, schemeText: string) {
  const response = await apiClient.post(
    "/api/schemes/extract",
    { business_id: businessId, scheme_text: schemeText },
    { timeout: 120000 },
  );
  return response.data.result as SchemeExtractionResponse;
}

export async function saveExtractedScheme(
  businessId: string,
  extractedScheme: ExtractedScheme,
  documentId?: string | null,
) {
  const response = await apiClient.post("/api/schemes/save-extracted", {
    business_id: businessId,
    document_id: documentId || null,
    extracted_scheme: extractedScheme,
  });
  return response.data.result as {
    scheme: SchemeRecord;
    eligibility_assessment: SchemeEligibilityAssessment;
  };
}

export async function matchSchemesQuery(businessId: string, query: string) {
  const response = await apiClient.post("/api/schemes/match", {
    business_id: businessId,
    query,
  });
  return response.data.result as {
    matched_schemes: MatchedSchemeItem[];
    total_matched: number;
    model_provider: string;
    ai_source: string;
  };
}

export async function createSchemeApplicationWorkspace(businessId: string, schemeId: string) {
  const response = await apiClient.post(
    `/api/schemes/${schemeId}/application-workspace`,
    null,
    { params: { business_id: businessId } },
  );
  return response.data.result as {
    scheme: SchemeRecord;
    workspace: SchemeApplicationWorkspace;
    eligibility_assessment: SchemeEligibilityAssessment;
  };
}

export async function updateSchemeApplicationWorkspace(
  businessId: string,
  schemeId: string,
  payload: {
    is_saved?: boolean;
    application_status?: SchemeApplicationWorkspace["application_status"];
    application_checklist?: SchemeApplicationChecklistItem[];
    required_documents_checklist?: SchemeApplicationDocumentItem[];
    target_submission_date?: string | null;
    notes?: string;
  },
) {
  const response = await apiClient.put(
    `/api/schemes/${schemeId}/application-workspace`,
    { business_id: businessId, ...payload },
  );
  return response.data.result as {
    scheme: SchemeRecord;
    workspace: SchemeApplicationWorkspace;
  };
}

export async function fetchSchemeApplications(businessId: string) {
  const response = await apiClient.get("/api/schemes/applications", {
    params: { business_id: businessId },
  });
  return response.data.result as {
    applications: SchemeApplicationEntry[];
    total: number;
    submitted_count: number;
  };
}

export async function fetchSchemeDeadlines(businessId: string) {
  const response = await apiClient.get("/api/schemes/deadlines", {
    params: { business_id: businessId },
  });
  return response.data.result as {
    deadlines: SchemeDeadlineEntry[];
    total: number;
    scheduled_count: number;
    unscheduled_count: number;
  };
}

export async function refreshSchemeDeadlineNotifications(businessId: string) {
  const response = await apiClient.post(
    "/api/schemes/deadlines/refresh-notifications",
    null,
    { params: { business_id: businessId } },
  );
  return response.data.result as {
    notifications_created: number;
    notifications: Array<Record<string, unknown>>;
  };
}
