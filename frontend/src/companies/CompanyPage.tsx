import { useEffect, useMemo, useState } from "react";
import type { ParseKeys } from "i18next";
import Markdown from "react-markdown";
import { useTranslation } from "react-i18next";

import { getCompany, type CompanyDetail } from "../api/companies";
import { Button } from "../components/Button";
import { FormMessage } from "../components/FormMessage";
import { Tabs } from "../layouts/Tabs";
import { tabId, tabPanelId } from "../layouts/tabIds";
import { navigate, useLocation } from "../routing/router";
import { useCompanies } from "./CompaniesProvider";
import { CompanyMembersTab } from "./CompanyMembersTab";
import { CompanyShell, useSessionActions, type CompanyPageProps } from "./CompanyShell";
import "./CompanyPages.css";

function initialsFor(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  return name.trim().slice(0, 2).toUpperCase();
}

function isSafeLink(href: string | undefined): href is string {
  return typeof href === "string" && /^(https?:\/\/|mailto:)/i.test(href.trim());
}

const TAB_PREFIX = "company-tabs";
type CompanyTabId = "description" | "roles" | "members" | "settings";

function isCompanyTabId(id: string): id is CompanyTabId {
  return id === "description" || id === "roles" || id === "members" || id === "settings";
}

function tabFromPath(path: string): CompanyTabId {
  if (path === "/company/roles") return "roles";
  if (path === "/company/members") return "members";
  if (path === "/company/settings") return "settings";
  return "description";
}

