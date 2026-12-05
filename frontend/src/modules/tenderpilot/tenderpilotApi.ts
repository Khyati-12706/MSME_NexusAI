import { apiClient } from "../../services/api";

export interface TenderRecord {
  id: string;
  business_id: string;
  tender_reference: string;
  title: string;
  issuing_authority: string;
  department: string;
  location: string;
  state: string | null;
  industry: string;
  category: string;
  estimated_value: number | null;
  publication_date: string | null;
  submission_deadline: string;
  submission_deadline_date: string | null;
  source_url: string | null;
  source_type: "official" | "demo" | "user_upload" | "unverified";
  status: "open" | "closed" | "cancelled" | "unknown";
  description: string;
  is_simulated: boolean;
  created_at: string;
}

export interface TenderFilters {
  search?: string;
  industry?: string;
  state?: string;
  status?: string;
}

export interface TenderDocumentUpload {
  document_id: string;
  business_id: string;
  tender_id: string | null;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  storage_bucket: string;
  extraction_status: "not_started";
}

export interface ExtractedTender {
  tender_title: string | null;
  reference_number: string | null;
  issuing_organisation: string | null;
  department: string | null;
  location: string | null;
  industry: string | null;
  scope_of_work: { value: string; source_page: number | null; source_quote: string | null } | null;
  product_specifications: { value: string; source_page: number | null; source_quote: string | null }[];
  raw_material_requirements: { value: string; source_page: number | null; source_quote: string | null }[];
  technical_requirements: { value: string; source_page: number | null; source_quote: string | null }[];
  minimum_turnover: { value: string; source_page: number | null; source_quote: string | null } | null;
  previous_experience: { value: string; source_page: number | null; source_quote: string | null } | null;
  certifications: { value: string; source_page: number | null; source_quote: string | null }[];
  required_documents: { value: string; source_page: number | null; source_quote: string | null }[];
  submission_deadline: string | null;
  requirements: {
    requirement_type: string;
    label: string;
    condition: string;
    mandatory: boolean | null;
    expected_values: string[];
    source_page: number | null;
    source_quote: string | null;
  }[];
  extraction_confidence: number | null;
}

export interface EligibilityAssessment {
  eligibility_status: string;
  match_score: number;
  score_coverage: number;
  factors: { name: string; weight: number; status: string; points: number; explanation: string }[];
  criteria: {
    requirement: string;
    condition: string;
    mandatory: boolean | null;
    status: "met" | "not_met" | "unknown";
    source_page: number | null;
    source_quote: string | null;
    business_value: string | null;
    explanation: string;
    recommended_next_step: string | null;
  }[];
  disclaimer: string;
}

export interface TenderExtractionResponse {
  document_id: string | null;
  source: string;
  extraction_status: "completed" | "fallback";
  extracted_tender: ExtractedTender;
  eligibility_assessment: EligibilityAssessment;
  model: {
    provider: string;
    model: string;
    latency_ms: number;
    usage: Record<string, unknown>;
    extraction_status?: "completed" | "fallback";
    fallback_reason?: string;
  };
}

export type BidChecklistStatus =
  | "Not Started"
  | "In Progress"
  | "Completed"
  | "Needs Verification";

export type BidWorkspaceStatus =
  | "watching"
  | "preparing"
  | "ready_for_review"
  | "submitted_offline"
  | "archived";

export interface BidChecklistItem {
  id: string;
  title: string;
  category: "eligibility" | "technical" | "commercial" | "administrative" | "compliance";
  status: BidChecklistStatus;
  mandatory: boolean | null;
  source_page: number | null;
  source_quote: string | null;
  notes: string;
}

export interface RequiredDocumentChecklistItem {
  id: string;
  document_name: string;
  status: BidChecklistStatus;
  availability_status: "available_in_profile" | "uploaded_in_vault" | "missing_or_unverified";
  matched_source: string | null;
  source_page: number | null;
  source_quote: string | null;
  notes: string;
}

export interface MissingDocumentFinding {
  document_name: string;
  reason: string;
  source_page: number | null;
  recommended_action: string;
}

export interface BidOutlineSection {
  heading: string;
  guidance: string;
  draft_points: string[];
  needs_verification: string[];
}

export interface BidDocumentOutline {
  outline_type: "technical" | "administrative";
  title: string;
  draft_notice: string;
  sections: BidOutlineSection[];
  edited_notes: string;
}

export interface BidWorkspaceRecord {
  id?: string;
  business_id: string;
  tender_id: string;
  document_id: string | null;
  is_saved: boolean;
  bid_status: BidWorkspaceStatus;
  preparation_checklist: BidChecklistItem[];
  required_documents_checklist: RequiredDocumentChecklistItem[];
  missing_documents: MissingDocumentFinding[];
  technical_outline: BidDocumentOutline;
  administrative_outline: BidDocumentOutline;
  notes: string;
  updated_at?: string;
}

export interface DeadlineTrackerEntry {
  tender_id: string;
  tender_reference: string;
  title: string;
  issuing_authority: string;
  is_simulated: boolean;
  status: string;
  submission_deadline_date: string | null;
  submission_deadline_raw: string;
  days_remaining: number | null;
  urgency: "overdue" | "due_soon" | "upcoming" | "unscheduled";
  is_saved: boolean;
  bid_status: BidWorkspaceStatus | null;
}

export interface BidWorkspaceBundle {
  workspace: BidWorkspaceRecord;
  tender: TenderRecord;
  deadline: DeadlineTrackerEntry;
  missing_document_count: number;
  no_auto_submit_notice: string;
}

