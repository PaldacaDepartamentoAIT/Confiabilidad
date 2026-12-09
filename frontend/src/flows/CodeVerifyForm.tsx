import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { ParseKeys } from "i18next";

import type { ApiResult } from "../api/client";
import { Button } from "../components/Button";
import { FormMessage } from "../components/FormMessage";
import { CodeField } from "../components/fields/CodeField";
import { useFormValidation, type FieldError } from "../forms/useFormValidation";
import { translateCode } from "../registration/serverErrors";
import { useCountdown } from "../registration/useCountdown";
import { required, sixDigitCode } from "../showcase/validators";
import type { FlowOutcome, FlowStatus } from "./flowHelpers";

const CODE_FIELDS = { code: [required, sixDigitCode] };
const CODE_ERRORS = new Set(["wrong_code", "code_expired"]);

export type CodeVerifyFormProps = {
  publicId: string;
  initiallyLocked: boolean;
  verifyCode: (publicId: string, code: string) => Promise<ApiResult<FlowOutcome>>;
  fetchStatus: (publicId: string) => Promise<ApiResult<FlowStatus>>;
  codeLabel: string;
  submitLabel: string;
  lockedNotice: string;
  expiredMessageKey?: ParseKeys;
  expiredAction?: ReactNode;
  onSubmit?: () => void;
  onVerified: (code: string) => void;
  onNotFound: () => void;
  resendAction?: ReactNode;
};

export function CodeVerifyForm(props: CodeVerifyFormProps) {
  const {
    publicId,
    initiallyLocked,
    verifyCode,
    fetchStatus,
    codeLabel,
    submitLabel,
    lockedNotice,
    expiredMessageKey = "validation.registrationExpired",
    expiredAction,
    onSubmit,
    onVerified,
    onNotFound,
    resendAction,
  } = props;
  const { t } = useTranslation();
  const [processing, setProcessing] = useState(false);
  const [locked, setLocked] = useState(initiallyLocked);
  const [expired, setExpired] = useState(false);
  const wait = useCountdown();
  const { errors, onBlur, handleSubmit, showResult, message, formRef, messageRef } =
    useFormValidation(CODE_FIELDS, { processing });

  // El servidor responde `wrong_code` al intento que agota los cinco y `locked` solo después: el
  // estado dice si este ya bloqueó el código (RF-009, S-10). Consultarlo no cuenta para el límite.
  async function checkLock() {
    const current = await fetchStatus(publicId);
    if (current.kind === "ok" && current.data.locked) setLocked(true);
    else if (current.kind === "notFound") onNotFound();
  }

  async function send({ code }: { code: string }) {
    onSubmit?.();
    setExpired(false);
    setProcessing(true);
    const result = await verifyCode(publicId, code);
    setProcessing(false);
    if (result.kind === "ok") onVerified(code);
    else if (result.kind === "notFound") onNotFound();
    else if (result.kind === "rateLimited") wait.start(result.retryAfter);
    else if (result.kind === "refused" && result.code === "locked") setLocked(true);
    else if (result.kind === "refused" && CODE_ERRORS.has(result.code)) {
      showResult({ fieldErrors: { code: translateCode(result.code) } });
      if (result.code === "wrong_code") await checkLock();
    } else if (result.kind === "refused") {
      const messageKey: ParseKeys =
        result.code === "expired"
          ? expiredMessageKey
          : `validation.${translateCode(result.code).key}`;
      if (result.code === "expired") setExpired(true);
      showResult({ message: { type: "error", messageKey } });
    } else if (result.kind === "networkError") {
      showResult({ message: { type: "error", messageKey: "validation.networkError" } });
    } else showResult({ message: { type: "error", messageKey: "validation.serverError" } });
  }

  const errorText = (error: FieldError | undefined) =>
    error && t(`validation.${error.key}`, error.params);

  return (
    <>
      {locked && <p>{lockedNotice}</p>}
      {wait.remaining > 0 && (
        <p role="status">{t("validation.retryIn", { seconds: wait.remaining })}</p>
      )}
      {message && (
        <FormMessage ref={messageRef} type={message.type} messageKey={message.messageKey} />
      )}
      {expired && expiredAction}
      <form ref={formRef} noValidate onSubmit={handleSubmit((values) => void send(values))}>
        <CodeField
          label={codeLabel}
          name="code"
          required
          error={errorText(errors.code)}
          onBlur={onBlur("code")}
        />
        <div className="public-actions-row">
          {resendAction}
          <Button
            type="submit"
            keepFocusOnMouseDown
            processing={processing}
            disabled={locked || wait.remaining > 0}
          >
            {submitLabel}
          </Button>
        </div>
      </form>
    </>
  );
}
