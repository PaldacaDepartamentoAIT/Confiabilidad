import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { getSession, type SessionInfo } from "./api/auth";
import { createClient, environmentConfig, type ApiClient, type TermsStatus } from "./api/client";
import { HomePage } from "./auth/HomePage";
import { LoginPage } from "./auth/LoginPage";
import { ProfilePage } from "./auth/ProfilePage";
import { TermsPage } from "./auth/TermsPage";
import { UserProvider } from "./auth/UserProvider";
import { CompaniesProvider } from "./companies/CompaniesProvider";
import { CompanyPage } from "./companies/CompanyPage";
import { CreateCompanyPage } from "./companies/CreateCompanyPage";
import { InvitationPage } from "./companies/InvitationPage";
import { readPendingInvitation } from "./companies/pendingInvitationStorage";
import { LiveAnnouncer } from "./components/LiveAnnouncer";
import { ToastProvider } from "./components/toast/ToastProvider";
import type { LanguageStorage } from "./i18n/language";
import { useDocumentLanguage } from "./i18n/useDocumentLanguage";
import { PublicLayout } from "./layouts/PublicLayout";
import { TransitionPhaseContext, type TransitionPhase } from "./layouts/screenTransition";
import { PasswordResetDonePage } from "./passwordReset/PasswordResetDonePage";
import { PasswordResetRequestPage } from "./passwordReset/PasswordResetRequestPage";
import { PasswordResetVerifyPage } from "./passwordReset/PasswordResetVerifyPage";
import { DonePage } from "./registration/DonePage";
import { RegisterPage } from "./registration/RegisterPage";
import { VerifyPage } from "./registration/VerifyPage";
import { matchRoute, navigate, useLocation } from "./routing/router";
import { ShowcasePage } from "./showcase/ShowcasePage";

const ROUTES = [
  "/",
  "/profile",
  "/company",
  "/company/description",
  "/company/roles",
  "/company/members",
  "/company/settings",
  "/companies/new",
  "/companies/invite",
  "/login",
  "/terms",
  "/showcase",
  "/register",
  "/register/continue",
  "/register/done",
  "/password-reset",
  "/password-reset/continue",
  "/password-reset/done",
] as const;

const COMPANY_TAB_ROUTES = new Set<string>([
  "/company/description",
  "/company/roles",
  "/company/members",
  "/company/settings",
]);

const AUTH_REDIRECT_ROUTES = new Set<string>(["/login", "/register", "/password-reset", "/terms"]);

const PRIVATE_SESSION_ROUTES = new Set<string>(["/profile", "/company", "/companies/new"]);

function normalizeRoute<R extends string>(route: R): Exclude<R, `/company/${string}`> {
  return (COMPANY_TAB_ROUTES.has(route) ? "/company" : route) as Exclude<R, `/company/${string}`>;
}

type AppProps = {
  storage?: LanguageStorage;
  client?: ApiClient;
};

// eslint-disable-next-line react-refresh/only-export-components -- exportado para su prueba directa
export const redirectFor = (route: string, info: SessionInfo | null): string | null => {
  if (!info) return route === "/terms" ? "/login" : null;
  const pendingToken = readPendingInvitation();
  const acceptedTarget = pendingToken
    ? `/companies/invite#${pendingToken}`
    : info.user.is_superuser
      ? "/"
      : "/profile";
  if (route === "/login" || route === "/register" || route === "/password-reset") {
    return info.terms_status === "accepted" ? acceptedTarget : "/terms";
  }
  return route === "/terms" && info.terms_status === "accepted" ? acceptedTarget : null;
};

