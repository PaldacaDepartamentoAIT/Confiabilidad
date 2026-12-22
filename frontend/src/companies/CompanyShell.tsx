import { useCallback, useEffect, useRef, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { logout, type SessionInfo } from "../api/auth";
import type { ApiClient, TermsStatus } from "../api/client";
import { privateSidebarUser, usePrivateNavItems, usePrivateUser } from "../auth/privateNav";
import { useOrganizationsMenuOption } from "./OrganizationsUserMenu";
import { tokenStorage as defaultTokenStorage, type TokenStorage } from "../auth/tokenStorage";
import type { LanguageStorage } from "../i18n/language";
import { AppLayout } from "../layouts/AppLayout";
import { navigate } from "../routing/router";

export type CompanyPageProps = {
  client: ApiClient;
  storage?: LanguageStorage;
  session?: SessionInfo | null;
  tokenStorage?: TokenStorage;
  onLoggedOut?: () => void;
  onTermsRequired?: (status: TermsStatus) => void;
};

// eslint-disable-next-line react-refresh/only-export-components
export function useSessionActions(props: CompanyPageProps) {
  const { setUser } = usePrivateUser();
  const loggingOut = useRef(false);
  const store = props.tokenStorage ?? defaultTokenStorage;

  const leaveToLogin = useCallback(() => {
    setUser(null);
    props.onLoggedOut?.();
    navigate("/login");
  }, [props, setUser]);

  const goLogin = useCallback(() => {
    store.clear();
    leaveToLogin();
  }, [leaveToLogin, store]);

  const goTerms = useCallback(
    (status: TermsStatus) => {
      props.onTermsRequired?.(status);
      navigate("/terms");
    },
    [props],
  );

  const handleLogout = useCallback(async () => {
    if (loggingOut.current) return;
    loggingOut.current = true;
    await logout(props.client, store);
    loggingOut.current = false;
    leaveToLogin();
  }, [leaveToLogin, props.client, store]);

  return { goLogin, goTerms, handleLogout };
}

export function CompanyShell(
  props: CompanyPageProps & {
    title: string;
    heading?: ReactNode;
    topBar?: ReactNode;
    divided?: boolean;
    children: ReactNode;
  },
) {
  const { t } = useTranslation();
  const orgMenuOption = useOrganizationsMenuOption();
  const { user, collapsed, setCollapsed } = usePrivateUser();
  const { goTerms, handleLogout } = useSessionActions(props);

  useEffect(() => {
    if (props.session && props.session.terms_status !== "accepted") goTerms(props.session.terms_status);
  }, [goTerms, props.session]);

  return (
    <AppLayout
      items={usePrivateNavItems(t)}
      user={privateSidebarUser(props.session?.user ?? user, t, () => void handleLogout(), [
        orgMenuOption,
      ])}
      storage={props.storage}
      collapsed={collapsed}
      onCollapsedChange={setCollapsed}
      topBar={props.topBar}
    >
      <div className={props.divided ? "page-head company-page-head" : "page-head"}>
        {props.heading ?? <h1>{props.title}</h1>}
      </div>
      {props.children}
    </AppLayout>
  );
}
