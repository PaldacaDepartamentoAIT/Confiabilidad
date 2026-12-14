import type { ApiClient, ApiResult } from "./client";

export type CompanyRole = "owner" | "admin" | "member";
export type PropertyType = "string" | "int" | "float" | "email" | "link";
export type CompanySummary = { id: number; name: string; role: CompanyRole };
export type CompanyProperty = { id: number; name: string; type: PropertyType; value: string | number };
export type CompanyMember = { name: string; email: string; role: CompanyRole };
export type CompanyDetail = {
  id: number;
  name: string;
  properties: CompanyProperty[];
  members: CompanyMember[];
};
export type PropertyInput = { name: string; type: PropertyType; value: string | number };
export type CompanyCreatePayload = { name: string; properties?: PropertyInput[] };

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
