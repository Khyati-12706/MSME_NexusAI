import axios from "axios";
import type { DatabaseHealthStatus, HealthStatus } from "../types";

export const TOKEN_STORAGE_KEY = "msme_nexus_token";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function getApiErrorMessage(
  error: unknown,
  fallback = "An unexpected error occurred."
): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as
      | { message?: string; detail?: string }
      | undefined;
    if (data?.message) return data.message;
    if (typeof data?.detail === "string") return data.detail;
    if (error.message) return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return fallback;
}

export async function fetchBackendHealth(): Promise<HealthStatus> {
  const response = await apiClient.get<HealthStatus>("/api/health");
  return response.data;
}

export async function fetchDatabaseHealth(): Promise<DatabaseHealthStatus> {
  const response = await apiClient.get<DatabaseHealthStatus>("/api/health/db");
  return response.data;
}
