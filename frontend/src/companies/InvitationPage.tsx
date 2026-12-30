import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { getSession, logout, type SessionInfo } from "../api/auth";
import type { ApiClient, TermsStatus } from "../api/client";
import { acceptInvitation, checkInvitation } from "../api/companies";
import { tokenStorage as defaultTokenStorage, type TokenStorage } from "../auth/tokenStorage";
import { Button } from "../components/Button";
import type { LanguageStorage } from "../i18n/language";
import { PublicLayout } from "../layouts/PublicLayout";
import { PublicPage } from "../layouts/PublicPage";
import { navigate, useLocation } from "../routing/router";
import { writeActiveCompanyId } from "./activeCompanyStorage";
import { useCompanies } from "./CompaniesProvider";
import { clearPendingInvitation, writePendingInvitation } from "./pendingInvitationStorage";

type InviteScreenState = "loading" | "invalid" | "mismatch" | "error";

export type InvitationPageProps = {
  client: ApiClient;
  storage?: LanguageStorage;
  tokenStorage?: TokenStorage;
  session?: SessionInfo | null;
  onSessionLoaded?: (session: SessionInfo) => void;
  onLoggedOut?: () => void;
  onTermsRequired?: (status: TermsStatus) => void;
};

export function InvitationPage({
  client,
  storage,
  tokenStorage,
  session,
  onSessionLoaded,
  onLoggedOut,
  onTermsRequired,
}: InvitationPageProps) {
  const { t } = useTranslation();
  const { path, hash } = useLocation();
  const token = hash.trim();
  const { activate, refresh } = useCompanies();
  const [state, setState] = useState<InviteScreenState>(() => (token ? "loading" : "invalid"));
  const [signingOut, setSigningOut] = useState(false);

  const sessionRef = useRef(session);
  sessionRef.current = session;
  const callbacksRef = useRef({ activate, refresh, onSessionLoaded, onLoggedOut, onTermsRequired });
  callbacksRef.current = { activate, refresh, onSessionLoaded, onLoggedOut, onTermsRequired };

  useEffect(() => {
    if (path !== "/companies/invite") return;
    if (!token) {
      clearPendingInvitation();
      setState("invalid");
      return;
    }

    let active = true;
    setState("loading");

    async function checkUnauthenticated() {
      const checked = await checkInvitation(client, token);
      if (!active) return;
      if (checked.kind === "ok") {
        writePendingInvitation(token);
        navigate("/login");
        return;
      }
      if (checked.kind === "notFound") {
        clearPendingInvitation();
        setState("invalid");
        return;
      }
      setState("error");
    }

    async function resolve() {
      let currentSession = sessionRef.current;
      if (currentSession === undefined) {
        const res = await getSession(client);
        if (!active) return;
        if (res.kind === "ok" && res.data?.user) {
          currentSession = res.data;
          callbacksRef.current.onSessionLoaded?.(res.data);
        } else if (res.kind === "unauthenticated") {
          currentSession = null;
          callbacksRef.current.onLoggedOut?.();
        } else {
          setState("error");
          return;
        }
      }

      if (currentSession === null) {
        await checkUnauthenticated();
        return;
      }

      if (currentSession.terms_status !== "accepted") {
        writePendingInvitation(token);
        callbacksRef.current.onTermsRequired?.(currentSession.terms_status);
        navigate("/terms");
        return;
      }

      const accepted = await acceptInvitation(client, token);
      if (!active) return;
      if (accepted.kind === "ok") {
        clearPendingInvitation();
        writeActiveCompanyId(accepted.data.company_id);
        await callbacksRef.current.refresh();
        if (!active) return;
        callbacksRef.current.activate(accepted.data.company_id);
        navigate("/company/description");
        return;
      }
      if (accepted.kind === "unauthenticated") {
        await checkUnauthenticated();
        return;
      }
      if (accepted.kind === "termsRequired") {
        writePendingInvitation(token);
        callbacksRef.current.onTermsRequired?.(accepted.termsStatus);
        navigate("/terms");
        return;
      }
      if (accepted.kind === "refused" && accepted.code === "invitation_email_mismatch") {
        clearPendingInvitation();
        setState("mismatch");
        return;
      }
      if (accepted.kind === "notFound") {
        clearPendingInvitation();
        setState("invalid");
        return;
      }
      setState("error");
    }

    void resolve();
    return () => {
      active = false;
    };
  }, [client, path, token]);

  async function handleSignOut() {
    if (signingOut) return;
    setSigningOut(true);
    writePendingInvitation(token);
    await logout(client, tokenStorage ?? defaultTokenStorage);
    setSigningOut(false);
    callbacksRef.current.onLoggedOut?.();
    navigate("/login");
  }

  const content =
    state === "loading"
      ? { title: t("companies.inviteResolvingTitle"), text: t("companies.inviteResolvingText") }
      : state === "mismatch"
        ? { title: t("companies.inviteMismatchTitle"), text: t("companies.inviteMismatchText") }
        : state === "error"
          ? { title: t("companies.inviteInvalidTitle"), text: t("companies.inviteAcceptError") }
          : { title: t("companies.inviteInvalidTitle"), text: t("companies.inviteInvalidText") };

  return (
    <PublicLayout storage={storage}>
      <PublicPage title={content.title}>
        <p>{content.text}</p>
        {state === "mismatch" ? (
          <div className="public-actions-row">
            <Button type="button" processing={signingOut} onClick={() => void handleSignOut()}>
              {t("companies.inviteSignOutAction")}
            </Button>
          </div>
        ) : state !== "loading" ? (
          <div className="public-actions-row">
            <a
              href="/"
              className="btn btn-primary"
              onClick={(event) => {
                event.preventDefault();
                navigate("/");
              }}
            >
              {t("companies.inviteGoHomeAction")}
            </a>
          </div>
        ) : null}
      </PublicPage>
    </PublicLayout>
  );
}
