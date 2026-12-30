import { useEffect, useId, useRef, useState } from "react";
import type { ParseKeys } from "i18next";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";

import type { ApiClient, TermsStatus } from "../api/client";
import { inviteMember } from "../api/companies";
import { Button } from "../components/Button";
import "../components/ConfirmDialog.css";
import { FormMessage } from "../components/FormMessage";
import { TextField } from "../components/fields/TextField";
import { useFormValidation, type FieldError } from "../forms/useFormValidation";
import { IconX } from "../icons";
import { translateFieldErrors } from "../registration/serverErrors";
import { useCountdown } from "../registration/useCountdown";
import { email, required } from "../showcase/validators";

const FIELDS = { email: [required, email] };

export type InviteMemberModalProps = {
  open: boolean;
  companyId: number;
  client: ApiClient;
  onClose: () => void;
  onSuccess: () => void;
  onUnauthenticated: () => void;
  onTermsRequired: (status: TermsStatus) => void;
};

function InviteMemberForm({
  companyId,
  client,
  onClose,
  onSuccess,
  onUnauthenticated,
  onTermsRequired,
}: Omit<InviteMemberModalProps, "open">) {
  const { t } = useTranslation();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const hintId = useId();
  const [processing, setProcessing] = useState(false);
  const [serverEmailError, setServerEmailError] = useState<string | null>(null);
  const [generalError, setGeneralError] = useState<ParseKeys | null>(null);
  const wait = useCountdown();
  const { allErrors, onBlur, handleSubmit, showResult, formRef, messageRef } = useFormValidation(
    FIELDS,
    { processing },
  );

  useEffect(() => {
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (dialogRef.current && !dialogRef.current.open) dialogRef.current.showModal();
    return () => {
      if (opener?.isConnected) opener.focus();
    };
  }, []);

  async function send(values: Record<"email", string>) {
    setServerEmailError(null);
    setGeneralError(null);
    setProcessing(true);
    const result = await inviteMember(client, companyId, values.email.trim());
    setProcessing(false);
    if (result.kind === "ok") return onSuccess();
    if (result.kind === "unauthenticated") return onUnauthenticated();
    if (result.kind === "termsRequired") return onTermsRequired(result.termsStatus);
    if (result.kind === "rateLimited") return wait.start(result.retryAfter);
    if (result.kind === "fieldErrors") {
      if (result.errors.email?.includes("already_member")) {
        setServerEmailError(t("companies.inviteAlreadyMember"));
      } else {
        showResult({ fieldErrors: translateFieldErrors(result.errors) });
      }
      return;
    }
    if (result.kind === "refused") {
      setGeneralError(
        result.code === "company_owner_required"
          ? "companies.inviteOwnerRequired"
          : "companies.inviteSendError",
      );
      return;
    }
    setGeneralError(
      result.kind === "networkError" ? "validation.networkError" : "companies.inviteSendError",
    );
  }

  const errorText = (list: readonly FieldError[] | undefined) =>
    list?.map((err) => t(`validation.${err.key}`, err.params)).join(" ") || undefined;
  const emailError = serverEmailError ?? errorText(allErrors.email);

  return createPortal(
    <dialog
      ref={dialogRef}
      className="confirm-modal"
      aria-labelledby={titleId}
      aria-describedby={hintId}
      onCancel={(event) => {
        event.preventDefault();
        if (!processing) onClose();
      }}
      onClick={(event) => {
        if (!processing && event.target === event.currentTarget) onClose();
      }}
    >
      <div className="confirm-box">
        <div className="confirm-head">
          <h2 id={titleId} className="confirm-title">
            {t("companies.inviteModalTitle")}
          </h2>
          <button
            type="button"
            className="confirm-close"
            aria-label={t("button.close")}
            disabled={processing}
            onClick={onClose}
          >
            <IconX />
          </button>
        </div>
        <p id={hintId} className="confirm-message">
          {t("companies.inviteModalHint")}
        </p>
        {wait.remaining > 0 && (
          <p role="status">{t("validation.retryIn", { seconds: wait.remaining })}</p>
        )}
        {generalError && <FormMessage ref={messageRef} type="error" messageKey={generalError} />}
        <form
          ref={formRef}
          className="company-invite-form"
          noValidate
          onSubmit={handleSubmit((values) => void send(values))}
        >
          <TextField
            label={t("companies.inviteEmailLabel")}
            name="email"
            type="email"
            placeholder={t("companies.inviteEmailPlaceholder")}
            required
            error={emailError}
            onChange={() => {
              if (serverEmailError) setServerEmailError(null);
            }}
            onBlur={onBlur("email")}
          />
          <div className="confirm-actions">
            <Button type="button" variant="secondary" onClick={onClose} disabled={processing}>
              {t("companies.cancel")}
            </Button>
            <Button
              type="submit"
              variant="primary"
              processing={processing}
              disabled={wait.remaining > 0}
            >
              {t("companies.inviteSubmit")}
            </Button>
          </div>
        </form>
      </div>
    </dialog>,
    document.body,
  );
}

export function InviteMemberModal({ open, ...rest }: InviteMemberModalProps) {
  if (!open) return null;
  return <InviteMemberForm {...rest} />;
}
