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
export type InvitationSendResponse = { message: string };
export type InvitationCheckResponse = { valid: boolean };
export type InvitationAcceptResponse = {
  company_id: number;
  company_name: string;
  role: CompanyRole;
  already_member: boolean;
};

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

export function inviteMember(
  client: ApiClient,
  companyId: number,
  email: string,
): Promise<ApiResult<InvitationSendResponse>> {
  return client.post(`companies/${companyId}/invitations`, { email });
}

export function checkInvitation(
  client: ApiClient,
  token: string,
): Promise<ApiResult<InvitationCheckResponse>> {
  return client.post("companies/invitations/check", { token });
}

export function acceptInvitation(
  client: ApiClient,
  token: string,
): Promise<ApiResult<InvitationAcceptResponse>> {
  return client.post("companies/invitations/accept", { token });
}
