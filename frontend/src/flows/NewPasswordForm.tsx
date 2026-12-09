import { useId, useState } from "react";
import { useTranslation } from "react-i18next";

import type { ApiResult } from "../api/client";
import { Button } from "../components/Button";
import { FormMessage } from "../components/FormMessage";
import { PasswordField } from "../components/fields/PasswordField";
import { newPasswordRules } from "../forms/passwordRules";
import { useFormValidation } from "../forms/useFormValidation";
import { translateFieldErrors } from "../registration/serverErrors";
import { useCountdown } from "../registration/useCountdown";
import { required } from "../showcase/validators";
import { fieldErrorText, type FlowOutcome } from "./flowHelpers";

const FIELDS = { password: [required, ...newPasswordRules] };

export type NewPasswordFormProps = {
  publicId: string;
  code: string;
  submitPassword: (
    publicId: string,
    code: string,
    password: string,
  ) => Promise<ApiResult<FlowOutcome>>;
  title: string;
  passwordLabel: string;
  submitLabel: string;
  onCompleted: () => void;
  // Un rechazo del código lo resuelve quien guarda el código (RF-011); aquí no se reintenta.
  onCodeRejected: (code: string) => void;
};

export function NewPasswordForm({
  publicId,
  code,
  submitPassword,
  title,
  passwordLabel,
  submitLabel,
  onCompleted,
  onCodeRejected,
}: NewPasswordFormProps) {
  const { t } = useTranslation();
  const titleId = useId();
  const [processing, setProcessing] = useState(false);
  const wait = useCountdown();
  const { allErrors, onBlur, handleSubmit, showResult, message, formRef, messageRef } =
    useFormValidation(FIELDS, { processing });

  async function send({ password }: { password: string }) {
    setProcessing(true);
    const result = await submitPassword(publicId, code, password);
    setProcessing(false);
    if (result.kind === "ok") onCompleted();
    else if (result.kind === "fieldErrors") {
      showResult({ fieldErrors: translateFieldErrors(result.errors) });
    } else if (result.kind === "refused") onCodeRejected(result.code);
    else if (result.kind === "notFound") onCodeRejected("not_found");
    else if (result.kind === "rateLimited") wait.start(result.retryAfter);
    else {
      const key =
        result.kind === "networkError" ? "validation.networkError" : "validation.serverError";
      showResult({ message: { type: "error", messageKey: key } });
    }
  }

  return (
    <section aria-labelledby={titleId}>
      <h2 id={titleId}>{title}</h2>
      {wait.remaining > 0 && (
        <p role="status">{t("validation.retryIn", { seconds: wait.remaining })}</p>
      )}
      {message && (
        <FormMessage ref={messageRef} type={message.type} messageKey={message.messageKey} />
      )}
      <form ref={formRef} noValidate onSubmit={handleSubmit((values) => void send(values))}>
        <PasswordField
          label={passwordLabel}
          name="password"
          kind="new"
          required
          error={fieldErrorText(allErrors.password, t)}
          onBlur={onBlur("password")}
        />
        <Button
          type="submit"
          keepFocusOnMouseDown
          processing={processing}
          disabled={wait.remaining > 0}
        >
          {submitLabel}
        </Button>
      </form>
    </section>
  );
}
