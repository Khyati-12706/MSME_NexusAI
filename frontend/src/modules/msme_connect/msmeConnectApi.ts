import { apiClient } from "../../services/api";

export interface PublicBusinessCard {
  business_id: string;
  business_name: string;
  industry: string;
  category: string;
  location: string;
  state: string;
  district: string;
  products: string[];
  services: string[];
  production_capacity: string;
  machinery: string[];
  match_score?: number;
  match_explanation?: string;
  ai_summary?: string;
}

export interface CollaborationRequestItem {
  id: string;
  creator_business_id: string;
  opportunity_title: string;
  description: string;
  required_capabilities: string[];
  status: string;
  created_at: string;
}

export interface WorkspaceItem {
  id: string;
  collaboration_request_id: string;
  workspace_name: string;
  status: string;
  created_at: string;
}

export async function discoverBusinesses(
  businessId: string,
  filters?: { industry?: string; location?: string; capability?: string }
) {
  const res = await apiClient.get("/api/msme/discover", {
    params: { business_id: businessId, ...filters },
  });
  return res.data.result.businesses as PublicBusinessCard[];
}

export async function matchBusinesses(payload: {
  business_id: string;
  match_type: "supplier" | "buyer" | "collaboration";
  query: string;
  limit?: number;
}) {
  const res = await apiClient.post("/api/msme/match", payload);
  return res.data.result as {
    matches: PublicBusinessCard[];
    total_matches: number;
    ai_source: string;
  };
}

export async function fetchCollaborations(businessId: string) {
  const res = await apiClient.get("/api/msme/collaboration", {
    params: { business_id: businessId },
  });
  return res.data.result.collaborations as CollaborationRequestItem[];
}

export async function createCollaboration(payload: {
  creator_business_id: string;
  opportunity_title: string;
  description: string;
  required_capabilities: string[];
}) {
  const res = await apiClient.post("/api/msme/collaboration", payload);
  return res.data.result.collaboration as CollaborationRequestItem;
}

export async function fetchWorkspaces(businessId: string) {
  const res = await apiClient.get("/api/msme/workspaces", {
    params: { business_id: businessId },
  });
  return res.data.result.workspaces as WorkspaceItem[];
}
