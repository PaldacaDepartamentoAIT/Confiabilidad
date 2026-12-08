import type { FlowOutcome, FlowStatus } from "../flows/flowHelpers";
import type { ApiClient, ApiResult } from "./client";

export type PasswordResetStarted = { public_id: string; message: string };

export function requestPasswordReset(
  client: ApiClient,
  email: string,
): Promise<ApiResult<PasswordResetStarted>> {
  return client.post("password-reset", { email });
}

export function fetchPasswordResetStatus(
  client: ApiClient,
  publicId: string,
): Promise<ApiResult<FlowStatus>> {
  return client.post("password-reset/status", { public_id: publicId });
}

export function verifyPasswordResetCode(
  client: ApiClient,
  publicId: string,
  code: string,
): Promise<ApiResult<FlowOutcome>> {
  return client.post("password-reset/verify", { public_id: publicId, code });
}

export function resendPasswordResetCode(
  client: ApiClient,
  publicId: string,
): Promise<ApiResult<FlowOutcome>> {
  return client.post("password-reset/resend", { public_id: publicId });
}

export function completePasswordReset(
  client: ApiClient,
  publicId: string,
  code: string,
  password: string,
): Promise<ApiResult<FlowOutcome>> {
  return client.post("password-reset/complete", { public_id: publicId, code, password });
}
