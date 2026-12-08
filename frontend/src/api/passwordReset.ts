import type { FlowOutcome, FlowStatus } from "../flows/flowHelpers";
import type { ApiClient, ApiResult } from "./client";

export type PasswordResetStarted = { public_id: string; message: string };
type ApiRes<T> = Promise<ApiResult<T>>;

export const requestPasswordReset = (
  client: ApiClient,
  email: string,
): ApiRes<PasswordResetStarted> => client.post("password-reset", { email });

export const fetchPasswordResetStatus = (client: ApiClient, publicId: string): ApiRes<FlowStatus> =>
  client.post("password-reset/status", { public_id: publicId });

export const verifyPasswordResetCode = (
  client: ApiClient,
  publicId: string,
  code: string,
): ApiRes<FlowOutcome> => client.post("password-reset/verify", { public_id: publicId, code });

export const resendPasswordResetCode = (client: ApiClient, publicId: string): ApiRes<FlowOutcome> =>
  client.post("password-reset/resend", { public_id: publicId });

export const completePasswordReset = (
  client: ApiClient,
  publicId: string,
  code: string,
  password: string,
): ApiRes<FlowOutcome> =>
  client.post("password-reset/complete", { public_id: publicId, code, password });
