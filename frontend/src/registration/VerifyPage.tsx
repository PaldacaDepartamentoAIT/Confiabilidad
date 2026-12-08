import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { useTranslation } from "react-i18next";
import type { ParseKeys } from "i18next";

import type { ApiClient } from "../api/client";
import {
  fetchOptions,
  fetchStatus,
  resendCode,
  verifyCode,
  type RegistrationStatus,
} from "../api/registration";
import { Button } from "../components/Button";
import { FormMessage } from "../components/FormMessage";
import { useToast } from "../components/toast/toastContext";
import { CodeVerifyForm } from "../flows/CodeVerifyForm";
import { hasCsrfCookie, minutesAndSeconds } from "../flows/flowHelpers";
import type { GeneralMessage } from "../forms/useFormValidation";
import type { LanguageStorage } from "../i18n/language";
import { PublicLayout } from "../layouts/PublicLayout";
import { PublicPage } from "../layouts/PublicPage";
import { navigate, useLocation } from "../routing/router";
import { PasswordStep } from "./PasswordStep";
import { translateCode } from "./serverErrors";
import { useCountdown } from "./useCountdown";

type Loaded = "loading" | "ready" | "notFound" | "networkError" | "failed";

type VerifyPageProps = {
  client: ApiClient;
  storage?: LanguageStorage;
};