export interface OpportunityExecutionPlan {
  tender: {
    tender_id: string;
    title: string;
    reference: string | null;
    deadline: string | null;
    source_url: string | null;
    source_type: string | null;
  };
  participation_check: {
    status: string;
    partner_search_allowed: boolean;
    message: string;
  };
  partner_readiness: {
    status: string;
    matches: Array<Record<string, unknown>>;
    message: string;
  };
  supply_readiness: {
    status: string;
    materials: Array<Record<string, unknown>>;
    message: string;
  };
  scheme_support: {
    status: string;
    recommendations: Array<Record<string, unknown>>;
    total_checked: number;
    disclaimer: string;
  };
  plan_steps: string[];
  disclaimer: string;
}

export interface SavedTenderSummary {
  tender: TenderRecord;
  workspace_id: string;
  bid_status: BidWorkspaceStatus;
  is_saved: boolean;
  preparation_total: number;
  preparation_completed: number;
  missing_document_count: number;
  deadline: DeadlineTrackerEntry;
  updated_at?: string;
}

export async function fetchTenders(businessId: string, filters: TenderFilters = {}) {
  const response = await apiClient.get("/api/tenders", {
    params: { business_id: businessId, ...filters },
  });
  return response.data.result as {
    tenders: TenderRecord[];
    total: number;
    limit: number;
    offset: number;
  };
}

export async function importDemoTenders(businessId: string) {
  const response = await apiClient.post("/api/tenders/import-demo", null, {
    params: { business_id: businessId },
  });
  return response.data.result as {
    imported: number;
    skipped_existing: number;
    tenders: TenderRecord[];
    dataset_label: string;
  };
}

export async function uploadTenderPdf(
  businessId: string,
  file: File,
  tenderId?: string,
) {
  const payload = new FormData();
  payload.append("business_id", businessId);
  payload.append("file", file);
  if (tenderId) payload.append("tender_id", tenderId);

  const response = await apiClient.post("/api/tenders/upload", payload, {
    // Override the shared JSON default so the browser adds the multipart boundary.
    headers: { "Content-Type": undefined },
  });
  return response.data.result as TenderDocumentUpload;
}

export async function extractTenderDocument(
  businessId: string,
  documentId: string,
) {
  const response = await apiClient.post(
    "/api/tenders/extract",
    {
      business_id: businessId,
      document_id: documentId,
    },
    { timeout: 120000 },
  );
  return response.data.result as TenderExtractionResponse;
}

export async function extractTenderText(businessId: string, tenderText: string) {
  const response = await apiClient.post(
    "/api/tenders/extract",
    {
      business_id: businessId,
      tender_text: tenderText,
    },
    { timeout: 120000 },
  );
  return response.data.result as TenderExtractionResponse;
}

export async function fetchSavedTenders(businessId: string) {
  const response = await apiClient.get("/api/tenders/saved", {
    params: { business_id: businessId },
  });
  return response.data.result as {
    saved_tenders: SavedTenderSummary[];
    total: number;
  };
}

export async function fetchTenderDeadlines(businessId: string, savedOnly = false) {
  const response = await apiClient.get("/api/tenders/deadlines", {
    params: { business_id: businessId, saved_only: savedOnly },
  });
  return response.data.result as {
    deadlines: DeadlineTrackerEntry[];
    scheduled_count: number;
    unscheduled_count: number;
  };
}

export async function saveExtractedTender(
  businessId: string,
  extractedTender: ExtractedTender,
  documentId?: string | null,
  isSaved = true,
) {
  const response = await apiClient.post("/api/tenders/save-extracted", {
    business_id: businessId,
    document_id: documentId || null,
    extracted_tender: extractedTender,
    is_saved: isSaved,
  });
  return response.data.result as BidWorkspaceBundle;
}

export async function fetchBidWorkspace(
  businessId: string,
  tenderId: string,
  documentId?: string,
) {
  const response = await apiClient.get(`/api/tenders/${tenderId}/bid-workspace`, {
    params: { business_id: businessId, document_id: documentId },
  });
  return response.data.result as BidWorkspaceBundle;
}

export async function updateBidWorkspace(
  businessId: string,
  tenderId: string,
  payload: {
    document_id?: string | null;
    is_saved?: boolean;
    bid_status?: BidWorkspaceStatus;
    preparation_checklist?: BidChecklistItem[];
    required_documents_checklist?: RequiredDocumentChecklistItem[];
    technical_outline?: BidDocumentOutline;
    administrative_outline?: BidDocumentOutline;
    notes?: string;
  },
) {
  const response = await apiClient.put(`/api/tenders/${tenderId}/bid-workspace`, {
    business_id: businessId,
    ...payload,
  });
  return response.data.result as BidWorkspaceBundle;
}

export async function refreshBidWorkspace(
  businessId: string,
  tenderId: string,
  documentId?: string,
) {
  const response = await apiClient.post(
    `/api/tenders/${tenderId}/bid-workspace/refresh`,
    null,
    { params: { business_id: businessId, document_id: documentId } },
  );
  return response.data.result as BidWorkspaceBundle;
}

export async function fetchOpportunityPlan(
  businessId: string,
  tenderId: string,
  materialNames: string[] = [],
) {
  const response = await apiClient.post("/api/orchestrator/opportunity-plan", {
    business_id: businessId,
    tender_id: tenderId,
    material_names: materialNames,
  });
  return response.data.result as OpportunityExecutionPlan;
}

export async function refreshTenderDeadlineNotifications(businessId: string) {
  const response = await apiClient.post(
    "/api/tenders/deadlines/refresh-notifications",
    null,
    { params: { business_id: businessId } },
  );
  return response.data.result as { notifications_attempted: number };
}
