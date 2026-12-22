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
  const { activeId, justCreated, activate } = useCompanies();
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
      return;
    }
    if (justCreated && justCreated.id === activeId) {
      setDetail(justCreated);
      setError(null);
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

  const hasDetail = activeId !== null && detail !== null;
  useEffect(() => {
    if (hasDetail && path === "/company") {
      window.history.replaceState(null, "", "/company/description");
    }
  }, [hasDetail, path]);
  const heading = hasDetail ? (
    <div className="company-title-row">
      <span className="company-avatar" aria-hidden="true">
        {initialsFor(detail.name)}
      </span>
      <h1>{detail.name}</h1>
    </div>
  ) : undefined;

  const topBar = hasDetail ? (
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
      title={detail?.name ?? t("companies.detailTitle")}
      heading={heading}
      topBar={topBar}
      divided={hasDetail}
    >
      {error ? <FormMessage type="error" messageKey={error} /> : null}
      {loading && !detail ? (
        <div className="company-content company-fade is-loading" aria-busy="true" />
      ) : !hasDetail ? (
        <div key="empty" className="company-content company-fade">
          <p className="company-empty-text">
            <strong>{t("companies.emptyTitle")}</strong>
          </p>
          <p className="company-empty-text">{t("companies.emptyBody")}</p>
          <Button type="button" variant="primary" onClick={() => navigate("/companies/new")}>
            {t("companies.emptyAction")}
          </Button>
        </div>
      ) : (
        <div
          key={detail.id}
          className={loading ? "company-content company-fade is-loading" : "company-content company-fade"}
        >
          <section
            role="tabpanel"
            id={tabPanelId(TAB_PREFIX, "description")}
            aria-labelledby={tabId(TAB_PREFIX, "description")}
            hidden={activeTab !== "description"}
          >
            {detail.description ? (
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
            )}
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
            <CompanyMembersTab members={detail.members} />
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
