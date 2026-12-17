import type { ApiClient, ApiResult } from "./client";

export type CompanyRole = "owner" | "admin" | "member";
export type CompanySummary = { id: number; name: string; role: CompanyRole };
export type CompanyMember = { name: string; email: string; role: CompanyRole };
export type CompanyDetail = {
  id: number;
  name: string;
  description: string;
  members: CompanyMember[];
};
export type CompanyCreatePayload = { name: string; description?: string };

export function listCompanies(
  client: ApiClient,
): Promise<ApiResult<{ companies: CompanySummary[] }>> {
  return client.get("companies");
}

export function getCompany(client: ApiClient, id: number): Promise<ApiResult<CompanyDetail>> {
  return client.get(`companies/${id}`);
}

export function createCompany(
  client: ApiClient,
  payload: CompanyCreatePayload,
): Promise<ApiResult<CompanyDetail>> {
  return client.post("companies", payload);
}