export function VerifyPage({ client, storage }: VerifyPageProps) {
  const { t } = useTranslation();
  const { notify, dismiss } = useToast();
  const publicId = useLocation().hash;
  const [loaded, setLoaded] = useState<Loaded>(publicId ? "loading" : "notFound");
  const [status, setStatus] = useState<RegistrationStatus | null>(null);
  // Cada reenvío vuelve a pedir el estado; cada estado recibido monta de nuevo el formulario del
  // código, para que tome su bloqueo.
  const [generation, setGeneration] = useState(0);
  const [loads, setLoads] = useState(0);
  const [resendMessage, setResendMessage] = useState<GeneralMessage | null>(null);
  // Con un 429 la espera del botón es la del límite, y se anuncia como tal (RF-024).
  const [resendLimited, setResendLimited] = useState(false);
  // El código aceptado solo vive en memoria: recargar vuelve a la verificación (RF-011, S-08).
  const [acceptedCode, setAcceptedCode] = useState<string | null>(null);
  const errorToastId = useRef<string | null>(null);
  const expiry = useCountdown();
  const resendWait = useCountdown();
  const { start } = expiry;
  const { start: startResendWait } = resendWait;

  const clearErrorToast = useCallback(() => {
    if (!errorToastId.current) return;
    dismiss(errorToastId.current, true);
    errorToastId.current = null;
  }, [dismiss]);

  const showErrorToast = useCallback(
    (messageKey: ParseKeys) => {
      clearErrorToast();
      errorToastId.current = notify({ kind: "error", messageKey });
    },
    [clearErrorToast, notify],
  );

  useEffect(() => clearErrorToast, [clearErrorToast]);

  useEffect(() => {
    if (!publicId) return;
    let current = true;
    async function load() {
      // El enlace del correo puede abrirse en un navegador sin la cookie CSRF que piden los POST (D-09).
      if (!hasCsrfCookie()) await fetchOptions(client);
      const result = await fetchStatus(client, publicId);
      if (!current) return;
      if (result.kind === "ok") {
        start(result.data.code_expires_in);
        startResendWait(result.data.resend_in);
        setStatus(result.data);
        setLoads((current) => current + 1);
        setLoaded("ready");
      } else if (result.kind === "notFound") setLoaded("notFound");
      else if (result.kind === "networkError") setLoaded("networkError");
      else setLoaded("failed");
    }
    void load();
    return () => {
      current = false;
    };
  }, [client, publicId, start, startResendWait, generation]);

  async function resend() {
    clearErrorToast();
    setResendMessage(null);
    setResendLimited(false);
    const result = await resendCode(client, publicId);
    if (result.kind === "ok") {
      setResendMessage({ type: "info", messageKey: "register.resent" });
      setGeneration((current) => current + 1);
    } else if (result.kind === "notFound") setLoaded("notFound");
    else if (result.kind === "rateLimited") {
      setResendLimited(true);
      resendWait.start(result.retryAfter);
    } else {
      showErrorToast(
        result.kind === "refused"
          ? "validation.resendUnavailable"
          : result.kind === "networkError"
            ? "validation.networkError"
            : "validation.serverError",
      );
    }
  }

  function codeRejected(code: string) {
    setAcceptedCode(null);
    if (code === "not_found") {
      clearErrorToast();
      setLoaded("notFound");
      return;
    }
    showErrorToast(`validation.${translateCode(code).key}`);
    setGeneration((current) => current + 1);
  }

  if (loaded === "notFound") return <InvalidLink storage={storage} />;

  return (
    <PublicLayout storage={storage}>
      <PublicPage title={t("register.verifyTitle")}>
        <p>{t("register.verifyText")}</p>
        {loaded === "networkError" && (
          <FormMessage type="error" messageKey="validation.networkError" />
        )}
        {loaded === "failed" && <FormMessage type="error" messageKey="validation.serverError" />}
        {loaded === "ready" && status && acceptedCode && (
          <PasswordStep
            client={client}
            publicId={publicId}
            code={acceptedCode}
            onCreated={() => navigate("/register/done")}
            onCodeRejected={codeRejected}
          />
        )}
        {loaded === "ready" && status && !acceptedCode && (
          <>
            <div className="public-meta-row">
              <p>
                {expiry.remaining > 0
                  ? t("register.codeExpiresIn", { time: minutesAndSeconds(expiry.remaining) })
                  : t("register.codeExpiredNotice")}
              </p>
              {status.resends_left > 0 && (
                <p>{t("register.resendsLeft", { count: status.resends_left })}</p>
              )}
            </div>
            <CodeVerifyForm
              key={loads}
              publicId={publicId}
              initiallyLocked={status.locked}
              verifyCode={(id, code) => verifyCode(client, id, code)}
              fetchStatus={(id) => fetchStatus(client, id)}
              codeLabel={t("register.codeLabel")}
              submitLabel={t("register.verifySubmit")}
              lockedNotice={t("register.lockedNotice")}
              onSubmit={clearErrorToast}
              onVerified={setAcceptedCode}
              onNotFound={() => setLoaded("notFound")}
              resendAction={
                <Button
                  variant="secondary"
                  disabled={resendWait.remaining > 0 || status.resends_left === 0}
                  onClick={() => void resend()}
                >
                  {resendWait.remaining > 0
                    ? t("register.resendIn", { seconds: resendWait.remaining })
                    : t("register.resend")}
                </Button>
              }
            />
            {resendMessage && (
              <FormMessage type={resendMessage.type} messageKey={resendMessage.messageKey} />
            )}
            {resendLimited && resendWait.remaining > 0 && (
              <p role="status">{t("validation.retryIn", { seconds: resendWait.remaining })}</p>
            )}
            {status.resends_left === 0 && (
              <>
                <p>{t("register.noResendsLeft")}</p>
                <FormLink />
              </>
            )}
          </>
        )}
      </PublicPage>
    </PublicLayout>
  );
}

function FormLink() {
  const { t } = useTranslation();

  function goToForm(event: MouseEvent<HTMLAnchorElement>) {
    event.preventDefault();
    navigate("/register");
  }

  return (
    <a href="/register" onClick={goToForm}>
      {t("register.backToForm")}
    </a>
  );
}

function InvalidLink({ storage }: { storage?: LanguageStorage }) {
  const { t } = useTranslation();
  return (
    <PublicLayout storage={storage}>
      <PublicPage title={t("register.invalidLinkTitle")}>
        <p>{t("validation.linkNotFound")}</p>
        <FormLink />
      </PublicPage>
    </PublicLayout>
  );
}
