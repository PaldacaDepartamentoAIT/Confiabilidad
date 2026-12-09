import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { useTranslation } from "react-i18next";
import type { ParseKeys } from "i18next";

import { getSession, logout } from "../api/auth";
import type { ApiClient } from "../api/client";
import {
  completePasswordReset,
  fetchPasswordResetStatus,
  resendPasswordResetCode,
  verifyPasswordResetCode,
} from "../api/passwordReset";
import type { TokenStorage } from "../auth/tokenStorage";
import { Button } from "../components/Button";
import { FormMessage } from "../components/FormMessage";
import { useToast } from "../components/toast/toastContext";
import { CodeVerifyForm } from "../flows/CodeVerifyForm";
import { NewPasswordForm } from "../flows/NewPasswordForm";
import { hasCsrfCookie, minutesAndSeconds, type FlowStatus } from "../flows/flowHelpers";
import type { GeneralMessage } from "../forms/useFormValidation";
import type { LanguageStorage } from "../i18n/language";
import { PublicLayout } from "../layouts/PublicLayout";
import { PublicPage } from "../layouts/PublicPage";
import { translateCode } from "../registration/serverErrors";
import { useCountdown } from "../registration/useCountdown";
import { navigate, useLocation } from "../routing/router";

type Loaded = "loading" | "ready" | "notFound" | "networkError" | "failed";

type Props = {
  client: ApiClient;
  storage?: LanguageStorage;
  tokenStorage?: TokenStorage;
  onSessionCleared?: () => void;
};

export function PasswordResetVerifyPage({
  client,
  storage,
  tokenStorage,
  onSessionCleared,
}: Props) {
  const { t } = useTranslation();
  const { notify, dismiss } = useToast();
  const publicId = useLocation().hash;
  const [loaded, setLoaded] = useState<Loaded>(publicId ? "loading" : "notFound");
  const [status, setStatus] = useState<FlowStatus | null>(null);
  const [generation, setGeneration] = useState(0);
  const [loads, setLoads] = useState(0);
  const [resendMessage, setResendMessage] = useState<GeneralMessage | null>(null);
  const [resendLimited, setResendLimited] = useState(false);
  const [requestExpired, setRequestExpired] = useState(false);
  // El código aceptado solo vive en memoria: recargar vuelve a la verificación (RF-011).
  const [acceptedCode, setAcceptedCode] = useState<string | null>(null);
  const errorToastId = useRef<string | null>(null);
  const expiry = useCountdown();
  const resendWait = useCountdown();
  const { start } = expiry;
  const { start: startResendWait } = resendWait;

  const clearErrorToast = useCallback(() => {
    if (errorToastId.current) dismiss(errorToastId.current, true);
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
    void (async () => {
      // El enlace del correo puede abrirse sin cookie CSRF para los POST (D-05).
      if (!hasCsrfCookie()) await getSession(client);
      const result = await fetchPasswordResetStatus(client, publicId);
      if (!current) return;
      if (result.kind === "ok") {
        start(result.data.code_expires_in);
        startResendWait(result.data.resend_in);
        setStatus(result.data);
        setLoads((n) => n + 1);
        setLoaded("ready");
      } else if (result.kind === "notFound") setLoaded("notFound");
      else setLoaded(result.kind === "networkError" ? "networkError" : "failed");
    })();
    return () => {
      current = false;
    };
  }, [client, publicId, start, startResendWait, generation]);

  async function resend() {
    clearErrorToast();
    setResendMessage(null);
    setResendLimited(false);
    setRequestExpired(false);
    const result = await resendPasswordResetCode(client, publicId);
    if (result.kind === "ok") {
      setResendMessage({ type: "info", messageKey: "auth.passwordResetResent" });
      setGeneration((n) => n + 1);
    } else if (result.kind === "notFound") setLoaded("notFound");
    else if (result.kind === "rateLimited") {
      setResendLimited(true);
      resendWait.start(result.retryAfter);
    } else if (result.kind === "refused" && result.code === "expired") setRequestExpired(true);
    else {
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
    const key: ParseKeys =
      code === "expired"
        ? "validation.passwordResetExpired"
        : `validation.${translateCode(code).key}`;
    if (code === "expired") setRequestExpired(true);
    showErrorToast(key);
    setGeneration((n) => n + 1);
  }

  async function finish() {
    await logout(client, tokenStorage);
    onSessionCleared?.();
    navigate("/password-reset/done");
  }

  if (loaded === "notFound") {
    return (
      <PublicLayout storage={storage}>
        <PublicPage title={t("register.invalidLinkTitle")}>
          <p>{t("validation.linkNotFound")}</p>
          <RequestLink />
        </PublicPage>
      </PublicLayout>
    );
  }

  return (
    <PublicLayout storage={storage}>
      <PublicPage title={t("auth.passwordResetVerifyTitle")}>
        <p>{t("auth.passwordResetVerifyText")}</p>
        {loaded === "networkError" && (
          <FormMessage type="error" messageKey="validation.networkError" />
        )}
        {loaded === "failed" && <FormMessage type="error" messageKey="validation.serverError" />}
        {loaded === "ready" && status && acceptedCode && (
          <NewPasswordForm
            publicId={publicId}
            code={acceptedCode}
            submitPassword={(id, code, pwd) => completePasswordReset(client, id, code, pwd)}
            title={t("auth.passwordResetPasswordTitle")}
            passwordLabel={t("auth.newPasswordLabel")}
            submitLabel={t("auth.passwordResetPasswordSubmit")}
            onCompleted={() => void finish()}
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
              verifyCode={(id, code) => verifyPasswordResetCode(client, id, code)}
              fetchStatus={(id) => fetchPasswordResetStatus(client, id)}
              codeLabel={t("register.codeLabel")}
              submitLabel={t("register.verifySubmit")}
              lockedNotice={t("register.lockedNotice")}
              expiredMessageKey="validation.passwordResetExpired"
              expiredAction={<RequestLink />}
              onSubmit={() => {
                clearErrorToast();
                setRequestExpired(false);
              }}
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
            {requestExpired && (
              <>
                <FormMessage type="error" messageKey="validation.passwordResetExpired" />
                <RequestLink />
              </>
            )}
            {resendMessage && (
              <FormMessage type={resendMessage.type} messageKey={resendMessage.messageKey} />
            )}
            {resendLimited && resendWait.remaining > 0 && (
              <p role="status">{t("validation.retryIn", { seconds: resendWait.remaining })}</p>
            )}
            {status.resends_left === 0 && (
              <>
                <p>{t("auth.passwordResetNoResendsLeft")}</p>
                <RequestLink />
              </>
            )}
          </>
        )}
      </PublicPage>
    </PublicLayout>
  );
}

function RequestLink() {
  const { t } = useTranslation();
  function openLink(event: MouseEvent<HTMLAnchorElement>) {
    event.preventDefault();
    navigate("/password-reset");
  }
  return (
    <a href="/password-reset" onClick={openLink}>
      {t("auth.passwordResetRequestAgainLink")}
    </a>
  );
}
