import { apiClient } from "./api";
import type {
  BusinessProfile,
  BusinessProfileResponse,
  BusinessRegisterPayload,
  BusinessUpdatePayload,
} from "../types";

export async function registerBusiness(
  payload: BusinessRegisterPayload
): Promise<BusinessProfile> {
  const response = await apiClient.post<BusinessProfileResponse>(
    "/api/business/register",
    payload
  );
  return response.data.business;
}

export async function fetchMyBusiness(): Promise<BusinessProfile | null> {
  const response = await apiClient.get<BusinessProfileResponse | null>(
    "/api/business/me"
  );
  return response.data ? response.data.business : null;
}

export async function fetchBusinessById(
  businessId: string
): Promise<BusinessProfile> {
  const response = await apiClient.get<BusinessProfileResponse>(
    `/api/business/profile/${businessId}`
  );
  return response.data.business;
}

export async function updateBusinessProfile(
  businessId: string,
  payload: BusinessUpdatePayload
): Promise<BusinessProfile> {
  const response = await apiClient.put<BusinessProfileResponse>(
    `/api/business/profile/${businessId}`,
    payload
  );
  return response.data.business;
}

