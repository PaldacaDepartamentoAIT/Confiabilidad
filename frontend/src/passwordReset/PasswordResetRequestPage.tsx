import { useId, useState, type MouseEvent } from "react";
import { useTranslation } from "react-i18next";

import type { ApiClient } from "../api/client";
import { requestPasswordReset } from "../api/passwordReset";
import { Button } from "../components/Button";
import { FormMessage } from "../components/FormMessage";
import { RequiredLegend } from "../components/fields/RequiredLegend";
import { TextField } from "../components/fields/TextField";
import { fieldErrorText } from "../flows/flowHelpers";
import { useFormValidation, type SubmitResult } from "../forms/useFormValidation";
import type { LanguageStorage } from "../i18n/language";
import { PublicLayout } from "../layouts/PublicLayout";
import { PublicPage } from "../layouts/PublicPage";
import { translateCode, translateFieldErrors } from "../registration/serverErrors";
import { useCountdown } from "../registration/useCountdown";
import { navigate } from "../routing/router";
import { email, required } from "../showcase/validators";

const FIELDS = { email: [required, email] };
type Field = keyof typeof FIELDS;

function fieldResult(errors: Record<string, string[]>): SubmitResult<Field> {
  const known = Object.keys(errors).every((name) => name in FIELDS);
  return {
    fieldErrors: translateFieldErrors(errors),
    message: known ? undefined : { type: "error", messageKey: "validation.unknownError" },
  };
}

export function PasswordResetRequestPage({
  client,
  storage,
}: {
  client: ApiClient;
  storage?: LanguageStorage;
}) {
  const { t } = useTranslation();
  const titleId = useId();
  const [processing, setProcessing] = useState(false);
  const wait = useCountdown();
  const { allErrors, onBlur, handleSubmit, showResult, message, formRef, messageRef } =
    useFormValidation(FIELDS, { scrollToError: true, processing });

  async function send(values: Record<Field, string>) {
    setProcessing(true);
    const result = await requestPasswordReset(client, values.email);
    setProcessing(false);
    if (result.kind === "ok") navigate(`/password-reset/continue#${result.data.public_id}`);
    else if (result.kind === "fieldErrors") showResult(fieldResult(result.errors));
    else if (result.kind === "rateLimited") wait.start(result.retryAfter);
    else if (result.kind === "refused") {
      showResult({
        message: { type: "error", messageKey: `validation.${translateCode(result.code).key}` },
      });
    } else {
      const key =
        result.kind === "networkError" ? "validation.networkError" : "validation.serverError";
      showResult({ message: { type: "error", messageKey: key } });
    }
  }

  function goToLogin(event: MouseEvent<HTMLAnchorElement>) {
    event.preventDefault();
    navigate("/login");
  }

  return (
    <PublicLayout storage={storage}>
      <PublicPage title={t("auth.passwordResetRequestTitle")} titleId={titleId}>
        <p>{t("auth.passwordResetRequestIntro")}</p>
        <RequiredLegend />
        {wait.remaining > 0 && (
          <p role="status">{t("validation.retryIn", { seconds: wait.remaining })}</p>
        )}
        {message && (
          <FormMessage ref={messageRef} type={message.type} messageKey={message.messageKey} />
        )}
        <form
          ref={formRef}
          aria-labelledby={titleId}
          noValidate
          onSubmit={handleSubmit((values) => void send(values))}
        >
          <TextField
            label={t("auth.emailLabel")}
            name="email"
            type="email"
            autoComplete="email"
            required
            error={fieldErrorText(allErrors.email, t)}
            onBlur={onBlur("email")}
          />
          <div className="public-actions-row">
            <a href="/login" className="btn btn-ghost hov" onClick={goToLogin}>
              {t("auth.backToLoginLink")}
            </a>
            <Button
              type="submit"
              keepFocusOnMouseDown
              processing={processing}
              disabled={wait.remaining > 0}
            >
              {t("auth.passwordResetRequestSubmit")}
            </Button>
          </div>
        </form>
      </PublicPage>
    </PublicLayout>
  );
}
