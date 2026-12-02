export type Role = "administrator" | "finance_employee" | "regular_employee";
export type DatasetType = "sales" | "purchases" | "sales_returns" | "purchase_returns";

export interface User {
  id: number;
  username: string;
  role: Role;
  is_active: boolean;
}

export interface ImportBatch {
  id: number;
  source_filename: string;
  dataset_type: DatasetType;
  status: "pending_review" | "approved" | "rejected";
  uploaded_by: string;
  approved_by: string | null;
  uploaded_at: string;
  approved_at: string | null;
  row_count: number;
  inserted_count: number;
  duplicate_count: number;
  excluded_count: number;
  column_mapping: Record<string, string>;
  validation_errors: Array<Record<string, unknown>>;
}

export interface DashboardData {
  sales_total: string;
  net_sales: string;
  purchases_total: string;
  sales_returns_total: string;
  purchase_returns_total: string;
  approved_import_count: number;
  pending_import_count: number;
  monthly_sales: Array<{ month: string; amount: string }>;
  unavailable_metrics: string[];
  period_start: string;
  period_end: string;
}

const API_BASE = import.meta.env.VITE_API_URL || "/api";

async function request<T>(path: string, token: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.headers || {}),
      Authorization: `Bearer ${token}`,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    const message = typeof detail === "string" ? detail : JSON.stringify(detail || `HTTP ${response.status}`);
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export async function login(username: string, password: string): Promise<string> {
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username, password }),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail || "Unable to sign in");
  }
  const result = (await response.json()) as { access_token: string };
  return result.access_token;
}

export const getMe = (token: string) => request<User>("/auth/me", token);
export const getImports = (token: string) => request<ImportBatch[]>("/imports", token);

export function getDashboard(token: string, start: string, end: string) {
  const query = new URLSearchParams({ start_date: start, end_date: end });
  return request<DashboardData>(`/dashboard/summary?${query}`, token);
}

export function uploadImport(token: string, datasetType: DatasetType, file: File) {
  const form = new FormData();
  form.append("file", file);
  return request<ImportBatch>(`/imports?dataset_type=${datasetType}`, token, {
    method: "POST",
    body: form,
  });
}

export function approveImport(token: string, id: number) {
  return request<ImportBatch>(`/imports/${id}/approve`, token, { method: "POST" });
}
