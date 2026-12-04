export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  environment: string;
  supabase_configured: boolean;
  timestamp: string;
}

export interface DatabaseHealthStatus {
  status: string;
  configured: boolean;
  reachable: boolean;
  detail: string;
  timestamp: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  created_at?: string | null;
}

export interface AuthResponse {
  success: boolean;
  access_token?: string | null;
  refresh_token?: string | null;
  token_type: string;
  email_confirmation_required: boolean;
  user: UserProfile;
  message: string;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface BusinessCapabilities {
  id?: string | null;
  business_id?: string | null;
  products: string[];
  services: string[];
  production_capacity: string;
  machinery: string[];
  raw_materials: string[];
  created_at?: string | null;
}

export interface BusinessRegisterPayload {
  business_name: string;
  owner_name: string;
  email: string;
  phone: string;
  registration_type: string;
  udyam_number?: string | null;
  industry: string;
  category: string;
  business_size: string;
  location: string;
  state: string;
  district: string;
  description: string;
  capabilities: BusinessCapabilities;
}

export type BusinessUpdatePayload = Partial<BusinessRegisterPayload>;

export interface BusinessProfile {
  id: string;
  owner_id: string;
  business_name: string;
  owner_name: string;
  email: string;
  phone: string;
  registration_type: string;
  udyam_number?: string | null;
  industry: string;
  category: string;
  business_size: string;
  location: string;
  state: string;
  district: string;
  description: string;
  capabilities: BusinessCapabilities;
  completion_percentage: number;
  missing_fields: string[];
  created_at?: string | null;
  updated_at?: string | null;
}

export interface BusinessProfileResponse {
  success: boolean;
  business: BusinessProfile;
  message: string;
}

export interface NotificationItem {
  id: string;
  business_id: string;
  title: string;
  message: string;
  notification_type: "info" | "success" | "warning" | "alert" | string;
  source_module: string;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  success: boolean;
  business_id?: string | null;
  unread_count: number;
  notifications: NotificationItem[];
  message: string;
}

export interface CreateNotificationPayload {
  business_id: string;
  title: string;
  message: string;
  notification_type: "info" | "success" | "warning" | "alert";
  source_module?: string;
}

export interface DashboardMetricCard {
  key: string;
  label: string;
  value: number;
  module: string;
  status: string;
  is_demo: boolean;
  note: string;
}

export interface QuickActionItem {
  label: string;
  description: string;
  route: string;
}

export interface DashboardOverview {
  success: boolean;
  has_business: boolean;
  profile_completion: number;
  missing_fields: string[];
  business: BusinessProfile | null;
  metrics: DashboardMetricCard[];
  recent_notifications: NotificationItem[];
  unread_notifications_count: number;
  quick_actions: QuickActionItem[];
  message: string;
}

export interface OrchestratorExecutePayload {
  business_id: string;
  user_query: string;
  task_type?: string;
  context?: Record<string, unknown>;
}

export interface OrchestratorExecuteResponse {
  success: boolean;
  business_id: string;
  routed_module: string;
  assigned_provider: string;
  routing_method: string;
  routing_reason: string;
  module_connected: boolean;
  expected_endpoint?: string | null;
  status: string;
  result: Record<string, unknown>;
  message: string;
}

export interface ProviderStatus {
  provider: "openrouter" | "groq" | "gemini";
  configured: boolean;
  model: string;
  role: string;
}

