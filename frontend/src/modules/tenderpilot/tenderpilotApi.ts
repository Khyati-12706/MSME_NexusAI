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
  extracted_tender: ExtractedTender;
  eligibility_assessment: EligibilityAssessment;
  model: { provider: string; model: string; latency_ms: number; usage: Record<string, unknown> };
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