export function App({ storage, client }: AppProps) {
  useDocumentLanguage();
  const { i18n } = useTranslation();
  const api = useMemo(
    () => client ?? createClient(environmentConfig(() => i18n.language)),
    [client, i18n],
  );
  const route = normalizeRoute(matchRoute(useLocation().path, ROUTES, "/"));
  const [shownRoute, setShownRoute] = useState(route);
  const [phase, setPhase] = useState<TransitionPhase>("idle");
  const [session, setSession] = useState<SessionInfo | null | undefined>(undefined);

  useEffect(() => {
    if (route === shownRoute) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setShownRoute(route);
      return setPhase("idle");
    }
    setPhase("out");
    const timer = window.setTimeout(() => {
      setShownRoute(route);
      setPhase("in");
    }, 150);
    return () => window.clearTimeout(timer);
  }, [route, shownRoute]);

  useEffect(() => {
    const needsRedirect = AUTH_REDIRECT_ROUTES.has(route);
    const needsPrivateSession = PRIVATE_SESSION_ROUTES.has(route);
    if (!needsRedirect && !needsPrivateSession) {
      return;
    }
    const go = (info: SessionInfo | null) => {
      if (!needsRedirect) return;
      const target = redirectFor(route, info);
      if (target) navigate(target);
    };
    if (session !== undefined) return go(session);
    let active = true;
    void getSession(api).then((r) => {
      const next =
        r.kind === "ok" && r.data?.user && typeof r.data.terms_status === "string"
          ? r.data
          : r.kind === "unauthenticated"
            ? null
            : undefined;
      if (!active || next === undefined) return;
      setSession(next);
      go(next);
    });
    return () => {
      active = false;
    };
  }, [api, route, session]);

  const setTerms = (terms_status: TermsStatus) =>
    setSession((cur) => (cur ? { ...cur, terms_status, terms: null } : cur));
  const shared = { client: api, storage };
  const withSession = {
    ...shared,
    session: session ?? undefined,
    onLoggedOut: () => setSession(null),
  };

  const screen = {
    "/": <HomePage {...withSession} onTermsRequired={setTerms} onSessionLoaded={setSession} />,
    "/profile": (
      <ProfilePage
        {...withSession}
        onTermsRequired={setTerms}
        onProfileUpdated={(user) =>
          setSession((cur) =>
            cur ? { ...cur, user } : { user, terms_status: "accepted", terms: null },
          )
        }
      />
    ),
    "/company": <CompanyPage {...withSession} onTermsRequired={setTerms} />,
    "/companies/new": <CreateCompanyPage {...withSession} onTermsRequired={setTerms} />,
    "/companies/invite": (
      <InvitationPage {...withSession} onTermsRequired={setTerms} onSessionLoaded={setSession} />
    ),
    "/login": <LoginPage {...shared} onAuthenticated={setSession} />,
    "/terms": <TermsPage {...withSession} onAccepted={() => setTerms("accepted")} />,
    "/showcase": <ShowcasePage storage={storage} />,
    "/register": <RegisterPage {...shared} />,
    "/register/continue": <VerifyPage {...shared} />,
    "/register/done": <DonePage storage={storage} />,
    "/password-reset": <PasswordResetRequestPage {...shared} />,
    "/password-reset/continue": (
      <PasswordResetVerifyPage {...shared} onSessionCleared={() => setSession(null)} />
    ),
    "/password-reset/done": <PasswordResetDonePage storage={storage} />,
  }[shownRoute];

  const sessionUser = session === undefined ? undefined : (session?.user ?? null);
  const hasCompanySession = Boolean(session && session.terms_status === "accepted");
  const isPrivate =
    shownRoute === "/" ||
    shownRoute === "/profile" ||
    shownRoute === "/company" ||
    shownRoute === "/companies/new";

  return (
    <LiveAnnouncer>
      <ToastProvider>
        <UserProvider sessionUser={sessionUser}>
          <CompaniesProvider client={api} hasSession={hasCompanySession}>
            <TransitionPhaseContext.Provider value={phase}>
              {isPrivate ? screen : <PublicLayout storage={storage}>{screen}</PublicLayout>}
            </TransitionPhaseContext.Provider>
          </CompaniesProvider>
        </UserProvider>
      </ToastProvider>
    </LiveAnnouncer>
  );
}