export function CompanyPage(props: CompanyPageProps) {
  const { t } = useTranslation();
  const { path } = useLocation();
  const { activeId, activeName, justCreated, activate, status } = useCompanies();
  const { goLogin, goTerms } = useSessionActions(props);
  const [detail, setDetail] = useState<CompanyDetail | null>(
    () => (justCreated && justCreated.id === activeId ? justCreated : null),
  );
  const activeTab = tabFromPath(path);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ParseKeys | null>(null);

  useEffect(() => {
    if (activeId === null) {
      setDetail(null);
      setError(null);
      setLoading(false);
      return;
    }
    if (justCreated && justCreated.id === activeId) {
      setDetail(justCreated);
      setError(null);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    void getCompany(props.client, activeId).then((res) => {
      if (!active) return;
      setLoading(false);
      if (res.kind === "ok") {
        setDetail(res.data);
        return;
      }
      if (res.kind === "notFound") {
        setDetail(null);
        activate(null);
        return;
      }
      if (res.kind === "unauthenticated") return goLogin();
      if (res.kind === "termsRequired") return goTerms(res.termsStatus);
      setError("companies.loadError");
    });
    return () => {
      active = false;
    };
  }, [activate, activeId, goLogin, goTerms, justCreated, props.client]);

  const tabs = useMemo(
    () => [
      { id: "description", label: t("companies.descriptionTitle") },
      { id: "roles", label: t("companies.rolesTitle") },
      { id: "members", label: t("companies.membersTitle") },
      { id: "settings", label: t("companies.settingsTitle") },
    ],
    [t],
  );

  const hasDetail = activeId !== null && detail !== null && detail.id === activeId;
  const displayName = hasDetail ? detail.name : activeName;
  const isNameLoading = activeId !== null && !displayName && !error;
  const isDetailLoading = activeId !== null && (!hasDetail || loading) && !error;
  const showEmpty = activeId === null && status !== "loading";

  useEffect(() => {
    if (activeId !== null && path === "/company") {
      window.history.replaceState(null, "", "/company/description");
    }
  }, [activeId, path]);

  const showShellWithTabs = activeId !== null || status === "loading";

  const heading = showShellWithTabs ? (
    <div className="company-title-row" aria-busy={isNameLoading || undefined}>
      <div className={displayName ? "skel-slot is-ready" : "skel-slot is-loading"}>
        <span className="company-avatar skel-content" aria-hidden="true">
          {displayName ? initialsFor(displayName) : ""}
        </span>
        <span className="skeleton skel-mask company-skel-avatar" aria-hidden="true" />
      </div>
      <div
        className={
          displayName
            ? "skel-slot company-title-slot is-ready"
            : "skel-slot company-title-slot is-loading"
        }
      >
        <h1 className="skel-content">{displayName ?? "\u00a0"}</h1>
        <span className="skeleton skel-mask skel-line company-skel-title" aria-hidden="true" />
      </div>
    </div>
  ) : undefined;

  const topBar = showShellWithTabs ? (
    <Tabs
      label={t("companies.detailTitle")}
      tabs={tabs}
      activeId={activeTab}
      onChange={(id) => {
        if (isCompanyTabId(id) && id !== activeTab) navigate(`/company/${id}`);
      }}
      idPrefix={TAB_PREFIX}
    />
  ) : undefined;

  return (
    <CompanyShell
      {...props}
      title={displayName ?? t("companies.detailTitle")}
      heading={heading}
      topBar={topBar}
      divided={showShellWithTabs}
    >
      {error ? <FormMessage type="error" messageKey={error} /> : null}
      {showEmpty ? (
        <div className="company-content company-fade">
          <p className="company-empty-text">
            <strong>{t("companies.emptyTitle")}</strong>
          </p>
          <p className="company-empty-text">{t("companies.emptyBody")}</p>
          <Button type="button" variant="primary" onClick={() => navigate("/companies/new")}>
            {t("companies.emptyAction")}
          </Button>
        </div>
      ) : (
        <div className="company-content">
          <section
            role="tabpanel"
            id={tabPanelId(TAB_PREFIX, "description")}
            aria-labelledby={tabId(TAB_PREFIX, "description")}
            hidden={activeTab !== "description"}
          >
            <div
              className={
                hasDetail && !isDetailLoading ? "skel-slot is-ready" : "skel-slot is-loading"
              }
              aria-busy={isDetailLoading || undefined}
            >
              <div className="skel-content">
                {hasDetail ? (
                  detail.description ? (
                    <div className="company-markdown">
                      <Markdown
                        components={{
                          a: ({ href, children }) =>
                            isSafeLink(href) ? (
                              <a href={href} target="_blank" rel="noopener noreferrer">
                                {children}
                              </a>
                            ) : (
                              <span>{children}</span>
                            ),
                        }}
                      >
                        {detail.description}
                      </Markdown>
                    </div>
                  ) : (
                    <p className="company-meta">{t("companies.descriptionEmpty")}</p>
                  )
                ) : null}
              </div>
              <div className="skel-mask skel-rows" aria-hidden="true">
                <span className="skeleton skel-line company-skel-desc-lg" />
                <span className="skeleton skel-line company-skel-desc-md" />
                <span className="skeleton skel-line company-skel-desc-sm" />
              </div>
            </div>
          </section>

          <section
            role="tabpanel"
            id={tabPanelId(TAB_PREFIX, "roles")}
            aria-labelledby={tabId(TAB_PREFIX, "roles")}
            hidden={activeTab !== "roles"}
          />

          <section
            role="tabpanel"
            id={tabPanelId(TAB_PREFIX, "members")}
            aria-labelledby={tabId(TAB_PREFIX, "members")}
            hidden={activeTab !== "members"}
          >
            <div
              className={
                hasDetail && !isDetailLoading ? "skel-slot is-ready" : "skel-slot is-loading"
              }
              aria-busy={isDetailLoading || undefined}
            >
              <div className="skel-content">
                {hasDetail ? <CompanyMembersTab members={detail.members} /> : null}
              </div>
              <div className="skel-mask skel-rows" aria-hidden="true">
                <span className="skeleton skel-row" />
                <span className="skeleton skel-row" />
                <span className="skeleton skel-row" />
              </div>
            </div>
          </section>

          <section
            role="tabpanel"
            id={tabPanelId(TAB_PREFIX, "settings")}
            aria-labelledby={tabId(TAB_PREFIX, "settings")}
            hidden={activeTab !== "settings"}
          />
        </div>
      )}
    </CompanyShell>
  );
}
