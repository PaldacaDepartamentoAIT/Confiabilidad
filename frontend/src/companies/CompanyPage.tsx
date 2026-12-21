import { useEffect, useMemo, useState } from "react";
import type { ParseKeys } from "i18next";
import Markdown from "react-markdown";
import { useTranslation } from "react-i18next";

import { getCompany, type CompanyDetail, type CompanyRole } from "../api/companies";
import { Button } from "../components/Button";
import { FormMessage } from "../components/FormMessage";
import { Tabs } from "../layouts/Tabs";
import { tabId, tabPanelId } from "../layouts/tabIds";
import { navigate } from "../routing/router";
import { useCompanies } from "./CompaniesProvider";
import { CompanyShell, useSessionActions, type CompanyPageProps } from "./CompanyShell";
import "./CompanyPages.css";

function initialsFor(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  return name.trim().slice(0, 2).toUpperCase();
}

const ROLE_KEY: Record<
  CompanyRole,
  "companies.roleOwner" | "companies.roleAdmin" | "companies.roleMember"
> = {
  owner: "companies.roleOwner",
  admin: "companies.roleAdmin",
  member: "companies.roleMember",
};

function isSafeLink(href: string | undefined): href is string {
  return typeof href === "string" && /^(https?:\/\/|mailto:)/i.test(href.trim());
}

const TAB_PREFIX = "company-tabs";

export function CompanyPage(props: CompanyPageProps) {
  const { t } = useTranslation();
  const { activeId, justCreated, activate } = useCompanies();
  const { goLogin, goTerms } = useSessionActions(props);
  const [detail, setDetail] = useState<CompanyDetail | null>(
    () => (justCreated && justCreated.id === activeId ? justCreated : null),
  );
  const [activeTab, setActiveTab] = useState<"description" | "members">("description");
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
      { id: "members", label: t("companies.membersTitle") },
    ],
    [t],
  );

  const hasDetail = activeId !== null && detail !== null;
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
      onChange={(id) => setActiveTab(id === "members" ? "members" : "description")}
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
        <p className="company-meta">{t("companies.loading")}</p>
      ) : !hasDetail ? (
        <div className="company-content">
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
            id={tabPanelId(TAB_PREFIX, "members")}
            aria-labelledby={tabId(TAB_PREFIX, "members")}
            hidden={activeTab !== "members"}
          >
            <ul className="company-list">
              {detail.members.map((member) => (
                <li key={member.email} className="company-list-item">
                  <span>
                    <strong>{member.name}</strong>{" "}
                    <span className="company-meta">{member.email}</span>
                  </span>
                  <span className="company-meta">{t(ROLE_KEY[member.role])}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </CompanyShell>
  );
}
