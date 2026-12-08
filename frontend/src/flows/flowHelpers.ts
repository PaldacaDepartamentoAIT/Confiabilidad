import type { TFunction } from "i18next";

import type { FieldError } from "../forms/useFormValidation";

export type FlowStatus = {
  code_expires_in: number;
  resend_in: number;
  resends_left: number;
  locked: boolean;
  expired: boolean;
};

export type FlowOutcome = { result: string };

export function hasCsrfCookie(): boolean {
  return document.cookie.split(";").some((part) => part.trim().startsWith("csrftoken="));
}

export function minutesAndSeconds(total: number): string {
  const seconds = String(total % 60).padStart(2, "0");
  return `${Math.floor(total / 60)}:${seconds}`;
}

export function fieldErrorText(
  list: readonly FieldError[] | undefined,
  t: TFunction,
): string | undefined {
  return list?.map((error) => t(`validation.${error.key}`, error.params)).join(" ") || undefined;
}
