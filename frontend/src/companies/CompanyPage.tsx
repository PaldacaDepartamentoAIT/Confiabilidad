import { useEffect, useState } from "react";
import type { ParseKeys } from "i18next";
import Markdown from "react-markdown";
import { useTranslation } from "react-i18next";

import { getCompany, type CompanyDetail, type CompanyRole } from "../api/companies";
import { Block } from "../components/Block";
import { Button } from "../components/Button";
import { FormMessage } from "../components/FormMessage";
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

export function CompanyPage(props: CompanyPageProps) {
  const { t } = useTranslation();
  const { activeId, justCreated, activate } = useCompanies();
  const { goLogin, goTerms } = useSessionActions(props);
  const [detail, setDetail] = useState<CompanyDetail | null>(
    () => (justCreated && justCreated.id === activeId ? justCreated : null),
  );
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

  return (
    <CompanyShell {...props} title={detail?.name ?? t("companies.detailTitle")}>
      {error ? <FormMessage type="error" messageKey={error} /> : null}
      {loading && !detail ? (
        <Block>
          <p className="company-meta">{t("companies.loading")}</p>
        </Block>
      ) : activeId === null || !detail ? (
        <Block title={t("companies.emptyTitle")}>
          <p className="company-empty-text">{t("companies.emptyBody")}</p>
          <Button type="button" variant="primary" onClick={() => navigate("/companies/new")}>
            {t("companies.emptyAction")}
          </Button>
        </Block>
      ) : (
        <div className="company-blocks">
          <Block>
            <div className="company-header">
              <span className="company-avatar" aria-hidden="true">
                {initialsFor(detail.name)}
              </span>
              <h2>{detail.name}</h2>
            </div>
          </Block>

          <Block title={t("companies.descriptionTitle")}>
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
          </Block>

          <Block title={t("companies.membersTitle")}>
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
          </Block>
        </div>
      )}
    </CompanyShell>
  );
}
