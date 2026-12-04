import { apiClient } from "./api";
import type {
  CreateNotificationPayload,
  DashboardOverview,
  NotificationItem,
  NotificationListResponse,
  OrchestratorExecutePayload,
  OrchestratorExecuteResponse,
  ProviderStatus,
} from "../types";

export async function fetchDashboardOverview(): Promise<DashboardOverview> {
  const response = await apiClient.get<DashboardOverview>(
    "/api/dashboard/overview"
  );
  return response.data;
}

export async function fetchNotifications(
  businessId?: string
): Promise<NotificationListResponse> {
  const response = await apiClient.get<NotificationListResponse>(
    "/api/notifications",
    {
      params: businessId ? { business_id: businessId } : undefined,
    }
  );
  return response.data;
}

export async function createNotification(
  payload: CreateNotificationPayload
): Promise<NotificationItem> {
  const response = await apiClient.post<NotificationItem>(
    "/api/notifications",
    payload
  );
  return response.data;
}

export async function markNotificationAsRead(
  notificationId: string
): Promise<NotificationItem> {
  const response = await apiClient.patch<NotificationItem>(
    `/api/notifications/${notificationId}/read`
  );
  return response.data;
}

export async function executeOrchestratorQuery(
  payload: OrchestratorExecutePayload
): Promise<OrchestratorExecuteResponse> {
  const response = await apiClient.post<OrchestratorExecuteResponse>(
    "/api/orchestrator/execute",
    payload
  );
  return response.data;
}

export async function fetchLlmProviders(): Promise<ProviderStatus[]> {
  const response = await apiClient.get<ProviderStatus[]>(
    "/api/orchestrator/providers"
  );
  return response.data;
}

